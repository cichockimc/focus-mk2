"""Obrysy detali zmierzone na zdjęciach.

Dla każdego zdjęcia: mapa „który punkt poszycia widać w tym pikselu" (rzut siatki przez skalibrowaną
kamerę), potem segmentacja barwna detalu na zdjęciu i przeniesienie jego brzegu na poszycie.
Wynik: reference/photo_features.json z wielokątami w parametrach (x, v) prawej połowy auta
oraz promieniem nadkoli. Użycie: python tools/photo_features.py
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from shapely.geometry import Polygon

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "generator"))
from surface import Body, stations

import os
PHOTOS = Path(os.environ.get("FOCUS_PHOTOS", ROOT / "local" / "photos"))
FILES = {"A": "blau_front", "B": "blau_front1", "C": "blau_rear", "D": "blau_rear1"}


class Mapper:
    def __init__(self, body, view, nx=640, nv=26):
        cam = json.loads((ROOT / "out" / f"camera_{view}.json").read_text())
        self.K, self.R, self.t = np.array(cam["K"]), np.array(cam["R"]), np.array(cam["t"])
        self.W, self.H = cam["width"], cam["height"]
        self.C = -self.R.T @ self.t
        xs = stations(nx); vs = np.linspace(0, 5, 5 * nv + 1)
        X, V = np.meshgrid(xs, vs, indexing="ij")
        nvv = len(vs)
        i, j = np.meshgrid(np.arange(nx - 1), np.arange(nvv - 1), indexing="ij")
        a = (i * nvv + j).ravel(); b = a + 1; c = a + nvv; d = c + 1
        tri0 = np.concatenate([np.stack([a, b, c], 1), np.stack([b, d, c], 1)])
        Ps, Ts, par = [], [], []
        for side in (1.0, -1.0):
            P = body.point(X, V, side).reshape(-1, 3)
            T = tri0 if side > 0 else tri0[:, ::-1]
            xv = np.stack([X.ravel(), V.ravel()], 1)
            par.append(np.concatenate([xv[T].mean(1), np.full((len(T), 1), side)], 1))
            Ts.append(T + sum(len(p) for p in Ps)); Ps.append(P)
        P = np.vstack(Ps); T = np.vstack(Ts); par = np.vstack(par)
        cen = P[T].mean(1)
        n = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
        front = ((self.C - cen) * n).sum(1) > 0
        T, par, cen = T[front], par[front], cen[front]
        uv, depth = self.project(P)
        order = np.argsort(-depth[T].mean(1))
        img = np.zeros((self.H, self.W, 3), np.uint8)
        pts = np.round(uv[T[order]] * 16).astype(np.int32)
        for k, p in zip(order, pts):
            q = int(k) + 1
            cv2.fillConvexPoly(img, p, (q & 255, (q >> 8) & 255, (q >> 16) & 255), lineType=cv2.LINE_8, shift=4)
        self.index = img[..., 0].astype(np.int64) + (img[..., 1].astype(np.int64) << 8) + (img[..., 2].astype(np.int64) << 16)
        self.par = par
        self.body = body

    def project(self, P):
        Xc = np.atleast_2d(P) @ self.R.T + self.t
        return Xc[:, :2] / Xc[:, 2:3] * [self.K[0, 0], self.K[1, 1]] + [self.K[0, 2], self.K[1, 2]], Xc[:, 2]

    def lookup(self, px):
        px = np.round(np.asarray(px)).astype(int)
        ok = (px[:, 0] >= 0) & (px[:, 0] < self.W) & (px[:, 1] >= 0) & (px[:, 1] < self.H)
        idx = np.zeros(len(px), np.int64)
        idx[ok] = self.index[px[ok, 1], px[ok, 0]]
        out = np.full((len(px), 3), np.nan)
        out[idx > 0] = self.par[idx[idx > 0] - 1]
        return out


def component(mask, seed_px, radius=45):
    n, lab, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8))
    x, y = int(seed_px[0]), int(seed_px[1])
    win = lab[max(y - radius, 0):y + radius, max(x - radius, 0):x + radius]
    ids = np.unique(win); ids = ids[ids > 0]
    if len(ids) == 0:
        return None
    k = ids[np.argmax(stats[ids, cv2.CC_STAT_AREA])]
    comp = (lab == k).astype(np.uint8)
    ff = comp.copy(); h, w = comp.shape
    cv2.floodFill(ff, np.zeros((h + 2, w + 2), np.uint8), (0, 0), 2)
    return np.where(ff == 2, 0, 1).astype(np.uint8)


def to_polygon(mp, comp, side=1.0, smooth=0.008):
    cnt, _ = cv2.findContours(comp, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    c = max(cnt, key=len).reshape(-1, 2)[::3]
    par = mp.lookup(c)
    ok = np.isfinite(par[:, 0]) & (par[:, 2] == side)
    if ok.sum() < 8:
        return None
    p = Polygon(par[ok, :2])
    if not p.is_valid:
        p = p.buffer(0)
    if p.geom_type == "MultiPolygon":
        p = max(p.geoms, key=lambda g: g.area)
    return p.buffer(smooth).buffer(-2 * smooth).buffer(smooth).simplify(0.002)


def main():
    body = Body()
    lm = {n: np.array(q["xyz"]) for n, q in json.loads((ROOT / "reference" / "reconstruction.json").read_text())["points"].items()}
    out = {"note": "Wielokąty w parametrach poszycia (x, v), prawa połowa. Źródło: segmentacja barwna zdjęć + rzut wsteczny.", "polygons": {}, "arches": {}}
    dbg = []
    jobs = {
        "A": [("headlamp", "bright", (lm["headlamp_R_inner_low"] + lm["headlamp_R_rear_low"]) / 2 + [0, 0.05, 0]),
              ("fog_bezel", "dark", lm["fog_R"] + [0.0, 0.03, -0.08])],
        "D": [("taillamp", "lamp", lm["taillamp_low_inner_R"] + [0.10, 0.17, 0.05]),
              ("rear_strip", "grey", lm["bumperstrip_R_tip"] + [-0.10, 0.0, -0.25]),
              ("rear_fog", "red", (lm["rearfog_TL"] + lm["rearfog_TR"]) / 2 + [0, -0.01, 0])],
    }
    for view, items in jobs.items():
        mp = Mapper(body, view)
        img = cv2.imread(str(PHOTOS / f"{FILES[view]}.png"))
        car = cv2.imread(str(PHOTOS / f"{FILES[view]}_mask.png"), 0) > 127
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV); h, s, v = hsv[..., 0].astype(int), hsv[..., 1].astype(int), hsv[..., 2].astype(int)
        masks = {
            "bright": car & (s < 70) & (v > 125),
            "dark": car & (v < 62),
            "red": car & ((h < 9) | (h > 171)) & (s > 110) & (v > 70),
        }
        masks["grey"] = car & (s < 85) & (v < 125)
        masks["lamp"] = masks["red"]
        vis = (img * 0.5).astype(np.uint8)
        for name, kind, seed3 in items:
            m = cv2.morphologyEx(masks[kind].astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
            m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
            seed, _ = mp.project(seed3)
            if kind == "lamp":
                seed = np.array([[950.0, 310.0]])   # piksel wewnątrz czerwonej części lampy na zdjęciu D
                # lampa tylna: czerwone części łączy bezbarwna wstawka, stąd domknięcie w oknie wokół lampy
                sx, sy = int(seed[0][0]), int(seed[0][1])
                win = np.zeros_like(m); win[max(sy - 470, 0):sy + 170, max(sx - 250, 0):sx + 260] = 1
                m = cv2.morphologyEx(m & win, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (75, 75)))
            comp = component(m, seed[0])
            if comp is None:
                print(view, name, "brak obszaru przy punkcie startowym", seed[0].round()); continue
            poly = to_polygon(mp, comp)
            cv2.drawContours(vis, cv2.findContours(comp, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], -1, (0, 255, 255), 2)
            cv2.circle(vis, (int(seed[0][0]), int(seed[0][1])), 6, (0, 0, 255), -1)
            if poly is None or poly.is_empty:
                print(view, name, "nie udało się przenieść na poszycie"); continue
            out["polygons"][name] = {"view": view, "xv": np.round(np.asarray(poly.exterior.coords), 4).tolist()}
            b = poly.bounds
            print(f"{view} {name}: x {b[0]:.2f}..{b[2]:.2f}, v {b[1]:.2f}..{b[3]:.2f}, pole {poly.area:.4f}")
        # nadkole: od środka koła promieniście w górę do pierwszego piksela lakieru
        wheel = "wheel_FR_cap" if view == "A" else "wheel_RR_cap"
        xc = lm[wheel][0]
        c2, _ = mp.project(lm[wheel]); c2 = c2[0]
        paint = car & (h > 95) & (h < 125) & (s > 110)
        paint = cv2.morphologyEx(paint.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)) > 0
        pts = []
        for ang in np.radians(np.arange(200, 341, 4)):
            d = np.array([np.cos(ang), np.sin(ang)])
            for r in range(60, 520):
                q = (c2 + r * d).astype(int)
                if not (0 <= q[0] < mp.W and 0 <= q[1] < mp.H):
                    break
                if paint[q[1], q[0]]:
                    pts.append(q); break
        par = mp.lookup(np.array(pts))
        ok = np.isfinite(par[:, 0]) & (par[:, 2] == 1.0)
        S = body.point(par[ok, 0], par[ok, 1])
        sel = (np.abs(S[:, 0] - xc) < 0.45) & (S[:, 1] > 0.33)
        S = S[sel]
        for q in np.array(pts)[ok][sel]:
            cv2.circle(vis, (int(q[0]), int(q[1])), 4, (0, 255, 0), -1)
        if len(S) >= 6:
            # okrąg o środku nad osią koła: (x - xc)^2 + (y - yc)^2 = R^2, liniowo względem yc i R^2 - yc^2
            A_ = np.stack([2 * S[:, 1], np.ones(len(S))], 1); b_ = (S[:, 0] - xc) ** 2 + S[:, 1] ** 2
            yc, k = np.linalg.lstsq(A_, b_, rcond=None)[0]
            R = float(np.sqrt(k + yc ** 2))
            res = np.sqrt((S[:, 0] - xc) ** 2 + (S[:, 1] - yc) ** 2) - R
            out["arches"]["front" if view == "A" else "rear"] = {"view": view, "radius_m": round(R, 4), "center_y_m": round(float(yc), 4),
                                                                "points": int(len(S)), "rms_mm": round(float(np.sqrt((res ** 2).mean()) * 1000), 1)}
            print(view, "nadkole:", out["arches"]["front" if view == "A" else "rear"])
        dbg.append(cv2.resize(vis, (1100, int(1100 * mp.H / mp.W))))
    (ROOT / "reference" / "photo_features.json").write_text(json.dumps(out, indent=1))
    cv2.imwrite(str(ROOT / "out" / "photo_features.jpg"), np.vstack(dbg))


if __name__ == "__main__":
    main()
