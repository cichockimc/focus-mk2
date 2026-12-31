"""Czoła auta (tył, przód) jako powierzchnie przeciągane: generator/caps.json.

Zamiast „najgładszej powierzchni przez punkty" (tools/end_caps.py) czoło ma postać
    x(z, y) = P(y) -/+ S(|z|, y),      S = a(y) z^2 + b(y) max(0, |z| - z1(y))^2
P(y) to profil w osi auta, S to ugięcie w planie (łagodny łuk, od z1 szybkie zawinięcie narożnika).
Przetłoczenia biegną więc poziomo przez całą szerokość, a powierzchnia jest gładka w poprzek auta z konstrukcji.
Parametry (P w węzłach co 2,5 cm, a, b, z1 w kilku wysokościach) są dopasowane łącznie do:
  - obrysów auta na zdjęciach (rzut z boku GS, rzuty GR / GF i ujęcia ukośne), liczonych przez rzut bryły z czołem,
  - punktów zmierzonych na zdjęciach (reference/sym_points.json, reference/reconstruction.json),
  - długości auta z dokumentów (skrajny punkt profilu).
Przy szwie czoło przechodzi płynnie w poszycie z tabel. Zdjęcie z boku jest robione z kilku metrów, więc jego
obrys tworzy bliższy narożnik auta, a nie oś: dlatego profil wynika z dopasowania rzutów, nie z odczytu obrysu.
Użycie: python tools/sweep_caps.py [rear] [front]
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from scipy.interpolate import griddata, PchipInterpolator
from scipy.ndimage import gaussian_filter1d
from scipy.optimize import least_squares
from shapely.geometry import Point, Polygon

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "generator")); sys.path.insert(0, str(ROOT / "tools"))
from surface import Body, CAPS
from silhouette import load_cameras
from views import PHOTOS, FILES
import end_caps as ec

STEP = ec.STEP
SIDE_VIEW = "GS"
KNOTS = {"rear": [0.345, 0.47, 0.60, 0.72, 0.90, 1.06], "front": [0.235, 0.38, 0.52, 0.66, 0.80]}
BLEND = 0.06          # szerokość pasa przejścia przy szwie, m


def pins_for(sign, x_end, landmarks):
    rec = json.loads((ROOT / "reference" / "reconstruction.json").read_text())["points"]
    pts = [(n, np.array(rec[n]["xyz"], float)) for n in landmarks if n in rec]
    sp = ROOT / "reference" / "sym_points.json"
    if sp.exists():
        for q in json.loads(sp.read_text())["points"]:
            p = np.array(q["xyz"], float)
            if (p[0] > 0) == (sign > 0) and q.get("rms_px", 0) < 6 and not q["name"].startswith("plate"):
                pts.append((q["view"] + ":" + q["name"], p))
    for n, p in pts:
        p[2] = abs(p[2])
    return pts


class Sweep:
    def __init__(self, sign, knots, ys, P):
        self.sign = sign; self.k = np.array(knots); self.ys = ys; self.P = P.copy()
        n = len(knots)
        self.q = np.concatenate([np.full(n, 0.14), np.full(n, 1.5), np.full(n, 0.46)])     # a, b, z1 w węzłach

    def abz(self, y, q=None):
        q = self.q if q is None else q; n = len(self.k)
        return np.interp(y, self.k, q[:n]), np.interp(y, self.k, q[n:2 * n]), np.interp(y, self.k, q[2 * n:])

    def S(self, z, y, q=None):
        a, b, z1 = self.abz(y, q); z = np.abs(z)
        return a * z ** 2 + b * np.maximum(z - z1, 0.0) ** 2

    def x(self, z, y, q=None):
        return np.interp(y, self.ys, self.P) - self.sign * self.S(z, y, q)

    def fit_plan(self, pins, rim, w_rim=0.25):
        n = len(self.k)
        Z = np.array([p[2] for _, p in pins]); Y = np.array([p[1] for _, p in pins]); X = np.array([p[0] for _, p in pins])
        lo = np.concatenate([np.zeros(n), np.zeros(n), np.full(n, 0.25)]); hi = np.concatenate([np.full(n, 0.6), np.full(n, 6.0), np.full(n, 0.68)])

        def res(q):
            r = [(self.x(Z, Y, q) - X) / 0.008, w_rim * (self.x(rim[:, 0], rim[:, 1], q) - rim[:, 2]) / 0.008]
            for part, scale in ((q[:n], 0.06), (q[n:2 * n], 1.5), (q[2 * n:], 0.08)):      # parametry zmieniają się z wysokością powoli
                r.append(np.diff(part) / scale)
            return np.concatenate(r)

        out = least_squares(res, np.clip(self.q, lo + 1e-6, hi - 1e-6), bounds=(lo, hi), loss="soft_l1", f_scale=1.5)
        self.q = out.x
        return np.abs(self.x(Z, Y) - X)


VIEWS_FOR = {"rear": ["AR", "FR", "GS", "GR"], "front": ["BF", "AF", "GS", "GF"]}
DY = 0.025


class Context:
    def __init__(self, end, body):
        cfg = ec.CFG[end]; self.end = end; self.cfg = cfg; self.sign = sign = cfg["sign"]; self.body = body
        self.x_end = x_end = body.x_rear if sign < 0 else body.x_front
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
        u = x_end - sign * np.linspace(0.0, 0.50, 320); v = np.linspace(0, 5, 501)
        U, V = np.meshgrid(u, v, indexing="ij"); T = body.point(U, V).reshape(-1, 3)
        Ht = griddata(T[:, [2, 1]], T[:, 0], (self.Z, self.Y), method="linear")
        self.Ht = np.where(np.isfinite(Ht), Ht, griddata(T[:, [2, 1]], T[:, 0], (self.Z, self.Y), method="nearest"))
        inside = np.zeros(self.Z.shape, np.uint8)
        cv2.fillPoly(inside, [np.round(np.stack([(half[:, 1] - y0) / STEP, half[:, 0] / STEP], 1)).astype(np.int32)], 1)
        insm = np.vstack([inside[:0:-1], inside])
        d = cv2.distanceTransform(insm, cv2.DIST_L2, 5)[nz - 1:] * STEP
        beta = np.clip(d / BLEND, 0.0, 1.0); self.beta = beta * beta * (3 - 2 * beta)
        self.kn = np.arange(self.y_lo - 1e-9, self.y_hi + DY, DY); self.kn[-1] = max(self.kn[-1], self.y_hi)       # węzły profilu
        allp = pins_for(sign, x_end, cfg["landmarks"])
        self.pins = [(n, p) for n, p in allp if self.full.buffer(-0.01).contains(Point(p[2], p[1])) and p[2] > 0.05]
        self.axis = [(n, p) for n, p in allp if p[2] <= 0.05 and self.y_lo < p[1] < self.y_hi]
        self.P0 = np.interp(self.kn, self.ys, gaussian_filter1d(self.Ht[0], 2.0, mode="nearest"))
        t = np.linspace(0.0, 0.03, 4); Vr, Tr = np.meshgrid(vv[::6], t, indexing="ij"); Ur = np.interp(Vr, self.vs, self.us) - sign * Tr
        R3 = body.point(Ur, Vr).reshape(-1, 3); nxr = np.abs(body.normal(Ur, Vr, eps=3e-3)[..., 0]).ravel()
        keep = (nxr > 0.5) & (R3[:, 2] > 0.45) & (R3[:, 1] > self.y_lo + 0.03) & (R3[:, 1] < self.y_hi - 0.03)
        self.rim = np.stack([R3[:, 2], R3[:, 1], R3[:, 0]], 1)[keep]
        self.nk = len(KNOTS[end])

    def unpack(self, q):
        n = len(self.kn); k = self.nk
        return q[:n], q[n:n + k], q[n + k:n + 2 * k], q[n + 2 * k:]

    def _params(self, q, y):
        """Profil i parametry planu na wysokości y: interpolacja gładka (PCHIP), żeby między węzłami nie było załamań."""
        P, a, b, z1 = self.unpack(q); K = np.array(KNOTS[self.end])
        yc = np.clip(y, self.kn[0], self.kn[-1]); yk = np.clip(y, K[0], K[-1])
        return PchipInterpolator(self.kn, P)(yc), PchipInterpolator(K, a)(yk), PchipInterpolator(K, b)(yk), PchipInterpolator(K, z1)(yk)

    def field(self, q):
        Pq, a, b, z1 = self._params(q, self.ys)
        z = self.Z
        S = a[None, :] * z ** 2 + b[None, :] * np.maximum(z - z1[None, :], 0.0) ** 2
        return self.beta * (Pq[None, :] - self.sign * S) + (1 - self.beta) * self.Ht

    def at(self, q, z, y):
        Pq, a, b, z1 = self._params(q, np.asarray(y, float)); z = np.abs(z)
        return Pq - self.sign * (a * z ** 2 + b * np.maximum(z - z1, 0.0) ** 2)

    def spec(self, q):
        H = self.field(q); cfg = self.cfg
        return {"extent": cfg["extent"], "seam_plane": round(float(self.x_end - self.sign * cfg["depth"]), 5), "seam_v": np.round(self.vs, 4).tolist(),
                "seam_u": np.round(self.us, 5).tolist(), "pole_y": cfg["pole_y"],
                "grid": {"z0": -3 * STEP, "y0": round(float(self.y0), 5), "step": STEP, "x": np.round(np.vstack([H[3:0:-1], H]), 5).tolist()}}


def build(end, shape, cams, other=None, iters=22):
    import fit_joint as fj
    import raw
    from silhouette import View
    body = Body(shape, caps=None)
    ctx = Context(end, body); sign = ctx.sign; k = ctx.nk; n = len(ctx.kn)
    views = [View(v, cams[v]) for v in VIEWS_FOR[end]]
    wheel_mask = {v.name: v.render(fj.WHEELS) for v in views}
    PZ = np.array([p[2] for _, p in ctx.pins]); PY = np.array([p[1] for _, p in ctx.pins]); PX = np.array([p[0] for _, p in ctx.pins])
    AY = np.array([p[1] for _, p in ctx.axis]); AX = np.array([p[0] for _, p in ctx.axis])
    q0 = np.concatenate([ctx.P0, np.full(k, 0.12), np.full(k, 1.6), np.full(k, 0.46)])
    lo = np.concatenate([ctx.P0 - 0.12, np.zeros(k), np.zeros(k), np.full(k, 0.25)]); hi = np.concatenate([ctx.P0 + 0.12, np.full(k, 0.9), np.full(k, 6.0), np.full(k, 0.66)])

    def shell_of(q):
        caps = {end: ctx.spec(q)}
        if other:
            caps.update(other)
        b = Body(shape, caps=caps)
        return [("Body", P, tri) for P, N, tri in raw.shell(b, 130, 6)]

    def res(q, parts=False):
        ms = shell_of(q)
        P, a, b, z1 = ctx.unpack(q)
        r = [fj.robust(v.distances(v.render(ms, base=wheel_mask[v.name])) * v.weight) * 0.5 for v in views]
        r.append((ctx.at(q, PZ, PY) - PX) / 0.006)
        if len(ctx.rim):
            r.append(0.35 * (ctx.at(q, ctx.rim[:, 0], ctx.rim[:, 1]) - ctx.rim[:, 2]) / 0.006)
        if len(AY):
            r.append((PchipInterpolator(ctx.kn, P)(AY) - AX) / 0.005)
        r.append(np.diff(P, 2) / 0.006)                                    # profil: łagodny, ale z miejscem na przetłoczenia
        r.append(np.diff(a) / 0.15); r.append(np.diff(b) / 1.5); r.append(np.diff(z1) / 0.08)
        ext = P.min() if sign < 0 else P.max()
        r.append(np.array([(ext - ctx.x_end) / 0.002]))                    # długość z dokumentów
        return r if parts else np.concatenate(r)

    def summary(q, tag):
        r = res(q, parts=True); ms = shell_of(q)
        st = {v.name: v.stats(v.render(ms, base=wheel_mask[v.name])) for v in views}
        pe = np.abs(ctx.at(q, PZ, PY) - PX) * 1000
        print(f"  {end} {tag}: " + "  ".join(f"{nm} IoU {s['iou']:.3f} śr {s['mean_px']:.1f}" for nm, s in st.items()) + f" | punkty mediana {np.median(pe):.0f} mm, max {pe.max():.0f} mm")

    summary(q0, "start")
    step = np.concatenate([np.full(n, 0.006), np.full(k, 0.03), np.full(k, 0.3), np.full(k, 0.03)])
    out = least_squares(res, np.clip(q0, lo + 1e-6, hi - 1e-6), bounds=(lo, hi), x_scale=step, diff_step=step / np.maximum(np.abs(q0), 1e-2), max_nfev=iters)
    q = out.x
    Pq = q[:n]; ext = Pq.min() if sign < 0 else Pq.max()
    q[:n] += ctx.x_end - ext                       # długość z dokumentów: skrajny punkt profilu dokładnie na końcu auta
    print(f"  {end}: skrajny punkt profilu po dopasowaniu {ext:+.4f}, z długości {ctx.x_end:+.4f}: profil przesunięty o {1000 * (ctx.x_end - ext):+.1f} mm")
    summary(q, "koniec")
    P, a, b, z1 = ctx.unpack(q)
    for (nm, p), e in sorted(zip(ctx.pins, ctx.at(q, PZ, PY) - PX), key=lambda t: -abs(t[1]))[:6]:
        print(f"    punkt {nm:30s} z={p[2]:.2f} y={p[1]:.2f}: czoło {1000 * e:+.0f} mm względem pomiaru")
    for nm, p in ctx.axis:
        print(f"    oś: {nm:26s} y={p[1]:.2f}: profil {float(PchipInterpolator(ctx.kn, P)(p[1])):+.3f}, pomiar {p[0]:+.3f}")
    print("    węzły y:", KNOTS[end], " a:", np.round(a, 3), " b:", np.round(b, 2), " z1:", np.round(z1, 3))
    print("    profil:", " ".join(f"{y:.2f}:{x:+.3f}" for y, x in zip(ctx.kn[::2], P[::2])))
    spec = ctx.spec(q)
    spec["profile"] = {"y": np.round(ctx.kn, 4).tolist(), "x": np.round(P, 5).tolist()}
    spec["plan"] = {"y": KNOTS[end], "a": np.round(a, 4).tolist(), "b": np.round(b, 3).tolist(), "z1": np.round(z1, 4).tolist()}
    spec["pins"] = [{"name": nm, "xyz": np.round(p, 4).tolist()} for nm, p in ctx.pins]
    return spec


def main():
    ends = [a for a in sys.argv[1:] if a in ec.CFG] or ["rear", "front"]
    shape = json.loads((ROOT / "generator" / "shape.json").read_text())
    cams = load_cameras()
    caps = {}
    for end in ends:
        caps[end] = build(end, shape, cams, other={k: v for k, v in caps.items()})
    caps["note"] = "Czoła auta jako pola głębokości x = H(z, y): profil w osi i ugięcie w planie dopasowane do obrysów na zdjęciach i punktów zmierzonych (tools/sweep_caps.py)."
    CAPS.write_text(json.dumps(caps))
    print("zapisano", CAPS, CAPS.stat().st_size // 1024, "kB")


if __name__ == "__main__":
    main()
