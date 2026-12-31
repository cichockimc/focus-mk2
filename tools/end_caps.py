"""Czoła auta (tył, przód) jako pola głębokości x = H(z, y): generator/caps.json.

Przekroje x = const z generator/shape.json dobrze opisują boki, dach i szyby, ale źle prawie pionowe czoło.
Za szwem (miejsce, w którym poszycie odwraca się ku tyłowi lub przodowi) powierzchnię zastępuje najgładsza
powierzchnia (płyta cienka) przechodząca przez:
  1. pas poszycia przy szwie (ciągłość z resztą nadwozia),
  2. punkty poszycia, które na zdjęciach tworzą obrys auta (tam kształt był dopasowany do zdjęć),
  3. punkty zmierzone na zdjęciach: z dwóch zdjęć (reference/reconstruction.json) i z symetrii na jednym
     zdjęciu (reference/sym_points.json),
  4. skrajny punkt auta wynikający z długości z dokumentów.
Między tymi punktami relief nie jest mierzony: powierzchnia jest gładką interpolacją.
Użycie: python tools/end_caps.py [rear] [front]
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import scipy.sparse as sp
from scipy.ndimage import gaussian_filter1d
from scipy.sparse.linalg import spsolve
from shapely.geometry import Point, Polygon

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "generator")); sys.path.insert(0, str(ROOT / "tools"))
import raw
from surface import Body, CAPS
from silhouette import SCALE, View, load_cameras

STEP = 0.005
LAMBDA = 2e-3      # sztywność płyty: większa wartość wygładza rozrzut punktów (kilka mm), mniejsza prowadzi powierzchnię dokładnie przez punkty
PIN_W = 15.0
CFG = {
    # depth: odległość szwu od końca auta (szew to przekrój x = const); y_max: szew nie wchodzi wyżej
    # (tył: szyba i lampy zostają na przekrojach; przód: maska); y_min: ani niżej (spód auta jest prawie poziomy,
    # więc nie da się go opisać głębokością wzdłuż x)
    # pole_y: biegun siatki w osi auta, w miejscu bez detali (tył: lico zderzaka pod klapą; przód: belka między wlotami)
    # gen_weight: waga punktów poszycia tworzących obrys na zdjęciach (0: czoło wynika tylko z punktów zmierzonych i szwu)
    "rear": {"sign": -1, "extent": 0.60, "depth": 0.31, "y_max": 1.06, "y_min": 0.345, "pole_y": 0.56, "gen_weight": 0.0, "views": ["AR", "FR"],
             "landmarks": ["badge_rear", "focus_script", "rearfog_inner_top_R", "rearfog_outer_top_R"]},
    "front": {"sign": 1, "extent": 0.60, "depth": 0.20, "y_max": 0.80, "y_min": 0.235, "pole_y": 0.615, "gen_weight": 0.0, "views": ["BF", "AF"],
              "landmarks": ["badge_front", "chrome_tip_R"]},
}


def seam(body, cfg):
    """Szew u_s(v): przekrój w stałej odległości od końca auta, u góry ograniczony wysokością y_max."""
    sign = cfg["sign"]; x_end = body.x_rear if sign < 0 else body.x_front
    vs = np.linspace(0, 5, 201); d = np.linspace(0.012, cfg["depth"], 240)
    U = x_end - sign * d[:, None] + 0 * vs[None, :]; V = vs[None, :] + 0 * U
    Y = body.section(U, V)[..., 1]
    high = (Y > cfg["y_max"]) | (Y < cfg["y_min"])
    fh = np.where(high.any(0), high.argmax(0), len(d))
    depth = d[np.maximum(fh - 1, 0)]
    depth = np.minimum(gaussian_filter1d(depth, 3, mode="nearest"), depth + 0.004)
    return vs, x_end - sign * depth


def generators(body, cfg, vs, us, cams):
    """Punkty poszycia (strefa czoła), które na zdjęciach leżą na obrysie auta."""
    sign = cfg["sign"]; x_end = body.x_rear if sign < 0 else body.x_front
    meshes = [("Body", P, tri) for P, N, tri in raw.shell(body, 260, 12)]
    v = np.linspace(0, 5, 251); t = np.linspace(0.0, 1.0, 60)
    V, T = np.meshgrid(v, t, indexing="ij")
    S = np.interp(V, vs, us)
    U = x_end + (S - x_end) * T
    out = []
    for vn in cfg["views"]:
        view = View(vn, cams[vn]); C = -view.cam.R.T @ view.cam.t
        m = view.render(meshes)
        din = cv2.distanceTransform(m, cv2.DIST_L2, 5); dout = cv2.distanceTransform(1 - m, cv2.DIST_L2, 5)
        edge = np.maximum(din, dout)
        for side in (1.0, -1.0):
            P = body.point(U, V, side).reshape(-1, 3); N = body.normal(U, V, side, eps=3e-3).reshape(-1, 3)
            ray = C - P; ray /= np.linalg.norm(ray, axis=1, keepdims=True)
            uv, depth = view.cam.project(P)
            q = np.round(uv * SCALE).astype(int)
            ok = (q[:, 0] >= 0) & (q[:, 0] < view.w) & (q[:, 1] >= 0) & (q[:, 1] < view.h)
            near = np.zeros(len(P), bool); near[ok] = edge[q[ok, 1], q[ok, 0]] <= 2.0
            ig = np.zeros(len(P), bool); ig[ok] = view.ignore[q[ok, 1], q[ok, 0]]
            g = near & ~ig & (np.abs((N * ray).sum(1)) < 0.08)
            out.append(np.stack([np.abs(P[g, 2]), P[g, 1], P[g, 0]], 1))
            print(f"  obrys {vn} strona {'P' if side > 0 else 'L'}: {int(g.sum())} punktów")
    return np.vstack(out) if out else np.zeros((0, 3))


class Plate:
    def __init__(self, zmax, y0, y1):
        self.nz = int(np.ceil(zmax / STEP)) + 1; self.ny = int(np.ceil((y1 - y0) / STEP)) + 1; self.y0 = y0
        self.rows, self.cols, self.vals, self.rhs = [], [], [], []
        self.n = 0

    def idx(self, i, j):
        return np.abs(i) * self.ny + j          # odbicie względem osi auta (i < 0)

    def add(self, idx, coef, rhs):
        """idx, coef: (m, k); rhs: (m,)"""
        m, k = idx.shape
        self.rows.append(np.repeat(self.n + np.arange(m), k)); self.cols.append(idx.ravel()); self.vals.append(coef.ravel()); self.rhs.append(rhs)
        self.n += m

    def smooth(self, lam):
        I, J = np.meshgrid(np.arange(self.nz), np.arange(self.ny), indexing="ij")
        r = np.sqrt(lam) / STEP
        a = (I < self.nz - 1)
        i, j = I[a], J[a]
        self.add(np.stack([self.idx(i - 1, j), self.idx(i, j), self.idx(i + 1, j)], 1), r * np.tile([1.0, -2.0, 1.0], (len(i), 1)), np.zeros(len(i)))
        a = (J > 0) & (J < self.ny - 1)
        i, j = I[a], J[a]
        self.add(np.stack([self.idx(i, j - 1), self.idx(i, j), self.idx(i, j + 1)], 1), r * np.tile([1.0, -2.0, 1.0], (len(i), 1)), np.zeros(len(i)))
        a = (I < self.nz - 1) & (J < self.ny - 1)
        i, j = I[a], J[a]
        self.add(np.stack([self.idx(i, j), self.idx(i + 1, j), self.idx(i, j + 1), self.idx(i + 1, j + 1)], 1),
                 r * np.sqrt(2) * np.tile([1.0, -1.0, -1.0, 1.0], (len(i), 1)), np.zeros(len(i)))

    def data(self, zyx, w):
        """Próbki (z, y, x) z wagami w: interpolacja dwuliniowa pola w punkcie = x."""
        zyx = np.atleast_2d(zyx); w = np.broadcast_to(np.asarray(w, float), (len(zyx),))
        fz = np.clip(zyx[:, 0] / STEP, 0, self.nz - 1.001); fy = np.clip((zyx[:, 1] - self.y0) / STEP, 0, self.ny - 1.001)
        i = fz.astype(int); j = fy.astype(int); a = fz - i; b = fy - j
        sw = np.sqrt(w)
        self.add(np.stack([self.idx(i, j), self.idx(i + 1, j), self.idx(i, j + 1), self.idx(i + 1, j + 1)], 1),
                 sw[:, None] * np.stack([(1 - a) * (1 - b), a * (1 - b), (1 - a) * b, a * b], 1), sw * zyx[:, 2])

    def solve(self):
        A = sp.csr_matrix((np.concatenate(self.vals), (np.concatenate(self.rows), np.concatenate(self.cols))), shape=(self.n, self.nz * self.ny))
        b = np.concatenate(self.rhs)
        h = spsolve((A.T @ A + 1e-9 * sp.identity(A.shape[1])).tocsc(), A.T @ b)
        return h.reshape(self.nz, self.ny)

    def value(self, H, z, y):
        fz = np.clip(np.asarray(z) / STEP, 0, self.nz - 1.001); fy = np.clip((np.asarray(y) - self.y0) / STEP, 0, self.ny - 1.001)
        i = fz.astype(int); j = fy.astype(int); a = fz - i; b = fy - j
        return H[i, j] * (1 - a) * (1 - b) + H[i + 1, j] * a * (1 - b) + H[i, j + 1] * (1 - a) * b + H[i + 1, j + 1] * a * b


def build(end, body, cams):
    cfg = CFG[end]; sign = cfg["sign"]; x_end = body.x_rear if sign < 0 else body.x_front
    vs, us = seam(body, cfg)
    vv = np.linspace(0, 5, 1001); uu = np.interp(vv, vs, us)
    zy = body.section(uu, vv); cz, cy = zy[:, 0], zy[:, 1]
    print(f"{end}: szew {1000 * np.abs(us - x_end).min():.0f}..{1000 * np.abs(us - x_end).max():.0f} mm od końca, z do {cz.max():.3f}, y {cy.min():.3f}..{cy.max():.3f}")
    half = np.stack([np.concatenate([cz, [0.0]]), np.concatenate([cy, [cy[0]]])], 1)
    inner = Polygon(half).buffer(0)
    full = Polygon(np.vstack([half[:-1], half[-2::-1] * [-1, 1]])).buffer(0)          # obie połowy: punkty w osi auta należą do czoła
    core = full.buffer(-0.025)
    plate = Plate(cz.max() + 0.08, cy.min() - 0.08, cy.max() + 0.08)
    plate.smooth(LAMBDA)

    # 1. pas przy szwie (po stronie nadwozia), ważony zwrotem powierzchni ku czołu
    t = np.linspace(0.0, 0.04, 9)
    V, T = np.meshgrid(vv[::2], t, indexing="ij"); U = np.interp(V, vs, us) - sign * T
    P = body.point(U, V).reshape(-1, 3); nx = np.abs(body.normal(U, V, eps=3e-3)[..., 0]).ravel()
    w = np.clip((nx - 0.35) / 0.25, 0, 1)
    plate.data(np.stack([P[:, 2], P[:, 1], P[:, 0]], 1)[w > 0], w[w > 0])
    plate.data(np.stack([cz, cy, uu], 1), 3.0)                    # sam szew: wartość brzegowa także tam, gdzie poszycie jest strome
    # 2. punkty tworzące obrys na zdjęciach
    if cfg["gen_weight"] > 0:
        gen = generators(body, cfg, vs, us, cams)
        if len(gen):
            plate.data(gen, cfg["gen_weight"])
    # 3. punkty zmierzone
    rec = json.loads((ROOT / "reference" / "reconstruction.json").read_text())["points"]
    pins = [(n, np.array(rec[n]["xyz"])) for n in cfg["landmarks"] if n in rec]
    symf = ROOT / "reference" / "sym_points.json"
    if symf.exists():
        for q in json.loads(symf.read_text())["points"]:
            p = np.array(q["xyz"])
            if (p[0] > 0) == (sign > 0) and q.get("rms_px", 0) < 6 and not q["name"].startswith("plate"):
                pins.append((q["view"] + ":" + q["name"], p))
    if sign < 0:
        # Tablica jest płaska, więc pod jej dolną krawędzią klapa leży w osi auta na tej samej głębokości co przy narożnikach wnęki.
        sym = {q["name"]: np.array(q["xyz"]) for q in json.loads(symf.read_text())["points"]} if symf.exists() else {}
        if "recess_bottom" in sym and "plate_show_bottom" in sym:
            a, b = sym["recess_bottom"], sym["plate_show_bottom"]
            pins.append(("oś: dolna krawędź wnęki tablicy", np.array([(a[0] + b[0]) / 2, a[1], 0.0])))
    used = []
    for n, p in pins:
        p = p.copy(); p[0] = max(p[0], x_end) if sign < 0 else min(p[0], x_end)      # długość z dokumentów ma pierwszeństwo
        if core.contains(Point(abs(p[2]), p[1])):
            plate.data([[abs(p[2]), p[1], p[0]]], PIN_W); used.append((n, p))
        else:
            print(f"  punkt {n} leży przy szwie lub na boku (pominięty): zmierzony x={p[0]:+.3f}, tabele {table_x(body, abs(p[2]), p[1], sign):+.3f}")
    # 4. skrajny punkt auta: długość z dokumentów. Czoło nie może wyjść poza x_end, a w osi auta ma go osiągnąć.
    y_pole = float(body.keys(np.array(x_end))[0, 1])
    plate.data([[0.0, y_pole, x_end]], PIN_W)
    Z, Y = np.meshgrid(np.arange(plate.nz) * STEP, plate.y0 + np.arange(plate.ny) * STEP, indexing="ij")
    ins = np.array([inner.buffer(0.01).contains(Point(z, y)) for z, y in zip(Z.ravel(), Y.ravel())]).reshape(Z.shape)
    pl = plate
    for it in range(8):
        H = pl.solve()
        over = ins & ((H < x_end - 2e-4) if sign < 0 else (H > x_end + 2e-4))
        ext = (H[ins].min() if sign < 0 else H[ins].max())
        print(f"  iteracja {it}: skrajny x = {ext:.4f} (cel {x_end:.4f}), węzłów poza długością: {int(over.sum())}")
        if not over.any():
            break
        pl.data(np.stack([Z[over], Y[over], np.full(int(over.sum()), x_end)], 1), 3.0)
    for n, p in used:
        print(f"  punkt {n:28s} zmierzony x={p[0]:+.3f}  czoło {float(pl.value(H, abs(p[2]), p[1])):+.3f}  tabele {table_x(body, abs(p[2]), p[1], sign):+.3f}")
    # siatka z odbiciem (3 kolumny) dla gładkiej pochodnej w osi auta
    Hm = np.vstack([H[3:0:-1], H])
    spec = {"extent": cfg["extent"], "seam_plane": round(float(x_end - sign * cfg["depth"]), 5), "seam_v": np.round(vs, 4).tolist(), "seam_u": np.round(us, 5).tolist(), "pole_y": cfg["pole_y"],
            "grid": {"z0": -3 * STEP, "y0": round(pl.y0, 5), "step": STEP, "x": np.round(Hm, 5).tolist()},
            "pins": [{"name": n, "xyz": np.round(p, 4).tolist()} for n, p in used]}
    return spec


def table_x(body, z, y, sign):
    """x poszycia z tabel widziany wzdłuż osi x w punkcie (z, y) czoła."""
    x_end = body.x_rear if sign < 0 else body.x_front
    u = x_end - sign * np.linspace(0.0, 0.45, 226); v = np.linspace(0, 5, 251)
    U, V = np.meshgrid(u, v, indexing="ij"); P = body.point(U, V)
    d = (P[..., 2] - z) ** 2 + (P[..., 1] - y) ** 2
    cand = np.argwhere(d < d.min() + 1e-5)
    xs = P[cand[:, 0], cand[:, 1], 0]
    return float(xs.min() if sign < 0 else xs.max())


def main():
    ends = [a for a in sys.argv[1:] if a in CFG] or ["rear"]
    body = Body(json.loads((ROOT / "generator" / "shape.json").read_text()), caps=None)
    cams = load_cameras()
    caps = json.loads(CAPS.read_text()) if CAPS.exists() else {}
    caps["note"] = "Czoła auta jako pola głębokości x = H(z, y). Liczone przez tools/end_caps.py z generator/shape.json i punktów zmierzonych na zdjęciach."
    for end in ends:
        caps[end] = build(end, body, cams)
    CAPS.write_text(json.dumps(caps))
    print("zapisano", CAPS, CAPS.stat().st_size // 1024, "kB")


if __name__ == "__main__":
    main()
