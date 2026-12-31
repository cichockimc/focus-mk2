"""Tył auta za przekrojem-szwem jako jedna gładka powierzchnia x = H(z, y).

Na każdej wysokości y obrys w planie składa się z dwóch łuków:
  środek   S(z) = a z^2                      dla z <= z1        (lico klapy, szyby i zderzaka)
  narożnik stożkowa od (z1, a z1^2) do szwu  dla z1 < z <= W    (styczna do środka i do boku nadwozia na szwie)
gdzie S to odległość od profilu w osi: x = P(y) + S(z, y). Szerokość W(y) i kierunek boku na szwie pochodzą
z przekrojów nadwozia (generator/shape.json), więc tył schodzi się z bokami bez załamania i bez pasa mieszania.
Niewiadome: profil w osi P(y) (gęsto, żeby zmieścił półkę zderzaka) oraz trzy liczby kształtu planu na kilku
wysokościach (udział łuku środkowego, jego wygięcie, pełność narożnika). Dopasowanie: obrysy na zdjęciach,
punkty zmierzone na zdjęciach i długość auta z dokumentów.

python tools/sweep2.py            -> podmienia "rear" w generator/caps.json
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from scipy.interpolate import griddata, PchipInterpolator
from scipy.ndimage import gaussian_filter, gaussian_filter1d
from scipy.optimize import least_squares
from shapely.geometry import Point, Polygon

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "generator")); sys.path.insert(0, str(ROOT / "tools"))
from surface import Body, CAPS  # noqa: E402
import end_caps as ec  # noqa: E402
import sweep_caps as sc  # noqa: E402
from silhouette import load_cameras  # noqa: E402

STEP = ec.STEP
# depth: szew 41 cm od końca auta, tam gdzie przekroje nadwozia zgadzają się z punktami krawędzi lampy (kilka mm);
# bliżej końca przekroje x = const są za wąskie o 5-7 cm, bo obrysy na zdjęciach nie widzą narożnika pod lampą
CFG = {"sign": -1, "extent": 0.60, "depth": 0.41, "y_max": 1.60, "y_min": 0.345, "pole_y": 0.56,
       "landmarks": ["badge_rear", "focus_script", "rearfog_inner_top_R", "rearfog_outer_top_R", "taillamp_low_R"]}
KN = [0.345, 0.47, 0.60, 0.675, 0.735, 0.90, 1.06, 1.14]     # wysokości węzłów kształtu planu; ostatni węzeł to góra czoła
DY = 0.0125
VIEWS = ["AR", "FR", "GS", "GR"]
VIEW_W = {"FR": 0.5}       # kamera FR gorzej zgadza się z resztą przy lampie (rzut punktów krawędzi lampy o kilka cm obok)
BOTTOM = 0.04              # pas przejścia do spodu auta


def plan(z, W, sB, z1, a, SB, w):
    """Odległość S(z) od profilu w osi dla jednego albo wielu wierszy (tablice rozgłaszane)."""
    SA = a * z1 ** 2; sA = 2 * a * z1
    m = (SB - SA) / np.maximum(W - z1, 1e-4)
    sBe = np.maximum(sB, 1.08 * m)
    zc = (SA - SB + sBe * W - sA * z1) / np.maximum(sBe - sA, 1e-6); SC = SA + sA * (zc - z1)
    al = (z1 - z) - 2 * w * (zc - z) + (W - z); be = -2 * (z1 - z) + 2 * w * (zc - z); ga = (z1 - z)
    disc = np.sqrt(np.maximum(be * be - 4 * al * ga, 0.0))
    qq = -0.5 * (be + np.where(be >= 0, 1.0, -1.0) * disc)
    with np.errstate(divide="ignore", invalid="ignore"):
        t1 = np.where(np.abs(al) > 1e-12, qq / al, -1.0); t2 = np.where(np.abs(qq) > 1e-12, ga / qq, -1.0)
    t = np.where((t1 >= -1e-9) & (t1 <= 1 + 1e-9), t1, t2); t = np.clip(np.nan_to_num(t, nan=0.0), 0.0, 1.0)
    den = (1 - t) ** 2 + 2 * w * t * (1 - t) + t ** 2
    Sc = ((1 - t) ** 2 * SA + 2 * w * t * (1 - t) * SC + t ** 2 * SB) / den
    return np.where(z <= z1, a * z ** 2, np.where(z <= W, Sc, SB + sBe * (z - W)))


class Ctx:
    def __init__(self, body):
        cfg = CFG; self.sign = sign = cfg["sign"]; self.body = body
        self.x_end = body.x_rear; self.xs = self.x_end - sign * cfg["depth"]
        self.vs, self.us = ec.seam(body, cfg)
        vv = np.linspace(0, 5, 1001); uu = np.interp(vv, self.vs, self.us)
        zy = body.section(uu, vv); cz, cy = zy[:, 0], zy[:, 1]
        half = np.stack([np.concatenate([cz, [0.0]]), np.concatenate([cy, [cy[0]]])], 1)
        self.full = Polygon(np.vstack([half[:-1], half[-2::-1] * [-1, 1]])).buffer(0)
        self.y_lo, self.y_hi = float(cy.min()), float(cy.max())
        self.nz = nz = int(np.ceil((cz.max() + 0.08) / STEP)) + 1; self.y0 = y0 = self.y_lo - 0.08
        self.ny = ny = int(np.ceil((self.y_hi + 0.08 - y0) / STEP)) + 1
        self.Z, self.Y = np.meshgrid(np.arange(nz) * STEP, y0 + np.arange(ny) * STEP, indexing="ij")
        self.ys = y0 + np.arange(ny) * STEP
        u = self.x_end - sign * np.linspace(0.0, cfg["depth"] + 0.2, 380); v = np.linspace(0, 5, 501)
        U, V = np.meshgrid(u, v, indexing="ij"); T = body.point(U, V).reshape(-1, 3)
        Ht = griddata(T[:, [2, 1]], T[:, 0], (self.Z, self.Y), method="linear")
        self.Ht = np.where(np.isfinite(Ht), Ht, griddata(T[:, [2, 1]], T[:, 0], (self.Z, self.Y), method="nearest"))
        # bok na szwie: szerokość W(y) i nachylenie dx/dz obrysu w planie, z dwóch sąsiednich przekrojów nadwozia
        on = np.abs(uu - self.xs) < 2e-3; last = np.where(on)[0].max()
        ya, za = cy[:last + 1], cz[:last + 1]; o = np.argsort(ya)
        d = 0.03; s2 = body.section(np.full_like(vv, self.xs - sign * d), vv); k2 = s2[:, 1] > self.y_lo - 0.03; o2 = np.argsort(s2[k2, 1])
        yr = np.clip(self.ys, self.y_lo, self.y_hi)
        W = np.interp(yr, ya[o], za[o]); W2 = np.interp(yr, s2[k2, 1][o2], s2[k2, 0][o2])
        self.W = np.maximum(W, 0.02)
        self.sB = gaussian_filter1d(1.0 / np.clip((W2 - W) / d, 0.08, 1e3), 4.0, mode="nearest")
        self.kn = np.arange(self.y_lo, self.y_hi + DY * 0.5, DY); self.kn[-1] = self.y_hi
        self.K = np.array([k for k in KN if k < self.y_hi - 0.04] + [self.y_hi]); self.nk = len(self.K)
        allp = sc.pins_for(sign, self.x_end, cfg["landmarks"])
        self.pins = [(n, p) for n, p in allp if self.full.buffer(-0.01).contains(Point(p[2], p[1])) and p[2] > 0.05]
        self.axis = [(n, p) for n, p in allp if p[2] <= 0.05 and self.y_lo < p[1] < self.y_hi]
        self.P0 = np.interp(self.kn, self.ys, gaussian_filter1d(self.Ht[0], 1.0, mode="nearest")); self.P0[-1] = self.xs
        bb = np.clip((self.Y - self.y_lo) / BOTTOM, 0.0, 1.0); self.bb = bb * bb * (3 - 2 * bb)
        inside = np.zeros(self.Z.shape, np.uint8)
        cv2.fillPoly(inside, [np.round(np.stack([(half[:, 1] - y0) / STEP, half[:, 0] / STEP], 1)).astype(np.int32)], 1)
        dist = cv2.distanceTransform(np.vstack([inside[:0:-1], inside]), cv2.DIST_L2, 5)[nz - 1:] * STEP
        sm = np.clip(dist / 0.03, 0.0, 1.0); self.sm = sm * sm * (3 - 2 * sm)        # przy szwie pole zostaje niewygładzone, żeby domykało się z bokami
        # górna krawędź czoła biegnie przez szybę: tam pole przechodzi w powierzchnię z przekrojów na pasie 7 cm,
        # żeby szyba nie miała załamania na szwie (w poprzek słupka z lampą pas zanika)
        top = np.ones(self.Z.shape, np.uint8); k1 = np.searchsorted(vv, 1.0)
        ln = np.round(np.stack([(cy[:k1] - y0) / STEP, cz[:k1] / STEP], 1)).astype(np.int32)
        cv2.polylines(top, [ln], False, 0, 1)
        dt = cv2.distanceTransform(np.vstack([top[:0:-1], top]), cv2.DIST_L2, 5)[nz - 1:] * STEP
        bt = np.clip(dt / 0.07, 0.0, 1.0); self.bt = bt * bt * (3 - 2 * bt)

    def unpack(self, q):
        n = len(self.kn); k = self.nk
        return q[:n], q[n:n + k], q[n + k:n + 2 * k], q[n + 2 * k:]

    def rows(self, q, y):
        P, eta, phi, rho = self.unpack(q); y = np.asarray(y, float)
        yc = np.clip(y, self.y_lo, self.y_hi)
        Pq = PchipInterpolator(self.kn, P)(yc)
        e, f, r = (PchipInterpolator(self.K, t)(yc) for t in (eta, phi, rho))
        W = np.interp(yc, self.ys, self.W); sB = np.interp(yc, self.ys, self.sB)
        SB = np.maximum(self.sign * (Pq - self.xs), 1e-4)
        z1 = f * W; a = e * SB / (z1 * (2 * W - z1))
        return Pq, W, sB, z1, a, SB, r / (1 - r)

    def at(self, q, z, y):
        Pq, W, sB, z1, a, SB, w = self.rows(q, y)
        return Pq - self.sign * plan(np.abs(z), W, sB, z1, a, SB, w)

    def field(self, q, smooth=True):
        Pq, W, sB, z1, a, SB, w = (t[None, :] for t in self.rows(q, self.ys))
        H = Pq - self.sign * plan(self.Z, W, sB, z1, a, SB, w)
        H = self.bb * self.bt * H + (1 - self.bb * self.bt) * self.Ht
        return self.sm * gaussian_filter(H, 1.2, mode="nearest") + (1 - self.sm) * H if smooth else H      # 6 mm: znika drobne falowanie między węzłami, półka zostaje

    def spec(self, q):
        H = self.field(q); cfg = CFG
        return {"extent": cfg["extent"], "seam_plane": round(float(self.xs), 5), "seam_v": np.round(self.vs, 4).tolist(),
                "seam_u": np.round(self.us, 5).tolist(), "pole_y": cfg["pole_y"],
                "grid": {"z0": -3 * STEP, "y0": round(float(self.y0), 5), "step": STEP, "x": np.round(np.vstack([H[3:0:-1], H]), 5).tolist()}}


def build(shape, cams, other=None, iters=24):
    import fit_joint as fj
    import raw
    from silhouette import View
    body = Body(shape, caps=None)
    ctx = Ctx(body); sign = ctx.sign; k = ctx.nk; n = len(ctx.kn)
    views = [View(v, cams[v]) for v in VIEWS]
    wheel_mask = {v.name: v.render(fj.WHEELS) for v in views}
    PZ = np.array([p[2] for _, p in ctx.pins]); PY = np.array([p[1] for _, p in ctx.pins]); PX = np.array([p[0] for _, p in ctx.pins])
    PS = np.array([0.012 if "lamp_side" in nm else (0.010 if ":" in nm else 0.006) for nm, _ in ctx.pins])   # punkty z symetrii i krzywych mają większy rozrzut
    AY = np.array([p[1] for _, p in ctx.axis]); AX = np.array([p[0] for _, p in ctx.axis])
    q0 = np.concatenate([ctx.P0, np.full(k, 0.30), np.full(k, 0.60), np.full(k, 0.50)])
    lo = np.concatenate([ctx.P0 - 0.12, np.full(k, 0.03), np.full(k, 0.30), np.full(k, 0.12)])
    hi = np.concatenate([ctx.P0 + 0.12, np.full(k, 0.97), np.full(k, 0.93), np.full(k, 0.80)])
    hub = 0.0015

    def shell_of(q):
        caps = {"rear": ctx.spec(q)}
        if other:
            caps.update(other)
        return [("Body", P, tri) for P, N, tri in raw.shell(Body(shape, caps=caps), 130, 6)]

    def res(q, sil=True):
        P, eta, phi, rho = ctx.unpack(q)
        r = []
        if sil:
            ms = shell_of(q)
            for v in views:
                m = v.render(ms, base=wheel_mask[v.name])
                r.append(fj.robust(v.distances(m) * v.weight * VIEW_W.get(v.name, 1.0)) * 0.5)
                if v is side:
                    r.append(edge_res(m))
        r.append((ctx.at(q, PZ, PY) - PX) / PS)
        if len(AY):
            r.append((PchipInterpolator(ctx.kn, P)(AY) - AX) / 0.005)
        d2 = np.diff(P, 2)
        r.append(hub * np.sqrt(2 * (np.sqrt(1 + (d2 / hub) ** 2) - 1)) / 0.0011)      # profil gładki, ale z miejscem na załamania (półka zderzaka)
        r.append(np.diff(eta) / 0.25); r.append(np.diff(phi) / 0.10); r.append(np.diff(rho) / 0.15)
        r.append((rho - 0.5) / 0.6); r.append((phi - 0.6) / 0.5)
        r.append(np.array([(P[-1] - ctx.xs) / 0.001, (P.min() - ctx.x_end) / 0.002]))    # góra czoła na szwie; długość z dokumentów
        if not sil:
            r.append((P - Pref[0]) / 0.03)          # bez obrysów: profil trzyma się punktu wyjścia tam, gdzie nie ma punktów zmierzonych
        return np.concatenate(r)

    Pref = [ctx.P0.copy()]
    # Krawędź tyłu na zdjęciu z boku, wiersz po wierszu. Odporna miara obrysu tłumi duże różnice (żeby błąd maski nie
    # ciągnął kształtu), więc półkę zderzaka (kilkanaście pikseli) trzeba dopasować wprost do położenia krawędzi.
    side = next(v for v in views if v.name == "GS"); cam = cams["GS"]
    rr = cam.project(np.array([[ctx.x_end + 0.1, 1.21, -0.55], [ctx.x_end + 0.05, 0.40, -0.55]]))[0][:, 1] * side.s
    rows_e = np.arange(int(rr[0]), int(rr[1]), 2); half = side.mask.shape[1] // 2
    edge_ph = np.array([half + np.where(side.mask[r, half:] > 0)[0].max() for r in rows_e], float)

    def edge_res(m):
        e = np.array([half + (np.where(m[r, half:] > 0)[0].max() if m[r, half:].any() else 0) for r in rows_e], float)
        return 12.0 * np.tanh((e - edge_ph) / 12.0) / (2.0 * side.s)

    def summary(q, tag):
        ms = shell_of(q)
        st = {v.name: v.stats(v.render(ms, base=wheel_mask[v.name])) for v in views}
        pe = np.abs(ctx.at(q, PZ, PY) - PX) * 1000
        print(f"  tył {tag}: " + "  ".join(f"{nm} IoU {s['iou']:.3f} śr {s['mean_px']:.1f}" for nm, s in st.items()) + f" | punkty mediana {np.median(pe):.0f} mm, max {pe.max():.0f} mm", flush=True)

    summary(q0, "start")
    step = np.concatenate([np.full(n, 0.005), np.full(k, 0.04), np.full(k, 0.04), np.full(k, 0.05)])
    # etap 1: same punkty zmierzone i gładkość (szybki), etap 2: razem z obrysami na zdjęciach
    pre = least_squares(lambda q: res(q, sil=False), np.clip(q0, lo + 1e-6, hi - 1e-6), bounds=(lo, hi), x_scale=step, max_nfev=400)
    summary(pre.x, "po punktach")
    out = least_squares(res, pre.x, bounds=(lo, hi), x_scale=step, diff_step=step / np.maximum(np.abs(pre.x), 1e-2), max_nfev=iters)
    q = out.x
    e0 = edge_res(side.render(shell_of(pre.x), base=wheel_mask["GS"])) * 2 * side.s; e1 = edge_res(side.render(shell_of(q), base=wheel_mask["GS"])) * 2 * side.s
    print(f"    krawędź tyłu na GS, px: przed śr {np.abs(e0).mean():.1f} max {np.abs(e0).max():.1f}; po śr {np.abs(e1).mean():.1f} max {np.abs(e1).max():.1f}; koszt {pre.cost:.0f} -> {out.cost:.0f}, {out.nfev} kroków")
    ext = q[:n].min()
    q[:n] += ctx.x_end - ext
    print(f"  tył: skrajny punkt profilu po dopasowaniu {ext:+.4f}, z długości {ctx.x_end:+.4f}: profil przesunięty o {1000 * (ctx.x_end - ext):+.1f} mm")
    summary(q, "koniec")
    P, eta, phi, rho = ctx.unpack(q)
    for (nm, p), e in sorted(zip(ctx.pins, ctx.at(q, PZ, PY) - PX), key=lambda t: -abs(t[1]))[:8]:
        print(f"    punkt {nm:30s} z={p[2]:.2f} y={p[1]:.2f}: czoło {1000 * e:+.0f} mm względem pomiaru")
    for nm, p in ctx.axis:
        print(f"    oś: {nm:26s} y={p[1]:.2f}: profil {float(PchipInterpolator(ctx.kn, P)(p[1])):+.3f}, pomiar {p[0]:+.3f}")
    Pq, W, sB, z1, a, SB, w = ctx.rows(q, ctx.K)
    print("    węzły y:", np.round(ctx.K, 3), "\n    a:", np.round(a, 3), " z1:", np.round(z1, 3), " W:", np.round(W, 3), " pełność:", np.round(rho, 2), " bok dx/dz:", np.round(sB, 2))
    print("    profil:", " ".join(f"{y:.2f}:{x:+.3f}" for y, x in zip(ctx.kn[::3], P[::3])))
    spec = ctx.spec(q)
    spec["profile"] = {"y": np.round(ctx.kn, 4).tolist(), "x": np.round(P, 5).tolist()}
    spec["plan"] = {"y": np.round(ctx.K, 4).tolist(), "a": np.round(a, 4).tolist(), "z1": np.round(z1, 4).tolist(), "W": np.round(W, 4).tolist(), "fullness": np.round(rho, 3).tolist()}
    spec["pins"] = [{"name": nm, "xyz": np.round(p, 4).tolist()} for nm, p in ctx.pins]
    return spec


def main():
    shape = json.loads((ROOT / "generator" / "shape.json").read_text())
    cams = load_cameras()
    caps = json.loads(CAPS.read_text()) if CAPS.exists() else {}
    other = {k: v for k, v in caps.items() if k == "front"}
    caps["rear"] = build(shape, cams, other=other, iters=int(sys.argv[1]) if len(sys.argv) > 1 else 24)
    caps["note"] = "Czoła auta jako pola głębokości x = H(z, y). Tył: tools/sweep2.py (profil w osi i obrys w planie styczny do boków na szwie); przód: tools/sweep_caps.py."
    CAPS.write_text(json.dumps(caps))
    print("zapisano", CAPS, CAPS.stat().st_size // 1024, "kB")


if __name__ == "__main__":
    main()
