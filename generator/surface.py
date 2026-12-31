"""Powierzchnia nadwozia jako funkcja S(x, v).

Każdy przekrój poprzeczny (x = const) to pół obrysu od osi dachu do osi podłogi,
złożony z pięciu odcinków Hermite'a między sześcioma punktami:
K0 oś góry, K1 krawędź dachu / maski, K2 linia barku (dół szyb), K3 największa
szerokość, K4 próg, K5 oś podłogi. Parametr v w [0, 5], całkowite v to punkty K.
Współrzędne: x do przodu, y w górę, z w prawo, metry, x = 0 w połowie rozstawu osi.
"""
import json
from pathlib import Path

import numpy as np
from scipy.interpolate import PchipInterpolator

X_FRONT, X_REAR = 2.190, -2.152   # zwisy 870 / 832 mm, razem z rozstawem osi 2640 daje 4342 mm
FEATURES = ("ytop", "ybot", "w", "yw", "yb", "zb", "yr", "zr", "ys", "zsr")


class Body:
    def __init__(self, shape=None):
        if shape is None:
            shape = json.loads((Path(__file__).parent / "shape.json").read_text())
        self.shape = shape
        self.f = {}
        for k in FEATURES:
            a = np.array(sorted(shape[k]), float)
            self.f[k] = PchipInterpolator(a[:, 0], a[:, 1])
        self.tension = shape["tension"]

    def keys(self, x):
        x = np.clip(np.asarray(x, float), X_REAR, X_FRONT)
        g = {k: self.f[k](x) for k in FEATURES}
        z0 = np.zeros_like(x)
        w = np.maximum(g["w"], 0)
        zb = np.minimum(g["zb"], w * 0.995)
        zr = np.minimum(g["zr"], zb * 0.985)
        ytop, ybot = g["ytop"], g["ybot"]
        yr = np.minimum(g["yr"], ytop)
        yb = np.minimum(g["yb"], yr)
        yw = np.clip(g["yw"], ybot, yb)
        ys = np.clip(g["ys"], ybot, yw)
        K = np.stack([np.stack([z0, ytop], -1), np.stack([zr, yr], -1), np.stack([zb, yb], -1),
                      np.stack([w, yw], -1), np.stack([w * np.clip(g["zsr"], 0.3, 0.99), ys], -1), np.stack([z0, ybot], -1)], -2)
        return K  # (..., 6, 2) jako (z, y)

    def section(self, x, v):
        """Punkt (z, y) przekroju dla x i v (tablice tego samego kształtu)."""
        x = np.asarray(x, float); v = np.clip(np.asarray(v, float), 0, 5)
        K = self.keys(x)
        t = self.tension
        unit = lambda a: a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-9)
        ez = np.zeros(K.shape[:-2] + (2,)); ez[..., 0] = 1
        ey = np.zeros_like(ez); ey[..., 1] = 1
        D = [ez * t["top"], unit(K[..., 2, :] - K[..., 0, :]) * t["rail"], unit(unit(K[..., 3, :] - K[..., 1, :]) + t.get("shoulder", 0.0) * ez) * t["belt"],
             -ey * t["wmax"], unit(K[..., 5, :] - K[..., 3, :]) * t["sill"], -ez * t["top"]]
        i = np.minimum(v.astype(int), 4)
        s = (v - i)[..., None]
        out = np.zeros(K.shape[:-2] + (2,))
        for k in range(5):
            m = (i == k)
            if not np.any(m):
                continue
            P0, P1 = K[..., k, :][m], K[..., k + 1, :][m]
            L = np.linalg.norm(P1 - P0, axis=-1, keepdims=True)
            T0, T1 = D[k][m] * L, D[k + 1][m] * L
            # styczne przycięte tak, by odcinek był monotoniczny w z i w y (bez wybrzuszeń poza punkty K)
            lim = 3 * (P1 - P0)
            T0 = np.where(lim >= 0, np.clip(T0, 0, lim), np.clip(T0, lim, 0))
            T1 = np.where(lim >= 0, np.clip(T1, 0, lim), np.clip(T1, lim, 0))
            ss = s[m]
            h00 = 2 * ss**3 - 3 * ss**2 + 1; h10 = ss**3 - 2 * ss**2 + ss
            h01 = -2 * ss**3 + 3 * ss**2; h11 = ss**3 - ss**2
            out[m] = h00 * P0 + h10 * T0 + h01 * P1 + h11 * T1
        return out

    def point(self, x, v, side=1.0):
        zy = self.section(x, v)
        x = np.clip(np.asarray(x, float), X_REAR, X_FRONT)
        return np.stack([x + 0 * zy[..., 0], zy[..., 1], side * zy[..., 0]], -1)

    def normal(self, x, v, side=1.0, eps=1e-3):
        x = np.asarray(x, float); v = np.asarray(v, float)
        xa, xb = np.clip(x - eps, X_REAR, X_FRONT), np.clip(x + eps, X_REAR, X_FRONT)
        va, vb = np.clip(v - eps * 5, 0, 5), np.clip(v + eps * 5, 0, 5)
        du = self.point(xb, v, side) - self.point(xa, v, side)
        dv = self.point(x, vb, side) - self.point(x, va, side)
        n = np.cross(dv, du) * side
        ln = np.linalg.norm(n, axis=-1, keepdims=True)
        n = n / np.maximum(ln, 1e-12)
        return n


def stations(n):
    """Stacje x zagęszczone przy obu końcach auta."""
    u = np.linspace(0, 1, n)
    return X_REAR + (X_FRONT - X_REAR) * (1 - np.cos(np.pi * u)) / 2
