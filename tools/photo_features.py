"""Obrysy detali ze zdjęć przeniesione na poszycie.

Wejście: reference/outlines.json (wielokąty obrysowane ręcznie na zdjęciach, piksele oryginału),
reference/cameras.json (kamery), generator/shape.json (poszycie).
Dla każdego zdjęcia powstaje mapa „który punkt poszycia widać w tym pikselu"; brzeg wielokąta jest
przenoszony piksel po pikselu na parametry (x, v) poszycia. Obrysy przecinające oś auta są dzielone
na połowy; używana jest połowa lepiej widoczna na zdjęciu.
Wynik: reference/photo_features.json. Użycie: python tools/photo_features.py
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from shapely.geometry import Polygon, LineString

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "generator")); sys.path.insert(0, str(ROOT / "tools"))
from surface import Body, stations
from silhouette import load_cameras
from views import PHOTOS, FILES

NEAR_SIDE = {"BF": -1.0, "AF": 1.0, "AR": 1.0, "FR": -1.0, "ER": 1.0, "BR": -1.0, "GS": -1.0, "GF": -1.0, "GR": -1.0}   # strona auta bliższa aparatu


class Mapper:
    def __init__(self, body, cam, nx=520, nv=22):
        self.cam = cam; self.W, self.H = cam.W, cam.H
        C = -cam.R.T @ cam.t
        xs = body.stations(nx); nx = len(xs); vs = np.linspace(0, 5, 5 * nv + 1)
        X, V = np.meshgrid(xs, vs, indexing="ij")
        nvv = len(vs)
        i, j = np.meshgrid(np.arange(nx - 1), np.arange(nvv - 1), indexing="ij")
        a = (i * nvv + j).ravel(); b = a + 1; c = a + nvv; d = c + 1
        tri0 = np.concatenate([np.stack([a, b, c], 1), np.stack([b, d, c], 1)])
        xv = np.stack([X.ravel(), V.ravel()], 1)
        Ps, Ts, par, side = [], [], [], []
        for s in (1.0, -1.0):
            P = body.point(X, V, s).reshape(-1, 3)
            T = tri0 if s > 0 else tri0[:, ::-1]
            par.append(xv[T]); side.append(np.full(len(T), s))
            Ts.append(T + sum(len(p) for p in Ps)); Ps.append(P)
        P = np.vstack(Ps); T = np.vstack(Ts); par = np.vstack(par); side = np.concatenate(side)
        cen = P[T].mean(1)
        n = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
        front = ((C - cen) * n).sum(1) > 0
        T, par, side = T[front], par[front], side[front]
        uv, depth = cam.project(P)
        order = np.argsort(-depth[T].mean(1))
        img = np.zeros((self.H, self.W, 3), np.uint8)
        pts = np.round(uv[T[order]] * 16).astype(np.int32)
        for k, p in zip(order, pts):
            q = int(k) + 1
            cv2.fillConvexPoly(img, p, (q & 255, (q >> 8) & 255, (q >> 16) & 255), lineType=cv2.LINE_8, shift=4)
        self.index = img[..., 0].astype(np.int64) + (img[..., 1].astype(np.int64) << 8) + (img[..., 2].astype(np.int64) << 16)
        self.par, self.side, self.tuv = par, side, uv[T]
        self.body = body
        # najbliższy piksel poszycia dla pikseli obok obrysu modelu (obrys na zdjęciu bywa o kilka pikseli szerszy)
        from scipy.ndimage import distance_transform_edt
        self.miss, near = distance_transform_edt(self.index == 0, return_indices=True)
        self.near_y, self.near_x = near

    def snap(self, px, radius=14.0):
        """Piksele, które nie trafiają w poszycie, przesunięte do najbliższego piksela poszycia (jeśli bliżej niż radius)."""
        px = np.asarray(px, float).copy()
        q = np.round(px).astype(int)
        ok = (q[:, 0] >= 0) & (q[:, 0] < self.W) & (q[:, 1] >= 0) & (q[:, 1] < self.H)
        for i in np.where(ok)[0]:
            x, y = q[i]
            if self.index[y, x] == 0 and self.miss[y, x] <= radius:
                px[i] = (self.near_x[y, x], self.near_y[y, x])
        return px

    def lookup(self, px):
        """Piksele -> (x, v, strona). NaN, gdy w pikselu nie ma poszycia."""
        px = np.asarray(px, float)
        q = np.round(px).astype(int)
        ok = (q[:, 0] >= 0) & (q[:, 0] < self.W) & (q[:, 1] >= 0) & (q[:, 1] < self.H)
        idx = np.zeros(len(px), np.int64); idx[ok] = self.index[q[ok, 1], q[ok, 0]]
        out = np.full((len(px), 3), np.nan)
        hit = idx > 0; k = idx[hit] - 1
        A, B, C = self.tuv[k, 0], self.tuv[k, 1], self.tuv[k, 2]
        v0, v1, v2 = B - A, C - A, px[hit] - A
        den = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]
        den = np.where(np.abs(den) < 1e-9, 1e-9, den)
        w1 = (v2[:, 0] * v1[:, 1] - v1[:, 0] * v2[:, 1]) / den; w2 = (v0[:, 0] * v2[:, 1] - v2[:, 0] * v0[:, 1]) / den
        w1 = np.clip(w1, -0.2, 1.2); w2 = np.clip(w2, -0.2, 1.2)
        par = self.par[k]
        out[hit, :2] = par[:, 0] + w1[:, None] * (par[:, 1] - par[:, 0]) + w2[:, None] * (par[:, 2] - par[:, 0])
        out[hit, 2] = self.side[k]
        return out


def densify(px, step=2.0):
    px = np.asarray(px, float); out = []
    for a, b in zip(px, np.roll(px, -1, 0)):
        n = max(int(np.linalg.norm(b - a) / step), 1)
        out.append(a + (b - a) * np.linspace(0, 1, n, endpoint=False)[:, None])
    return np.vstack(out)


def clean(poly, smooth=0.004):
    if not poly.is_valid:
        poly = poly.buffer(0)
    if poly.geom_type == "MultiPolygon":
        poly = max(poly.geoms, key=lambda g: g.area)
    b = poly.bounds
    smooth = min(smooth, 0.06 * (b[2] - b[0]), 0.06 * (b[3] - b[1]))     # na czołach auta obrysy są w x bardzo wąskie
    out = poly.buffer(smooth).buffer(-2 * smooth).buffer(smooth).simplify(smooth * 0.4)
    return out if (not out.is_empty and out.geom_type == "Polygon") else poly


def half_polygon(par, side):
    """Połowa obrysu po jednej stronie auta, domknięta wzdłuż osi (v = 0 albo v = 5)."""
    m = np.isfinite(par[:, 0]) & (par[:, 2] == side)
    if m.sum() < 8:
        return None
    # najdłuższy spójny (cyklicznie) ciąg punktów po tej stronie
    n = len(m); best = (0, 0); i = 0
    mm = np.concatenate([m, m])
    while i < 2 * n:
        if mm[i]:
            j = i
            while j < 2 * n and mm[j] and j - i < n:
                j += 1
            if j - i > best[1] - best[0]:
                best = (i, j)
            i = j
        else:
            i += 1
    run = np.arange(best[0], best[1]) % n
    pts = par[run, :2]
    if len(pts) < 8:
        return None
    if m.all():
        return clean(Polygon(pts))
    a, b = pts[0], pts[-1]
    edge = 0.0 if (a[1] + b[1]) / 2 < 2.5 else 5.0
    out = -0.25 if edge == 0.0 else 5.25
    ring = np.vstack([pts, [[b[0], out], [a[0], out]]])
    return clean(Polygon(ring))


def main():
    body = Body()
    cams = load_cameras()
    outlines = json.loads((ROOT / "reference" / "outlines.json").read_text())
    res = {"note": "Wielokąty w parametrach poszycia (x, v), prawa połowa auta (obrysy z lewej strony odbite). Źródło: reference/outlines.json + rzut wsteczny przez kamery z reference/cameras.json.",
           "polygons": {}}
    for view, items in outlines.items():
        if view == "arches":
            res["arches"] = items
        if view in ("note", "arches") or view not in cams:
            continue
        mp = Mapper(body, cams[view])
        img = cv2.imread(str(PHOTOS / f"{FILES[view]}.png"))
        vis = (img * 0.6).astype(np.uint8)
        for name, q in items.items():
            if q.get("line"):
                pts = densify(q["px"] + q["px"][-1:])[:-1]
                par = mp.lookup(mp.snap(pts))
                ok = np.isfinite(par[:, 0]) & (par[:, 2] == (-1.0 if q["side"] == "L" else 1.0))
                line = LineString(par[ok, :2]).simplify(0.004)
                res.setdefault("lines", {})[name] = {"view": view, "xv": np.round(np.asarray(line.coords), 4).tolist()}
                S = body.point(np.asarray(line.coords)[:, 0], np.asarray(line.coords)[:, 1])
                print(f"{view} {name}: linia, x {S[:, 0].min():.2f}..{S[:, 0].max():.2f}  y {S[:, 1].min():.2f}..{S[:, 1].max():.2f}")
                cv2.polylines(vis, [np.round(pts).astype(np.int32)], False, (0, 255, 0), 2)
                continue
            ring = densify(q["px"])
            par = mp.lookup(mp.snap(ring))
            sides = {"L": [-1.0], "R": [1.0], "C": [NEAR_SIDE[view], -NEAR_SIDE[view]]}[q["side"]]
            poly = None
            for s in sides:
                poly = half_polygon(par, s)
                if poly is not None and not poly.is_empty and poly.area > 1e-7:
                    used = s; break
            cv2.polylines(vis, [np.round(ring).astype(np.int32)], True, (0, 255, 255), 2)
            if poly is None or poly.is_empty:
                print(f"{view} {name}: nie udało się przenieść na poszycie ({int(np.isfinite(par[:, 0]).sum())} z {len(par)} punktów trafia w poszycie)")
                continue
            key = name if name not in res["polygons"] else f"{name}@{view}"
            res["polygons"][key] = {"view": view, "side": "R" if used > 0 else "L", "xv": np.round(np.asarray(poly.exterior.coords), 4).tolist()}
            b = poly.bounds
            S = body.point(np.asarray(poly.exterior.coords)[:, 0], np.clip(np.asarray(poly.exterior.coords)[:, 1], 0, 5))
            print(f"{view} {name}: x {b[0]:.2f}..{b[2]:.2f}  v {b[1]:.2f}..{b[3]:.2f}  y {S[:, 1].min():.2f}..{S[:, 1].max():.2f}  z {S[:, 2].min():.2f}..{S[:, 2].max():.2f}")
        cv2.imwrite(str(ROOT / "out" / f"outlines_{view}.jpg"), cv2.resize(vis, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA))
    (ROOT / "reference" / "photo_features.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
