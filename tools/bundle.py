"""Wyznaczenie kamer i punktów 3D z ręcznie zaznaczonych punktów na zdjęciach.

Skalę ustala rozstaw osi z dokumentacji (2640 mm). Oś symetrii wynika z par
punktów lewy/prawy i punktów leżących w osi auta. Pozostałe wymiary (długość,
wysokość, zwisy) NIE są tu narzucane: służą później do kontroli.

Użycie: python tools/bundle.py reference/landmarks.json out/bundle.json
"""
import json
import sys

import cv2
import numpy as np
from scipy.optimize import least_squares

WHEELBASE = 2.640  # m, źródła w reference/dimensions.json
SIGMA_PX = 3.0


def rodrigues(r):
    return cv2.Rodrigues(np.asarray(r, float))[0]


def project(K3, rvec, t, X):
    f, cx, cy = K3
    Xc = X @ rodrigues(rvec).T + t
    return np.stack([f * Xc[:, 0] / Xc[:, 2] + cx, f * Xc[:, 1] / Xc[:, 2] + cy], 1)


class Problem:
    def __init__(self, data, skip=()):
        self.views = list(data["views"])
        self.size = {v: data["views"][v]["size"] for v in self.views}
        self.names = [n for n in data["points"] if n not in skip]
        self.pts = data["points"]
        self.ellipses = data.get("ellipses", {})
        self.slices = {}
        n = 4  # h, zc, promień obrysu kołpaka, cofnięcie obrysu względem środka
        for name in self.names:
            k = self.pts[name]["kind"]
            m = {"wheel": 0, "ground": 2, "center": 2, "free": 3, "sym": 3}[k]
            self.slices[name] = slice(n, n + m)
            n += m
        self.cam0 = n
        self.n = n + 9 * len(self.views)

    def xyz(self, p, name):
        k = self.pts[name]["kind"]
        s = p[self.slices[name]]
        if k == "wheel":
            return {"": np.array([self.pts[name]["x"], p[0], p[1]])}
        if k == "ground":
            return {"": np.array([s[0], 0.0, s[1]])}
        if k == "center":
            return {"": np.array([s[0], s[1], 0.0])}
        if k == "free":
            return {"": s.copy()}
        return {"_R": np.array([s[0], s[1], abs(s[2])]), "_L": np.array([s[0], s[1], -abs(s[2])])}

    def cam(self, p, v):
        i = self.cam0 + 9 * self.views.index(v)
        c = p[i:i + 9]
        return c[:3], c[3:6], c[6:9]

    def initial(self):
        p = np.zeros(self.n)
        p[0], p[1], p[2], p[3] = 0.30, 0.87, 0.215, 0.03
        for name in self.names:
            g = self.pts[name]["guess"]
            k = self.pts[name]["kind"]
            if k == "ground":
                p[self.slices[name]] = [g[0], g[2]]
            elif k == "center":
                p[self.slices[name]] = [g[0], g[1]]
            elif k in ("free", "sym"):
                p[self.slices[name]] = g
        for v in self.views:
            W, H = self.size[v]
            X, uv = self.pairs(p, v)
            best = None
            for fr in (0.8, 1.0, 1.3, 1.7, 2.2, 3.0):
                f = fr * W
                K = np.array([[f, 0, W / 2], [0, f, H / 2], [0, 0, 1.0]])
                ok, rvec, t = cv2.solvePnP(X, uv, K, None, flags=cv2.SOLVEPNP_EPNP)
                ok, rvec, t = cv2.solvePnP(X, uv, K, None, rvec, t, True, cv2.SOLVEPNP_ITERATIVE)
                e = np.sqrt(((project((f, W / 2, H / 2), rvec.ravel(), t.ravel(), X) - uv) ** 2).sum(1).mean())
                if best is None or e < best[0]:
                    best = (e, f, rvec.ravel(), t.ravel())
            i = self.cam0 + 9 * self.views.index(v)
            p[i:i + 9] = [best[1], W / 2, H / 2, *best[2], *best[3]]
            print(f"  init {v}: f={best[1]:.0f} rms={best[0]:.1f}px")
        return p

    def observations(self, name):
        q = self.pts[name]
        if q["kind"] == "sym":
            return [("_R", q.get("obs_R", {})), ("_L", q.get("obs_L", {}))]
        return [("", q.get("obs", {}))]

    def pairs(self, p, v):
        X, uv = [], []
        for name in self.names:
            xyz = self.xyz(p, name)
            for suf, obs in self.observations(name):
                if v in obs:
                    X.append(xyz[suf]); uv.append(obs[v])
        return np.array(X, float), np.array(uv, float)

    def residuals(self, p, prior_pp=150.0):
        out = []
        for v in self.views:
            X, uv = self.pairs(p, v)
            K3, rvec, t = self.cam(p, v)
            out.append(((project(K3, rvec, t, X) - uv) / SIGMA_PX).ravel())
            W, H = self.size[v]
            out.append(np.array([(K3[1] - W / 2) / prior_pp, (K3[2] - H / 2) / prior_pp]))
        # Rozstaw kół z dokumentacji: zewnętrzny bark opony leży ok. pół szerokości
        # bieżnika (opona 205 mm, bieżnik ~175 mm) za płaszczyzną środka koła.
        ang = np.linspace(0, 2 * np.pi, 24, endpoint=False)
        for v, wheels in self.ellipses.items():
            K3, rvec, t = self.cam(p, v)
            for wname, e in wheels.items():
                if e is None or e["touches_roi"] or wname not in self.pts:
                    continue
                c = np.array([self.pts[wname]["x"], p[0], p[1] - p[3]])
                X = c + p[2] * np.stack([np.cos(ang), np.sin(ang), 0 * ang], 1)
                d = project(K3, rvec, t, X) - e["center"]
                th = np.radians(e["angle_deg"])
                xe = np.cos(th) * d[:, 0] + np.sin(th) * d[:, 1]
                ye = -np.sin(th) * d[:, 0] + np.cos(th) * d[:, 1]
                r = np.sqrt((xe / e["axes"][0]) ** 2 + (ye / e["axes"][1]) ** 2)
                out.append(np.hypot(xe, ye) * (1 - 1 / np.maximum(r, 1e-6)) / SIGMA_PX * 0.5)
        for name in self.names:
            q = self.pts[name]
            if q["kind"] == "ground" and "track_mm" in q:
                z = q["track_mm"] / 2000.0 + 0.0875
                out.append(np.array([(p[self.slices[name]][1] - z) / 0.010]))
        return np.concatenate(out)

    def report(self, p):
        rep = {"axle_height_m": p[0], "cap_lateral_m": p[1], "cover_radius_m": p[2], "cover_edge_inset_m": p[3], "views": {}, "points": {}}
        for v in self.views:
            K3, rvec, t = self.cam(p, v)
            R = rodrigues(rvec)
            C = -R.T @ t
            X, uv = self.pairs(p, v)
            e = np.sqrt(((project(K3, rvec, t, X) - uv) ** 2).sum(1))
            rep["views"][v] = {"focal_px": K3[0], "principal": [K3[1], K3[2]], "R": R.tolist(), "t": t.tolist(),
                               "camera_position_m": C.tolist(), "rms_px": float(np.sqrt((e ** 2).mean())),
                               "max_px": float(e.max()), "n": int(len(e)), "size": self.size[v]}
        for name in self.names:
            for suf, obs in self.observations(name):
                xyz = self.xyz(p, name)[suf]
                err = {}
                for v, uv in obs.items():
                    K3, rvec, t = self.cam(p, v)
                    err[v] = float(np.linalg.norm(project(K3, rvec, t, xyz[None])[0] - uv))
                rep["points"][name + suf] = {"xyz": xyz.tolist(), "uv": obs, "err_px": err}
        return rep


def solve(data, skip=()):
    pr = Problem(data, skip)
    p0 = pr.initial()
    # etap 1: tylko kamery
    mask = np.zeros(pr.n, bool); mask[pr.cam0:] = True
    def cams_only(c):
        q = p0.copy(); q[mask] = c
        return pr.residuals(q)
    r1 = least_squares(cams_only, p0[mask], loss="soft_l1", f_scale=2.0, x_scale="jac")
    p1 = p0.copy(); p1[mask] = r1.x
    # etap 2: wszystko
    r2 = least_squares(pr.residuals, p1, loss="soft_l1", f_scale=2.0, x_scale="jac", max_nfev=400)
    return pr, r2.x


if __name__ == "__main__":
    data = json.load(open(sys.argv[1]))
    try:
        data["ellipses"] = json.load(open(str(sys.argv[1]).replace("landmarks.json", "wheel_ellipses.json")))
    except FileNotFoundError:
        pass
    pr, p = solve(data)
    rep = pr.report(p)
    json.dump(rep, open(sys.argv[2], "w"), indent=1)
    print(f"wysokość osi kół {rep['axle_height_m']*1000:.0f} mm, kołpak od osi auta {rep['cap_lateral_m']*1000:.0f} mm, "
          f"średnica kołpaka {2000*rep['cover_radius_m']:.0f} mm, cofnięcie obrysu {1000*rep['cover_edge_inset_m']:.0f} mm")
    for v, c in rep["views"].items():
        print(f"{v}: f={c['focal_px']:.0f}px pp=({c['principal'][0]:.0f},{c['principal'][1]:.0f}) "
              f"kamera={np.round(c['camera_position_m'],2).tolist()} rms={c['rms_px']:.1f}px max={c['max_px']:.1f}px n={c['n']}")
    worst = sorted(((max(q['err_px'].values()), n) for n, q in rep["points"].items() if q['err_px']), reverse=True)[:8]
    print("największe błędy:", [(n, round(e, 1)) for e, n in worst])
