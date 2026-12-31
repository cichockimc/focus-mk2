"""Rzut siatki przez kamerę i porównanie obrysu z maską zdjęcia (szybka wersja CPU do pętli dopasowania).

Liczby do raportu liczy `cmt compare` z toolkitu na maskach z WebGL; ten moduł służy do dopasowania.
"""
import json
import struct
from pathlib import Path

import cv2
import numpy as np

from views import PHOTOS, FILES, IGNORE_PX, IGNORE_BOXES, ROOT, VIEW_SCALE, PX_WEIGHT

SCALE = 0.5


def load_glb(path):
    data = Path(path).read_bytes()
    jl = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + jl]); binary = data[28 + jl:]
    out = []
    for node in doc["nodes"]:
        if "mesh" not in node:
            continue
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            def acc(i):
                a = doc["accessors"][i]; bv = doc["bufferViews"][a["bufferView"]]
                dt = {5126: "<f4", 5125: "<u4", 5123: "<u2"}[a["componentType"]]
                n = {"VEC3": 3, "SCALAR": 1, "VEC2": 2}[a["type"]]
                arr = np.frombuffer(binary, dt, a["count"] * n, bv.get("byteOffset", 0) + a.get("byteOffset", 0))
                return arr.reshape(-1, n) if n > 1 else arr
            out.append((node["name"], acc(prim["attributes"]["POSITION"]).astype(float), acc(prim["indices"]).reshape(-1, 3).astype(np.int64)))
    return out


def rodrigues(r):
    return cv2.Rodrigues(np.asarray(r, float))[0]


class Camera:
    """f, cx, cy, wektor obrotu (3), przesunięcie (3). Punkt świata -> kamera: R @ X + t."""
    def __init__(self, p, size):
        self.p = np.asarray(p, float).copy(); self.W, self.H = size

    @property
    def K(self):
        f, cx, cy = self.p[:3]
        return np.array([[f, 0, cx], [0, f, cy], [0, 0, 1.0]])

    @property
    def R(self):
        return rodrigues(self.p[3:6])

    @property
    def t(self):
        return self.p[6:9]

    def project(self, P):
        Xc = np.atleast_2d(P) @ self.R.T + self.t
        return Xc[:, :2] / Xc[:, 2:3] * self.p[0] + self.p[1:3], Xc[:, 2]

    def to_json(self):
        R = self.R; K = self.K
        return {"width": self.W, "height": self.H, "K": K.tolist(), "R": R.tolist(), "t": self.t.tolist(),
                "focal_px": float(self.p[0]), "principal": [float(self.p[1]), float(self.p[2])], "position": (-R.T @ self.t).tolist()}

    @staticmethod
    def from_json(c):
        K = np.array(c["K"]); R = np.array(c["R"])
        return Camera([K[0, 0], K[0, 2], K[1, 2], *cv2.Rodrigues(R)[0].ravel(), *c["t"]], (c["width"], c["height"]))


def load_cameras(path=None):
    d = json.loads(Path(path or ROOT / "reference" / "cameras.json").read_text())
    return {v: Camera.from_json(c) for v, c in d.items()}


def save_cameras(cams, path=None):
    Path(path or ROOT / "reference" / "cameras.json").write_text(json.dumps({v: c.to_json() for v, c in cams.items()}, indent=1))


class View:
    def __init__(self, name, cam, with_photo=False):
        self.name = name; self.cam = cam
        self.W, self.H = cam.W, cam.H
        self.s = VIEW_SCALE.get(name, SCALE); self.weight = PX_WEIGHT.get(name, 1.0)
        self.w, self.h = int(round(self.W * self.s)), int(round(self.H * self.s))
        m = cv2.imread(str(PHOTOS / f"{FILES[name]}_mask.png"), 0)
        self.mask = (cv2.resize(m, (self.w, self.h), interpolation=cv2.INTER_AREA) > 127).astype(np.uint8)
        self.photo = cv2.resize(cv2.imread(str(PHOTOS / f"{FILES[name]}.png")), (self.w, self.h), interpolation=cv2.INTER_AREA) if with_photo else None
        cnt, _ = cv2.findContours(self.mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        self.contour_all = max(cnt, key=len).reshape(-1, 2)[::5]
        self.fixed_ignore = np.zeros((self.h, self.w), np.uint8)
        for poly in IGNORE_PX.get(name, []):
            cv2.fillPoly(self.fixed_ignore, [np.round(np.array(poly) * self.s).astype(np.int32)], 1)
        b = 3      # brzeg kadru: obrys ucięty przez krawędź zdjęcia nie jest obrysem auta
        self.fixed_ignore[:b] = 1; self.fixed_ignore[-b:] = 1; self.fixed_ignore[:, :b] = 1; self.fixed_ignore[:, -b:] = 1
        self.update_ignore()

    def update_ignore(self):
        ig = self.fixed_ignore.copy()
        for lo, hi in IGNORE_BOXES:
            c = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
            uv, d = self.cam.project(c)
            if (d < 0.1).any():
                continue
            a = np.floor(uv.min(0) * self.s).astype(int) - 4; e = np.ceil(uv.max(0) * self.s).astype(int) + 4
            ig[max(a[1], 0):max(e[1], 0), max(a[0], 0):max(e[0], 0)] = 1
        self.ignore = ig.astype(bool)
        c = self.contour_all
        self.contour = c[~self.ignore[c[:, 1], c[:, 0]]]

    def render(self, meshes, cam=None, base=None):
        """Maska rzutu siatek. Siatki oznaczone nazwą 'Body' są zamknięte, więc rysowane są tylko ścianki
        zwrócone w jedną stronę (suma ich rzutów to ten sam obrys). OpenCV wypełnia wiele wielokątów regułą
        parzystości, dlatego każdy trójkąt jest rysowany osobno."""
        cam = cam or self.cam
        img = np.zeros((self.h, self.w), np.uint8) if base is None else base.copy()
        for name, P, tri in meshes:
            uv, depth = cam.project(P)
            q = uv[tri] * self.s
            ok = (depth[tri] > 0.1).all(1)
            area = (q[:, 1, 0] - q[:, 0, 0]) * (q[:, 2, 1] - q[:, 0, 1]) - (q[:, 2, 0] - q[:, 0, 0]) * (q[:, 1, 1] - q[:, 0, 1])
            if name == "Body":
                ok &= area > 0
            ok &= np.abs(area) > 1e-3
            pts = np.clip(np.round(q[ok] * 16), -(1 << 20), 1 << 20).astype(np.int32)
            for p in pts:
                cv2.fillConvexPoly(img, p, 1, lineType=cv2.LINE_8, shift=4)
        return img

    def distances(self, model):
        """Odległości ze znakiem (px zdjęcia w pełnej skali) w punktach obrysu maski: + gdy model wystaje poza zdjęcie."""
        din = cv2.distanceTransform(model, cv2.DIST_L2, 5)
        dout = cv2.distanceTransform(1 - model, cv2.DIST_L2, 5)
        c = self.contour
        return (din[c[:, 1], c[:, 0]] - dout[c[:, 1], c[:, 0]]) / self.s

    def distances_model(self, model):
        """Odwrotny kierunek: odległość punktów obrysu modelu od maski zdjęcia (+ gdy model wystaje)."""
        cnt, _ = cv2.findContours(model, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        if not cnt:
            return np.zeros(0)
        c = max(cnt, key=len).reshape(-1, 2)[::5]
        c = c[~self.ignore[c[:, 1], c[:, 0]]]
        din = cv2.distanceTransform(self.mask, cv2.DIST_L2, 5); dout = cv2.distanceTransform(1 - self.mask, cv2.DIST_L2, 5)
        return (dout[c[:, 1], c[:, 0]] - din[c[:, 1], c[:, 0]]) / self.s

    def stats(self, model):
        d = np.abs(self.distances(model))
        keep = ~self.ignore
        inter = (model & self.mask & keep).sum(); union = ((model | self.mask) & keep).sum()
        return {"iou": float(inter / max(union, 1)), "mean_px": float(d.mean()), "p95_px": float(np.percentile(d, 95))}

    def overlay(self, model, path):
        im = (self.photo * 0.6).astype(np.uint8)
        e1 = cv2.morphologyEx(self.mask, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8)) > 0
        e2 = cv2.morphologyEx(model, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8)) > 0
        im[self.ignore] = (im[self.ignore] * 0.5).astype(np.uint8)
        im[e1] = (0, 255, 255); im[e2] = (0, 0, 255)
        cv2.imwrite(str(path), im)
