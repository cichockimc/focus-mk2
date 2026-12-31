"""Kamery i punkty 3D z ręcznie zaznaczonych punktów na zdjęciach kilku egzemplarzy.

Skalę ustala rozstaw osi z dokumentacji. Oś symetrii wynika z par punktów lewy/prawy
i punktów w osi auta. Znana jest też szerokość tablicy (520 mm). Długość, wysokość
i zwisy NIE są narzucane: służą później do kontroli.
Każdy egzemplarz ma własną wysokość osi kół i własne położenie środka koła w poprzek.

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
        self.car = {v: data["views"][v]["car"] for v in self.views}
        self.cars = sorted(set(self.car.values()))
        self.names = [n for n in data["points"] if n not in skip]
        self.pts = data["points"]
        self.slices = {}
        n = 2 * len(self.cars)          # na egzemplarz: wysokość osi, odległość środka koła od osi auta
        for name in self.names:
            m = {"wheel": 0, "ground": 0, "center": 2, "free": 3, "sym": 3}[self.pts[name]["kind"]]
            self.slices[name] = slice(n, n + m)
            n += m
        self.cam0 = n
        self.n = n + 9 * len(self.views)

    def car_par(self, p, v):
        i = 2 * self.cars.index(self.car[v])
        return p[i], p[i + 1]

    def xyz(self, p, name, v, suf):
        q = self.pts[name]; k = q["kind"]; s = p[self.slices[name]]
        sign = {"_R": 1.0, "_L": -1.0, "": 1.0}[suf]
        if k == "wheel":
            h, zc = self.car_par(p, v)
            return np.array([q["x"], h, sign * zc])
        if k == "ground":
            return np.array([q["x"], 0.0, sign * (q["track_mm"] / 2000.0 + 0.0875)])
        if k == "center":
            return np.array([s[0], s[1], 0.0])
        if k == "free":
            return s.copy()
        return np.array([s[0], s[1], sign * abs(s[2])])

    def cam(self, p, v):
        i = self.cam0 + 9 * self.views.index(v)
        c = p[i:i + 9]
        return c[:3], c[3:6], c[6:9]

    def observations(self, name):
        q = self.pts[name]
        out = []
        if "obs" in q:
            out.append(("", q["obs"]))
        if "obs_R" in q:
            out.append(("_R", q["obs_R"]))
        if "obs_L" in q:
            out.append(("_L", q["obs_L"]))
        return out

    def pairs(self, p, v):
        X, uv, sig, lab = [], [], [], []
        for name in self.names:
            for suf, obs in self.observations(name):
                if v in obs:
                    X.append(self.xyz(p, name, v, suf)); uv.append(obs[v]); sig.append(self.pts[name].get("sigma", SIGMA_PX)); lab.append(name + suf)
        return np.array(X, float), np.array(uv, float), np.array(sig, float), lab

    def initial(self):
        p = np.zeros(self.n)
        for i in range(len(self.cars)):
            p[2 * i], p[2 * i + 1] = 0.30, 0.86
        for name in self.names:
            q = self.pts[name]; g = q.get("guess")
            if q["kind"] == "center":
                p[self.slices[name]] = [g[0], g[1]]
            elif q["kind"] in ("free", "sym"):
                p[self.slices[name]] = g
        for v in self.views:
            W, H = self.size[v]
            X, uv, _, _ = self.pairs(p, v)
            best = None
            for fr in (0.8, 1.0, 1.3, 1.7, 2.2, 3.0, 4.0):
                f = fr * W
                K = np.array([[f, 0, W / 2], [0, f, H / 2], [0, 0, 1.0]])
                try:
                    ok, rvec, t = cv2.solvePnP(X, uv, K, None, flags=cv2.SOLVEPNP_EPNP)
                    ok, rvec, t = cv2.solvePnP(X, uv, K, None, rvec, t, True, cv2.SOLVEPNP_ITERATIVE)
                except cv2.error:
                    continue
                if (X @ rodrigues(rvec.ravel()).T + t.ravel())[:, 2].min() < 0.5:
                    continue
                e = np.sqrt(((project((f, W / 2, H / 2), rvec.ravel(), t.ravel(), X) - uv) ** 2).sum(1).mean())
                if best is None or e < best[0]:
                    best = (e, f, rvec.ravel(), t.ravel())
            i = self.cam0 + 9 * self.views.index(v)
            p[i:i + 9] = [best[1], W / 2, H / 2, *best[2], *best[3]]
            print(f"  start {v}: f={best[1]:.0f} rms={best[0]:.1f}px n={len(X)}")
        return p

    def residuals(self, p, prior_pp=60.0):
        out = []
        for v in self.views:
            X, uv, sig, _ = self.pairs(p, v)
            K3, rvec, t = self.cam(p, v)
            out.append(((project(K3, rvec, t, X) - uv) / sig[:, None]).ravel())
            W, H = self.size[v]
            out.append(np.array([(K3[1] - W / 2) / prior_pp, (K3[2] - H / 2) / prior_pp]))
        for name in self.names:
            q = self.pts[name]
            if "half_width" in q:
                out.append(np.array([(abs(p[self.slices[name]][2]) - q["half_width"]) / 0.003]))
        # Wysokość osi: promień obciążonej opony. Oba seryjne rozmiary (195/65 R15 i 205/55 R16) mają średnicę 632-635 mm,
        # ugięcie statyczne ok. 15-20 mm, stąd 300 ± 6 mm. Linia styku opony z podłożem jest na zdjęciach nieostra.
        for i in range(len(self.cars)):
            out.append(np.array([(p[2 * i] - 0.300) / 0.006, (p[2 * i + 1] - 0.86) / 0.04]))
        return np.concatenate(out)

    def report(self, p):
        rep = {"cars": {c: {"axle_height_m": float(p[2 * i]), "wheel_centre_lateral_m": float(p[2 * i + 1])} for i, c in enumerate(self.cars)},
               "views": {}, "points": {}}
        for v in self.views:
            K3, rvec, t = self.cam(p, v)
            R = rodrigues(rvec); C = -R.T @ t
            X, uv, sig, lab = self.pairs(p, v)
            e = np.sqrt(((project(K3, rvec, t, X) - uv) ** 2).sum(1))
            rep["views"][v] = {"car": self.car[v], "focal_px": float(K3[0]), "principal": [float(K3[1]), float(K3[2])], "R": R.tolist(), "t": t.tolist(),
                               "camera_position_m": C.tolist(), "rms_px": float(np.sqrt((e ** 2).mean())), "max_px": float(e.max()),
                               "n": int(len(e)), "size": self.size[v], "err_px": {l: round(float(x), 1) for l, x in zip(lab, e)},
                               "xyz": {l: [round(float(c), 4) for c in x] for l, x in zip(lab, X)}, "uv": {l: [float(a), float(b)] for l, (a, b) in zip(lab, uv)}}
        for name in self.names:
            if self.pts[name]["kind"] in ("wheel", "ground"):
                continue
            for suf, obs in self.observations(name):
                xyz = self.xyz(p, name, None, suf)
                rep["points"][name + suf] = {"xyz": [float(c) for c in xyz], "views": sorted(obs)}
        return rep


def solve(data, skip=()):
    pr = Problem(data, skip)
    p0 = pr.initial()
    mask = np.zeros(pr.n, bool); mask[pr.cam0:] = True
    def cams_only(c):
        q = p0.copy(); q[mask] = c
        return pr.residuals(q)
    r1 = least_squares(cams_only, p0[mask], loss="soft_l1", f_scale=2.0, x_scale="jac")
    p1 = p0.copy(); p1[mask] = r1.x
    r2 = least_squares(pr.residuals, p1, loss="soft_l1", f_scale=2.0, x_scale="jac", max_nfev=600)
    r3 = least_squares(pr.residuals, r2.x, loss="soft_l1", f_scale=1.0, x_scale="jac", max_nfev=600)
    return pr, r3.x


if __name__ == "__main__":
    data = json.load(open(sys.argv[1]))
    pr, p = solve(data)
    rep = pr.report(p)
    json.dump(rep, open(sys.argv[2], "w"), indent=1)
    for c, q in rep["cars"].items():
        print(f"egzemplarz {c}: oś kół {q['axle_height_m']*1000:.0f} mm nad jezdnią, środek koła {q['wheel_centre_lateral_m']*1000:.0f} mm od osi auta")
    for v, c in rep["views"].items():
        worst = sorted(c["err_px"].items(), key=lambda kv: -kv[1])[:4]
        print(f"{v}: f={c['focal_px']:.0f}px pp=({c['principal'][0]:.0f},{c['principal'][1]:.0f}) kamera={np.round(c['camera_position_m'],2).tolist()} "
              f"rms={c['rms_px']:.1f}px max={c['max_px']:.1f}px n={c['n']}  najgorsze: {worst}")
    for n, q in rep["points"].items():
        if not n.endswith("_L"):
            print(f"  {n:22s} {np.round(q['xyz'],3).tolist()}  {q['views']}")
