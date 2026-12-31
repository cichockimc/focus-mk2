"""Głębokość punktów czoła auta z jednego zdjęcia, z symetrii nadwozia.

Para punktów symetrycznych względem osi auta (x, y, ±z) widziana na jednym skalibrowanym zdjęciu daje
cztery równania na trzy niewiadome, więc położenie w przestrzeni wynika z jednego zdjęcia. Dla pary
krawędzi (lewa i prawa, np. boki klapy) odpowiednik punktu z jednej krawędzi jest szukany na drugiej.
Wejście: reference/sym_pairs.json (piksele oryginałów), reference/cameras.json.
Wynik: reference/sym_points.json. Użycie: python tools/sym_points.py
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from silhouette import load_cameras


def solve_pair(cam, a, b, x0):
    """Zwraca (xyz z z >= 0, rms px). a i b to piksele obu punktów; przypisanie do stron jest sprawdzane w obie strony."""
    best = None
    for pr, pl in ((a, b), (b, a)):
        def res(q):
            uv, _ = cam.project(np.array([[q[0], q[1], abs(q[2])], [q[0], q[1], -abs(q[2])]]))
            return (uv - np.array([pr, pl], float)).ravel()
        r = least_squares(res, x0)
        if best is None or r.cost < best[1]:
            best = (np.array([r.x[0], r.x[1], abs(r.x[2])]), r.cost)
    return best[0], float(np.sqrt(best[1] / 2))


def along(poly, s):
    poly = np.asarray(poly, float); seg = np.linalg.norm(np.diff(poly, axis=0), axis=1); cum = np.concatenate([[0], np.cumsum(seg)])
    d = np.clip(s, 0, 1) * cum[-1]; k = min(np.searchsorted(cum, d, side="right") - 1, len(seg) - 1)
    return poly[k] + (poly[k + 1] - poly[k]) * (d - cum[k]) / max(seg[k], 1e-9)


def solve_edge(cam, edge_a, edge_b, x0, n=7):
    """Punkty wzdłuż krawędzi a; odpowiednik każdego szukany na krawędzi b."""
    out = []
    for t in np.linspace(0.08, 0.92, n):
        pa = along(edge_a, t); best = None
        for s0 in (0.2, 0.5, 0.8):
            for sign in (1.0, -1.0):
                def res(q):
                    uv, _ = cam.project(np.array([[q[0], q[1], sign * abs(q[2])], [q[0], q[1], -sign * abs(q[2])]]))
                    return np.concatenate([uv[0] - pa, uv[1] - along(edge_b, q[3])])
                r = least_squares(res, list(x0) + [s0], bounds=([-4, 0, 0, 0], [4, 2, 1.2, 1]))
                if best is None or r.cost < best[1]:
                    best = (r.x, r.cost)
        q = best[0]
        if 0.02 < q[3] < 0.98:
            out.append((np.array([q[0], q[1], abs(q[2])]), float(np.sqrt(best[1] / 2))))
    return out


def ray(cam, px):
    C = -cam.R.T @ cam.t; d = cam.R.T @ np.linalg.inv(cam.K) @ np.array([px[0], px[1], 1.0])
    return C, d / np.linalg.norm(d)


def signed_dist(poly, p):
    poly = np.asarray(poly, float); best = None
    for a, b in zip(poly[:-1], poly[1:]):
        ab = b - a; t = np.clip(((p - a) @ ab) / (ab @ ab), 0, 1); d = np.linalg.norm(p - (a + t * ab))
        cr = ab[0] * (p - a)[1] - ab[1] * (p - a)[0]
        if best is None or d < abs(best):
            best = d * (1.0 if cr >= 0 else -1.0)
    return best


def two_view_point(cams, obs):
    def res(q):
        return np.concatenate([cams[v].project(q[None])[0][0] - np.array(px, float) for v, px in obs.items()])
    r = least_squares(res, [-2.0, 0.7, 0.5])
    return r.x, float(np.sqrt(np.mean(r.fun ** 2)))


def two_view_curve(cams, va, pa, vb, pb, n=7):
    """Punkty krzywej: promień z widoku a przecięty ze stożkiem promieni krzywej z widoku b."""
    from scipy.optimize import brentq
    out = []
    for s in np.linspace(0.06, 0.94, n):
        C, d = ray(cams[va], along(pa, s))
        f = lambda lam: signed_dist(pb, cams[vb].project((C + lam * d)[None])[0][0])
        ls = np.linspace(2.0, 10.0, 260); fs = [f(l) for l in ls]
        for k in range(len(ls) - 1):
            if fs[k] * fs[k + 1] < 0 and abs(fs[k]) < 30 and abs(fs[k + 1]) < 30:
                P = C + brentq(f, ls[k], ls[k + 1]) * d
                # kąt przecięcia: jak szybko punkt schodzi z krzywej b przy ruchu po promieniu (px na cm)
                out.append((P, abs(f(ls[k] + 0.01) - f(ls[k])) ))
                break
    return out


def main():
    cams = load_cameras()
    spec = json.loads((ROOT / "reference" / "sym_pairs.json").read_text())
    res = {"note": "Punkty czoła auta z symetrii na pojedynczych zdjęciach (tools/sym_points.py). xyz w metrach, z >= 0.", "points": []}
    for key in [k for k in spec if k.startswith("two_view")]:
        tv = spec[key]
        for name, obs in tv.get("points", {}).items():
            p, rms = two_view_point(cams, obs)
            res["points"].append({"view": "+".join(obs), "name": name, "xyz": np.round([p[0], p[1], abs(p[2])], 4).tolist(), "rms_px": round(rms, 2)})
            print(f"{'+'.join(obs)} {name:25s} x={p[0]:+.3f} y={p[1]:.3f} z={abs(p[2]):.3f}  rms {rms:.1f} px")
        for name, ((va, pa), (vb, pb)) in tv.get("curves", {}).items():
            for k, (p, sens) in enumerate(two_view_curve(cams, va, pa, vb, pb, n=tv.get("n", 7))):
                if sens < 1.0:
                    continue        # promień prawie styczny do krzywej na drugim zdjęciu: punkt niepewny
                res["points"].append({"view": f"{va}+{vb}", "name": f"{name}#{k}", "xyz": np.round([p[0], p[1], abs(p[2])], 4).tolist(), "rms_px": 0.0})
                print(f"{va}+{vb} {name+'#'+str(k):25s} x={p[0]:+.3f} y={p[1]:.3f} z={abs(p[2]):.3f}  ({sens:.1f} px/cm)")
    for view, items in spec.items():
        if view == "note" or view.startswith("two_view"):
            continue
        cam = cams[view]; x0 = [2.0 if items.get("end") == "front" else -2.0, 0.7, 0.4]
        for name, (a, b) in items.get("pairs", {}).items():
            p, rms = solve_pair(cam, a, b, x0)
            res["points"].append({"view": view, "name": name, "xyz": np.round(p, 4).tolist(), "rms_px": round(rms, 2)})
            print(f"{view} {name:28s} x={p[0]:+.3f} y={p[1]:.3f} z={p[2]:.3f}  rms {rms:.1f} px")
        for name, (ea, eb) in items.get("edges", {}).items():
            for k, (p, rms) in enumerate(solve_edge(cam, ea, eb, x0)):
                res["points"].append({"view": view, "name": f"{name}#{k}", "xyz": np.round(p, 4).tolist(), "rms_px": round(rms, 2)})
                print(f"{view} {name+'#'+str(k):28s} x={p[0]:+.3f} y={p[1]:.3f} z={p[2]:.3f}  rms {rms:.1f} px")
        for name, a in items.get("center", {}).items():
            # punkt w osi auta: promień przez piksel przecięty z płaszczyzną z = 0
            C = -cam.R.T @ cam.t; d = cam.R.T @ np.linalg.inv(cam.K) @ np.array([a[0], a[1], 1.0]); t = -C[2] / d[2]; p = C + t * d
            res["points"].append({"view": view, "name": name, "xyz": np.round(p, 4).tolist(), "rms_px": 0.0})
            print(f"{view} {name:28s} x={p[0]:+.3f} y={p[1]:.3f} z=0 (oś)")
    (ROOT / "reference" / "sym_points.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
