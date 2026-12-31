"""Wspólne dopasowanie kamer i tabel kształtu (generator/shape.json) do obrysów auta na zdjęciach.

Znane z dokumentów i narzucone: rozstaw osi (położenie kół), rozstaw kół, długość całkowita.
Mierzone: podział długości na zwis przedni i tylny, wysokość dachu, cały przebieg przekrojów.
Zdjęcie odłożone (tył wzorca) nie bierze udziału.

python tools/fit_joint.py cameras          # kamery przy stałym kształcie
python tools/fit_joint.py shape [iteracje] # kształt przy stałych kamerach
python tools/fit_joint.py report           # statystyki i nakładki
"""
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from scipy.optimize import least_squares

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "generator")); sys.path.insert(0, str(ROOT / "tools"))
import raw
from glb import Scene
from surface import Body, AXLE
from silhouette import Camera, View, load_cameras, save_cameras, load_glb, SCALE
from views import LANDMARKS, FIT

SHAPE = ROOT / "generator" / "shape.json"
DIMS = json.loads((ROOT / "reference" / "dimensions.json").read_text())["values"]
LENGTH = DIMS["length"]["mm"] / 1000.0
VIEWS = [v for v in FIT if LANDMARKS["views"][v]["car"] != "E"]     # auto wystawowe dochodzi po ustaleniu bryły
FEATS = ("w", "zb", "zr", "ytop", "ybot", "ys", "yw", "yb", "yr", "zsr")


def wheel_meshes(n=26):
    """Opony jako proste bryły obrotowe (do obrysu wystarczy zewnętrzny kształt)."""
    from glb import revolve
    out = []
    r, w = raw.TYRE_OD / 2, raw.TYRE_W / 2
    prof = [(0.05, -w), (r - 0.03, -w), (r, -w * 0.7), (r, w * 0.7), (r - 0.03, w), (0.05, w)]
    for x, z in ((AXLE, raw.TRACK_F / 2), (AXLE, -raw.TRACK_F / 2), (-AXLE, raw.TRACK_R / 2), (-AXLE, -raw.TRACK_R / 2)):
        P, tri = revolve(prof, n, np.array([x, raw.AXLE_Y, z]), flatten_y=0.0)
        out.append(("Wheel", np.asarray(P, float), np.asarray(tri, np.int64)))
    return out


WHEELS = wheel_meshes()


CAPS = "--caps" in sys.argv        # kamery i raport dla bryły z czołami (generator/caps.json); dopasowanie tabel zawsze bez czół
if CAPS:
    sys.argv.remove("--caps")


def shell(shape, nx=130, nv=6, wheels=True, caps=None):
    body = Body() if (CAPS if caps is None else caps) else Body(shape, caps=None)
    return [("Body", P, tri) for P, N, tri in raw.shell(body, nx, nv)] + (WHEELS if wheels else [])


def wheel_obs(v):
    """Środki kół widoczne na zdjęciu v: (x, znak strony, piksel)."""
    out = []
    for n in ("wheel_F", "wheel_R"):
        q = LANDMARKS["points"][n]
        for key, sgn in (("obs_R", 1.0), ("obs_L", -1.0)):
            if v in q.get(key, {}):
                out.append((q["x"], sgn, q[key][v]))
    return out


def robust(d, scale=5.0, clip=80.0):
    d = np.clip(d, -clip, clip) / scale
    return np.sign(d) * np.sqrt(2 * (np.sqrt(1 + d * d) - 1))


# ---------------------------------------------------------------- kamery
def landmark_obs(v):
    """Punkty widziane na co najmniej dwóch zdjęciach: (xyz z bieżącej triangulacji, piksel na zdjęciu v)."""
    p = ROOT / "reference" / "reconstruction.json"
    if not p.exists():
        return np.zeros((0, 3)), np.zeros((0, 2))
    rep = json.loads(p.read_text())
    X, uv = [], []
    if v not in rep["views"]:
        return np.zeros((0, 3)), np.zeros((0, 2))
    for name, q in rep["views"][v]["xyz"].items():
        base = name
        if name.startswith(("wheel", "ground")) or name not in rep["points"] or len(rep["points"][name]["views"]) + len(rep["points"].get(name[:-2] + ("_L" if name.endswith("_R") else "_R"), {"views": []})["views"]) < 2:
            continue
        X.append(rep["points"][name]["xyz"]); uv.append(rep["views"][v]["uv"][name])
    return np.array(X, float).reshape(-1, 3), np.array(uv, float).reshape(-1, 2)


PP_SIGMA = 60.0     # jak mocno punkt główny trzyma się środka kadru (zdjęcia z Commons bywają przycięte)
LM_SIGMA = 5.0


def fit_camera(view, meshes, zc0, h=raw.AXLE_Y):
    W, H = view.W, view.H
    obs = wheel_obs(view.name)
    LX, Luv = landmark_obs(view.name)
    p0 = np.concatenate([view.cam.p, [zc0]])
    step = np.array([30.0, 10, 10, 2e-3, 2e-3, 2e-3, 0.02, 0.02, 0.05, 0.005])

    def res(p):
        cam = Camera(p[:9], (W, H))
        m = view.render(meshes, cam)
        r = [robust(view.distances(m) * view.weight) * 0.5]
        if obs:
            X = np.array([[x, h, s * p[9]] for x, s, _ in obs]); uv = np.array([o[2] for o in obs], float)
            r.append(((cam.project(X)[0] - uv) / 3.0).ravel())
        if len(LX):
            r.append(robust(((cam.project(LX)[0] - Luv)).ravel(), LM_SIGMA, 60.0))
        r.append(np.array([(p[1] - W / 2) / PP_SIGMA, (p[2] - H / 2) / PP_SIGMA, (p[9] - 0.865) / 0.015]))
        return np.concatenate(r)

    best = least_squares(res, p0, x_scale=step, diff_step=step / np.maximum(np.abs(p0), 1e-3) * 0.5, method="trf", max_nfev=60)
    view.cam = Camera(best.x[:9], (W, H)); view.update_ignore()
    return float(best.x[9])


# ---------------------------------------------------------------- kształt
def make_index(shape, ref, rows=None):
    idx = [(k, i) for k in FEATS for i, (x, _) in enumerate(shape[k]) if -2.152 < x < 2.190 and (rows is None or rows(x))]
    return idx, np.array([shape[k][i][1] for k, i in idx]), np.array([ref[k][i][1] for k, i in idx])


def shape_of(shape0, index, p):
    s = json.loads(json.dumps(shape0))
    for (k, i), val in zip(index, p[:-1]):
        s[k][i][1] = float(val)
    over = LENGTH - 2 * AXLE                      # suma zwisów z dokumentów
    s["x_front"] = AXLE + over / 2 + float(p[-1]); s["x_rear"] = -AXLE - over / 2 + float(p[-1])
    return s


# Punkty zaznaczone na co najmniej dwóch zdjęciach z różnych stron, leżące na poszyciu: (sigma m, wystawanie ponad poszycie m)
ON_SURFACE = {"handle_front_R": (0.015, 0.035), "handle_rear_R": (0.015, 0.035), "badge_front": (0.008, 0.008), "chrome_tip_R": (0.012, 0.005),
              "plate_f_top_R": (0.012, 0.012), "plate_f_bot_R": (0.012, 0.012), "antenna": (0.010, 0.0), "badge_rear": (0.008, 0.008),
              "plate_r_top_R": (0.020, 0.025), "plate_r_bot_R": (0.020, 0.025), "taillamp_low_R": (0.015, 0.0), "chmsl": (0.020, 0.0),
              "rearfog_inner_top_R": (0.020, 0.0), "rearfog_outer_top_R": (0.020, 0.0), "focus_script": (0.012, 0.003)}
_XS = np.linspace(-2.146, 2.186, 430); _VS = np.linspace(0, 5, 101)
_XG, _VG = np.meshgrid(_XS, _VS, indexing="ij")


SYM_SIGMA = 0.012   # punkty z reference/sym_points.json (symetria na jednym zdjęciu, krzywe z dwóch zdjęć)


def landmark_points():
    p = ROOT / "reference" / "reconstruction.json"
    if not p.exists():
        return None
    pts = json.loads(p.read_text())["points"]
    names = [n for n in ON_SURFACE if n in pts]
    X = [pts[n]["xyz"] for n in names]; sig = [ON_SURFACE[n][0] for n in names]; off = [ON_SURFACE[n][1] for n in names]
    sp = ROOT / "reference" / "sym_points.json"
    if sp.exists():
        for q in json.loads(sp.read_text())["points"]:
            if q["name"].startswith("plate") or q.get("rms_px", 0) > 8:
                continue
            names.append(q["view"] + ":" + q["name"]); X.append(q["xyz"]); sig.append(SYM_SIGMA); off.append(0.0)
    X = np.array(X, float); X[:, 2] = np.abs(X[:, 2])
    return names, X, np.array(sig), np.array(off)


def landmark_distances(shape, X):
    """Odległość punktów od poszycia: najbliższa próbka siatki, potem lokalne zagęszczenie wokół niej."""
    body = Body(shape)
    S = body.point(_XG, _VG, 1.0)
    d = ((X[:, None, None, :] - S[None]) ** 2).sum(-1).reshape(len(X), -1)
    k = d.argmin(1); i, j = np.unravel_index(k, _XG.shape)
    du = (_XS[1] - _XS[0]) * np.linspace(-1, 1, 13); dv = (_VS[1] - _VS[0]) * np.linspace(-1, 1, 13)
    U = np.clip(_XS[i][:, None, None] + du[None, :, None], _XS[0], _XS[-1]) + 0 * dv[None, None, :]
    V = np.clip(_VS[j][:, None, None] + dv[None, None, :], 0, 5) + 0 * du[None, :, None]
    F = body.point(U, V, 1.0)
    return np.sqrt(((X[:, None, None, :] - F) ** 2).sum(-1).reshape(len(X), -1).min(1))


def fit_shape(views, shape0, ref, iters, prior=0.07, smooth=0.006, rows=None, free_shift=True):
    """rows: funkcja x -> bool wybierająca wiersze tabel do zmiany (None: wszystkie). free_shift: czy podział zwisów jest zmienną."""
    index, p0, pref = make_index(shape0, ref, rows)
    shift0 = (shape0.get("x_front", 2.19) + shape0.get("x_rear", -2.152)) / 2
    p0 = np.append(p0, shift0)

    wheel_mask = {v.name: v.render(WHEELS) for v in views}
    LM = landmark_points()

    def res(p):
        shape = shape_of(shape0, index, p)
        ms = shell(shape, wheels=False, caps=False)
        r = [robust(v.distances(v.render(ms, base=wheel_mask[v.name])) * v.weight) * 0.5 for v in views]
        q = p[:-1]
        if LM is not None:
            r.append((landmark_distances(shape, LM[1]) - LM[3]) / LM[2])
        r.append((q - pref) / prior)
        start = 0
        for k in FEATS:
            n = sum(1 for kk, _ in index if kk == k)
            seg = q[start:start + n] - pref[start:start + n]
            if n > 2:
                r.append(np.diff(seg, 2) / smooth)
            start += n
        return np.concatenate(r)

    lo = np.append(p0[:-1] - 0.15, -0.06 if free_shift else shift0 - 1e-6); hi = np.append(p0[:-1] + 0.15, 0.10 if free_shift else shift0 + 1e-6)
    t0 = time.time()
    out = least_squares(res, p0, diff_step=0.008, x_scale=0.02, jac="2-point", max_nfev=iters, bounds=(lo, hi))
    print(f"  kształt: {time.time() - t0:.0f} s, koszt {out.cost:.1f}, największa zmiana {np.abs(out.x - p0).max() * 1000:.0f} mm")
    final = shape_of(shape0, index, out.x)
    if LM is not None:
        print("  punkty od poszycia, mm:", {n: int(round(d * 1000)) for n, d in zip(LM[0], landmark_distances(final, LM[1]))})
    return final


def report(views, shape, overlays=False):
    ms = shell(shape, 200, 10)
    out = {}
    for v in views:
        m = v.render(ms); out[v.name] = v.stats(m)
        if overlays:
            v.overlay(m, ROOT / "out" / f"overlay_{v.name}.jpg")
    return out


def fmt(st):
    return "  ".join(f"{n}: IoU {s['iou']:.3f} śr {s['mean_px']:.1f} p95 {s['p95_px']:.1f}" for n, s in st.items())


if __name__ == "__main__":
    mode = sys.argv[1]
    shape = json.loads(SHAPE.read_text())
    cams = load_cameras()
    views = [View(v, cams[v], with_photo=(mode == "report")) for v in VIEWS]
    state_p = ROOT / "reference" / "fit_state.json"
    state = json.loads(state_p.read_text()) if state_p.exists() else {"zc": {v: 0.865 for v in VIEWS}}
    if mode == "camera-er":          # auto wystawowe: górny obrys nadwozia + punkty, bez kół
        v = View("ER", cams["ER"], with_photo=True); ms = shell(shape)
        print("przed:", v.stats(v.render(ms)))
        for _ in range(3):
            fit_camera(v, ms, 0.865)
        c = v.cam; cams["ER"] = c; save_cameras(cams)
        m = v.render(shell(shape, 200, 10)); v.overlay(m, ROOT / "out" / "overlay_ER.jpg")
        print(f"ER: f={c.p[0]:.0f} pp=({c.p[1]:.0f},{c.p[2]:.0f}) poz={np.round(-c.R.T @ c.t, 2).tolist()}", v.stats(m))
        sys.exit()
    if mode == "cameras":
        if len(sys.argv) > 2:
            PP_SIGMA = float(sys.argv[2])
        ms = shell(shape)
        print("przed:", fmt(report(views, shape)))
        for v in views:
            state["zc"][v.name] = fit_camera(v, ms, state["zc"].get(v.name, 0.865))
            c = v.cam
            print(f"  {v.name}: f={c.p[0]:.0f} pp=({c.p[1]:.0f},{c.p[2]:.0f}) poz={np.round(-c.R.T @ c.t, 2).tolist()} środek koła {state['zc'][v.name]*1000:.0f} mm od osi")
        for v in views:
            cams[v.name] = v.cam
        save_cameras(cams); state_p.write_text(json.dumps(state, indent=1))
        print("po:   ", fmt(report(views, shape)))
    elif mode == "shape":
        iters = int(sys.argv[2]) if len(sys.argv) > 2 else 6
        ref = json.loads((ROOT / "reference" / "shape_initial.json").read_text())
        print("przed:", fmt(report(views, shape)))
        shape = fit_shape(views, shape, ref, iters)
        SHAPE.write_text(json.dumps(shape).replace("]],", "]],\n"))
        print("po:   ", fmt(report(views, shape)))
        print(f"  zwis przedni {1000 * (shape['x_front'] - AXLE):.0f} mm, tylny {1000 * (-shape['x_rear'] - AXLE):.0f} mm")
    elif mode in ("shape-rear", "shape-front"):
        # Dopasowanie samego końca auta: wiersze tabel za/przed osią, luźniejsza gładkość, punkty zmierzone na czołach.
        iters = int(sys.argv[2]) if len(sys.argv) > 2 else 10
        rear = mode == "shape-rear"
        sub = views          # obrys dachu i boków tylnej części widać też na zdjęciach z przodu
        ref = json.loads((ROOT / "reference" / "shape_initial.json").read_text())
        print("przed:", fmt(report(views, shape)))
        shape = fit_shape(sub, shape, ref, iters, prior=0.10, smooth=0.010, rows=(lambda x: x < -1.55) if rear else (lambda x: x > 1.55), free_shift=False)
        SHAPE.write_text(json.dumps(shape).replace("]],", "]],\n"))
        print("po:   ", fmt(report(views, shape)))
    else:
        print(fmt(report(views, shape, overlays=True)))
