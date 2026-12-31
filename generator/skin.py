"""Siatkowanie poszycia: wycinanie obszarów (szyby, lampy, wnęki) w przestrzeni parametrów (x, v)."""
import cv2
import mapbox_earcut as earcut
import numpy as np
import shapely
from shapely.geometry import Polygon


EMPTY = (np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 3), int))


class Skin:
    def __init__(self, body, nx=300, nv=12):
        self.body = body
        self.xs = body.stations(nx)
        # v gęściej między linią barku a największą szerokością: w czole tylnym ten odcinek obejmuje całą wysokość klapy
        # i zderzaka, a rzadkie linie siatki dawały pofalowane odblaski na półce zderzaka
        self.vs = np.unique(np.round(np.concatenate([np.linspace(0, 5, 5 * nv + 1), np.linspace(2, 3, 3 * nv + 1)]), 9))
        self._X = np.linspace(body.u_min + 0.002, body.u_max - 0.002, 1100 + 150 * len(body.caps))
        self._V = np.linspace(0, 5, 301)
        self._XG, self._VG = np.meshgrid(self._X, self._V, indexing="ij")
        self._S = body.point(self._XG, self._VG, 1.0)

    # ---- odwzorowania 3D -> (x, v) dla prawej połowy
    def locate(self, p):
        p = np.array(p, float); p[2] = abs(p[2])
        d = ((self._S - p) ** 2).sum(-1)
        i = np.unravel_index(d.argmin(), d.shape)
        return float(self._XG[i]), float(self._VG[i])

    def locate_yz(self, y, z, front=True):
        """Punkt czoła (przód lub tył auta) widziany wzdłuż osi x w miejscu (y, z)."""
        m = (self._XG > 1.55) if front else (self._XG < -1.55)
        d = (self._S[..., 1] - y) ** 2 + (self._S[..., 2] - abs(z)) ** 2
        d = np.where(m, d, 1e9)
        # przy równych odległościach wybierz punkt bliżej końca auta
        best = d.min()
        cand = np.argwhere(d < best + 1e-5)
        xs = self._XG[cand[:, 0], cand[:, 1]]
        i = cand[xs.argmax() if front else xs.argmin()]
        return float(self._XG[i[0], i[1]]), float(self._VG[i[0], i[1]])

    def poly_yz(self, pts, front=True, round_r=0.0):
        """Wielokąt w (x, v) z obrysu podanego w widoku z przodu/tyłu jako (z, y)."""
        pts = np.array(pts, float)
        dense = []
        for a, b in zip(pts, np.roll(pts, -1, 0)):
            n = max(int(np.linalg.norm(b - a) / 0.012), 1)
            dense += [a + (b - a) * t for t in np.linspace(0, 1, n, endpoint=False)]
        xv = [self.locate_yz(y, z, front) for z, y in dense]
        poly = Polygon(xv)
        if not poly.is_valid:
            poly = poly.buffer(0)
        if round_r:
            poly = poly.buffer(-round_r).buffer(round_r)
        return poly

    def region_where(self, cond, simplify=0.004):
        """Wielokąt(y) w (x, v), gdzie cond(S) jest prawdą. cond dostaje tablicę punktów (..., 3)."""
        m = cond(self._S, self._XG, self._VG).astype(np.uint8)
        cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        polys = []
        for c in cnts:
            c = c.reshape(-1, 2)
            if len(c) < 8:
                continue
            xv = np.stack([self._X[c[:, 1]], self._V[c[:, 0]]], 1)
            p = Polygon(xv).buffer(0)
            if not p.is_empty:
                polys.append(p.simplify(simplify))
        if not polys:
            return Polygon()
        u = shapely.unary_union(polys)
        return u.buffer(0.003).buffer(-0.006).buffer(0.003)   # wygładzenie schodków siatki próbkowania

    def metric(self, x, v):
        """Długości (m) odpowiadające jednostce x i jednostce v w danym miejscu."""
        e = 1e-3
        v = float(np.clip(v, 0.003, 4.997)); x = float(np.clip(x, self.body.u_min + 0.003, self.body.u_max - 0.003))
        a = self.body.point(np.array(x + e), np.array(v)) - self.body.point(np.array(x - e), np.array(v))
        b = self.body.point(np.array(x), np.array(min(v + e, 5))) - self.body.point(np.array(x), np.array(max(v - e, 0)))
        return max(float(np.linalg.norm(a) / (2 * e)), 0.05), max(float(np.linalg.norm(b) / (2 * e)), 0.02)   # przy biegunie czoła metryka v dąży do zera

    def disc(self, x, v, radius, n=40):
        mx, mv = self.metric(x, v)
        a = np.linspace(0, 2 * np.pi, n, endpoint=False)
        return Polygon(np.stack([x + radius / mx * np.cos(a), v + radius / mv * np.sin(a)], 1))

    def strip(self, pts, width):
        """Wąski pas (np. szczelina drzwi) wzdłuż łamanej w (x, v); width w metrach."""
        pts = np.array(pts, float)
        left, right = [], []
        for k in range(len(pts)):
            a = pts[max(k - 1, 0)]; b = pts[min(k + 1, len(pts) - 1)]
            mx, mv = self.metric(*pts[k])
            t = np.array([(b[0] - a[0]) * mx, (b[1] - a[1]) * mv]); t /= max(np.linalg.norm(t), 1e-9)
            n = np.array([-t[1], t[0]]) * width / 2
            off = np.array([n[0] / mx, n[1] / mv])
            left.append(pts[k] + off); right.append(pts[k] - off)
        p = Polygon(left + right[::-1])
        return p if p.is_valid else p.buffer(0)

    # ---- siatki
    def _emit(self, x, v, tri, side, offset):
        x = np.asarray(x, float); v = np.asarray(v, float); tri = np.asarray(tri, int).reshape(-1, 3)
        if len(tri) == 0:
            return EMPTY
        P = self.body.point(x, v, side)
        N = self.body.normal(x, v, side)
        if np.isscalar(offset):
            P = P + offset * N
        else:
            P = P + offset(x, v)[:, None] * N
        a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
        area = (x[b] - x[a]) * (v[c] - v[a]) - (x[c] - x[a]) * (v[b] - v[a])
        flip = (area > 0) if side > 0 else (area < 0)
        tri = np.where(flip[:, None], tri[:, ::-1], tri)
        return P, N, tri[np.abs(area) > 1e-12]

    def mesh(self, poly, side=1.0, offset=0.0):
        if poly is None or poly.is_empty:
            return EMPTY
        xs, vs = self.xs, self.vs
        minx, minv, maxx, maxv = poly.bounds
        i0 = max(np.searchsorted(xs, minx) - 1, 0); i1 = min(np.searchsorted(xs, maxx) + 1, len(xs) - 1)
        j0 = max(np.searchsorted(vs, minv) - 1, 0); j1 = min(np.searchsorted(vs, maxv) + 1, len(vs) - 1)
        I, J = np.meshgrid(np.arange(i0, i1), np.arange(j0, j1), indexing="ij")
        I = I.ravel(); J = J.ravel()
        boxes = shapely.box(xs[I], vs[J], xs[I + 1], vs[J + 1])
        shapely.prepare(poly)
        inside = shapely.contains_properly(poly, boxes)
        touch = shapely.intersects(poly, boxes) & ~inside
        X, V, T = [], [], []
        n = 0
        k = np.where(inside)[0]
        if len(k):
            X += [xs[I[k]], xs[I[k] + 1], xs[I[k] + 1], xs[I[k]]]
            V += [vs[J[k]], vs[J[k]], vs[J[k] + 1], vs[J[k] + 1]]
            m = len(k); base = np.arange(m)
            T.append(np.stack([base, base + m, base + 2 * m], 1)); T.append(np.stack([base, base + 2 * m, base + 3 * m], 1))
            n = 4 * m
        parts = shapely.intersection(poly, boxes[touch])
        for g in parts:
            for pg in (g.geoms if hasattr(g, "geoms") else [g]):
                if pg.geom_type != "Polygon" or pg.area < 1e-10:
                    continue
                rings = [np.asarray(pg.exterior.coords)[:-1]] + [np.asarray(r.coords)[:-1] for r in pg.interiors]
                pts = np.vstack(rings)
                ends = np.cumsum([len(r) for r in rings]).astype(np.uint32)
                idx = earcut.triangulate_float64(pts, ends).reshape(-1, 3)
                X.append(pts[:, 0]); V.append(pts[:, 1]); T.append(idx + n); n += len(pts)
        if not T:
            return EMPTY
        return self._emit(np.concatenate(X), np.concatenate(V), np.vstack(T), side, offset)

    def wall(self, poly, side=1.0, d0=0.0, d1=-0.01, step=0.015):
        """Ścianka wzdłuż brzegu obszaru między odsunięciami d0 i d1 (po normalnej)."""
        if poly is None or poly.is_empty:
            return EMPTY
        Ps, Ts = [], []
        n = 0
        for pg in (poly.geoms if hasattr(poly, "geoms") else [poly]):
            if pg.geom_type != "Polygon" or pg.area < 1e-6:
                continue            # resztki po różnicy obszarów (odcinki, punkty)
            for ring in [pg.exterior] + list(pg.interiors):
                c = np.asarray(shapely.segmentize(ring, step).coords)[:-1]
                # brzeg leżący w osi auta (v = 0 lub 5) nie dostaje ścianki
                x, v = c[:, 0], c[:, 1]
                S = self.body.point(x, v, side); N = self.body.normal(x, v, side)
                f = lambda d: d(x, v)[:, None] if callable(d) else d
                A, B = S + f(d0) * N, S + f(d1) * N
                m = len(c)
                for k in range(m):
                    l = (k + 1) % m
                    if (v[k] < 1e-6 and v[l] < 1e-6) or (v[k] > 5 - 1e-6 and v[l] > 5 - 1e-6):
                        continue
                    Ts += [(n + k, n + l, n + m + k), (n + l, n + m + l, n + m + k)]
                Ps += [A, B]; n += 2 * m
        if not Ts:
            return EMPTY
        P = np.vstack(Ps); T = np.array(Ts)
        Nn = np.zeros_like(P)
        fn = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
        for k in range(3):
            np.add.at(Nn, T[:, k], fn)
        return P, Nn, T
