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
from scipy.interpolate import PchipInterpolator, RectBivariateSpline

AXLE = 1.320                       # połowa rozstawu osi 2640 mm
T_FRONT, T_REAR = 2.190, -2.152   # zakres tabel w shape.json (współrzędna tabelaryczna t)
_s0 = json.loads((Path(__file__).parent / "shape.json").read_text())
# Końce auta w metrach od połowy rozstawu osi. Suma zwisów wynika z długości i rozstawu osi z dokumentów,
# podział na przód i tył pochodzi z pomiaru na zdjęciach (reference/README.md).
X_FRONT, X_REAR = _s0.get("x_front", T_FRONT), _s0.get("x_rear", T_REAR)
FEATURES = ("ytop", "ybot", "w", "yw", "yb", "zb", "yr", "zr", "ys", "zsr")
CAPS = Path(__file__).parent / "caps.json"


class Cap:
    """Czoło auta (tył albo przód) jako pole głębokości x = H(z, y).

    Przekroje x = const źle opisują prawie pionowe czoło: cała klapa mieści się w kilku centymetrach x.
    Dlatego za szwem (krzywa u_s(v) na poszyciu) parametry (u, v) są siatką biegunową wokół bieguna
    w osi auta, a kształt daje pole głębokości policzone w tools/end_caps.py z punktów zmierzonych na
    zdjęciach. Parametr u wychodzi w czole poza zakres x auta (o `extent`), żeby siatka była równomierna.
    """
    def __init__(self, body, spec, sign):
        self.sign = sign
        self.x_end = body.x_rear if sign < 0 else body.x_front
        self.u_end = self.x_end + sign * spec["extent"]
        self.plane = spec.get("seam_plane", self.x_end)          # x przekroju, w którym szew leży poza ograniczeniami wysokości
        self._us = PchipInterpolator(spec["seam_v"], spec["seam_u"])
        self.vv = np.linspace(0, 5, 1001)
        zy = body.section(self._us(self.vv), self.vv)
        self.cz, self.cy = zy[:, 0], zy[:, 1]
        self.y0 = spec["pole_y"]
        g = spec["grid"]
        H = np.array(g["x"], float)
        z = g["z0"] + g["step"] * np.arange(H.shape[0]); y = g["y0"] + g["step"] * np.arange(H.shape[1])
        self.H = RectBivariateSpline(z, y, H, kx=3, ky=3)
        self.e = self._us(self.vv) - self.H.ev(self.cz, self.cy)      # niedomknięcie na szwie, wygaszane do środka

    def seam(self, v):
        return self._us(v)

    def inside(self, u, v):
        return (u < self._us(v)) if self.sign < 0 else (u > self._us(v))

    def zys(self, u, v):
        s = np.clip((u - self.u_end) / (self._us(v) - self.u_end), 0.0, 1.0)
        z = s * np.interp(v, self.vv, self.cz)
        y = self.y0 + s * (np.interp(v, self.vv, self.cy) - self.y0)
        return z, y, s

    def xyz(self, u, v):
        z, y, s = self.zys(u, v)
        x = self.H.ev(z, y) + np.interp(v, self.vv, self.e) * s ** 4
        return x, y, z

    def normal(self, u, v):
        z, y, s = self.zys(u, v)
        hz, hy = self.H.ev(z, y, dx=1), self.H.ev(z, y, dy=1)
        n = np.stack([self.sign * np.ones_like(z), -self.sign * hy, -self.sign * hz], -1)
        return n / np.linalg.norm(n, axis=-1, keepdims=True)


class Body:
    def __init__(self, shape=None, caps="auto"):
        """caps: "auto" wczytuje generator/caps.json dla domyślnego kształtu; None wyłącza czoła; słownik podaje je wprost."""
        default = shape is None
        if shape is None:
            shape = json.loads((Path(__file__).parent / "shape.json").read_text())
        self.shape = shape
        self.x_front, self.x_rear = shape.get("x_front", T_FRONT), shape.get("x_rear", T_REAR)
        self.f = {}
        for k in FEATURES:
            a = np.array(sorted(shape[k]), float)
            self.f[k] = PchipInterpolator(a[:, 0], a[:, 1])
        self.tension = shape["tension"]
        self.caps = []
        if caps == "auto":
            caps = json.loads(CAPS.read_text()) if (default and CAPS.exists()) else None
        for name, sign in (("rear", -1), ("front", 1)):
            if caps and name in caps:
                self.caps.append(Cap(self, caps[name], sign))
        self.u_min = min([self.x_rear] + [c.u_end for c in self.caps])
        self.u_max = max([self.x_front] + [c.u_end for c in self.caps])

    def stations(self, n):
        """Stacje parametru u: zagęszczone przy końcach tabel, równomierne w czołach."""
        u = [self.x_rear + (self.x_front - self.x_rear) * (1 - np.cos(np.pi * np.linspace(0, 1, n))) / 2]
        for c in self.caps:
            u.append(np.linspace(c.u_end, c.x_end, int(abs(c.u_end - c.x_end) / 0.010) + 1))
        return np.unique(np.round(np.concatenate(u), 9))

    def table_x(self, x):
        """Współrzędna tabelaryczna: między osiami bez zmian, zwisy przeskalowane liniowo do x_front / x_rear."""
        x = np.asarray(x, float)
        tf = AXLE + (x - AXLE) * (T_FRONT - AXLE) / (self.x_front - AXLE)
        tr = -AXLE + (x + AXLE) * (T_REAR + AXLE) / (self.x_rear + AXLE)
        return np.where(x > AXLE, tf, np.where(x < -AXLE, tr, x))

    def keys(self, x):
        x = np.clip(np.asarray(x, float), self.x_rear, self.x_front)
        t = self.table_x(x)
        g = {k: self.f[k](t) for k in FEATURES}
        z0 = np.zeros_like(x)
        w = np.maximum(g["w"], 0)
        zb = np.minimum(g["zb"], w * 0.995)
        zr = np.minimum(g["zr"], zb * 0.985)
        ytop, ybot = g["ytop"], g["ybot"]
        yr = np.minimum(g["yr"], ytop)
        yb = np.minimum(g["yb"], yr)
        yw = np.clip(g["yw"], ybot, yb)
        ys = np.clip(g["ys"], ybot, yw)
        # Poza kabiną (maska, klapa poniżej szyby) krawędź dachu i linia barku schodzą się w jeden punkt
        # i tworzyłyby załamanie na płaskim panelu. Tam punkt K1 przechodzi na środek odcinka oś-bark.
        c = np.clip((ytop - yb) / 0.10, 0.0, 1.0)
        zr = c * zr + (1 - c) * 0.5 * zb
        yr = c * yr + (1 - c) * (ytop - 0.35 * (ytop - yb))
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
        u, v = np.broadcast_arrays(np.asarray(x, float), np.asarray(v, float))
        v = np.clip(v, 0, 5)
        x = np.clip(u, self.x_rear, self.x_front)
        zy = self.section(x, v)
        P = np.stack([x + 0 * zy[..., 0], zy[..., 1], side * zy[..., 0]], -1)
        for c in self.caps:
            m = c.inside(u, v)
            if np.any(m):
                cx, cy, cz = c.xyz(u[m], v[m])
                P[m] = np.stack([cx, cy, side * cz], -1)
        return P

    def normal(self, x, v, side=1.0, eps=1e-3):
        x, v = np.broadcast_arrays(np.asarray(x, float), np.asarray(v, float))
        xa, xb = np.clip(x - eps, self.u_min, self.u_max), np.clip(x + eps, self.u_min, self.u_max)
        va, vb = np.clip(v - eps * 5, 0, 5), np.clip(v + eps * 5, 0, 5)
        du = self.point(xb, v, side) - self.point(xa, v, side)
        dv = self.point(x, vb, side) - self.point(x, va, side)
        n = np.cross(dv, du) * side
        ln = np.linalg.norm(n, axis=-1, keepdims=True)
        n = n / np.maximum(ln, 1e-12)
        for c in self.caps:
            m = c.inside(x, np.clip(v, 0, 5))
            if np.any(m):
                cn = c.normal(x[m], np.clip(v[m], 0, 5))
                cn[..., 2] *= side
                n[m] = cn
        return n


def stations(n, x_front=None, x_rear=None):
    """Stacje x zagęszczone przy obu końcach auta."""
    x_front = X_FRONT if x_front is None else x_front; x_rear = X_REAR if x_rear is None else x_rear
    u = np.linspace(0, 1, n)
    return x_rear + (x_front - x_rear) * (1 - np.cos(np.pi * u)) / 2
