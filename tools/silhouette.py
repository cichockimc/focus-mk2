"""Rzut siatki przez skalibrowaną kamerę i porównanie obrysu z maską zdjęcia (szybka wersja CPU).

Oficjalne liczby do raportu liczy `cmt compare` z toolkitu; ten moduł służy do pętli dopasowania.
"""
import json
import struct
from pathlib import Path

import cv2
import numpy as np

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
            out.append((node["name"], acc(prim["attributes"]["POSITION"]).astype(float), acc(prim["indices"]).reshape(-1, 3)))
    return out


class View:
    def __init__(self, name, cam_path, mask_path, photo_path=None):
        c = json.load(open(cam_path))
        self.name = name
        self.K = np.array(c["K"], float); self.R = np.array(c["R"], float); self.t = np.array(c["t"], float)
        self.W, self.H = c["width"], c["height"]
        self.w, self.h = int(round(self.W * SCALE)), int(round(self.H * SCALE))
        m = cv2.imread(str(mask_path), cv2.IMREAD_GRAYSCALE)
        self.mask = (cv2.resize(m, (self.w, self.h), interpolation=cv2.INTER_AREA) > 127).astype(np.uint8)
        self.photo = cv2.resize(cv2.imread(str(photo_path)), (self.w, self.h), interpolation=cv2.INTER_AREA) if photo_path else None
        self.ignore = np.zeros((self.h, self.w), bool)
        cnt, _ = cv2.findContours(self.mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        c = max(cnt, key=len).reshape(-1, 2)
        self.contour = c[::6]

    def project(self, P):
        Xc = P @ self.R.T + self.t
        uv = Xc[:, :2] / Xc[:, 2:3]
        return (uv * [self.K[0, 0], self.K[1, 1]] + [self.K[0, 2], self.K[1, 2]]) * SCALE, Xc[:, 2]

    def render(self, meshes):
        img = np.zeros((self.h, self.w), np.uint8)
        for _, P, tri in meshes:
            uv, depth = self.project(P)
            pts = np.round(uv[tri] * 16).astype(np.int32)
            ok = (depth[tri] > 0.1).all(1)
            for p in pts[ok]:
                cv2.fillConvexPoly(img, p, 1, lineType=cv2.LINE_8, shift=4)
        return img

    def distances(self, model):
        """Odległości ze znakiem (px zdjęcia w pełnej skali): + gdy model wystaje poza zdjęcie."""
        din = cv2.distanceTransform(model, cv2.DIST_L2, 5)
        dout = cv2.distanceTransform(1 - model, cv2.DIST_L2, 5)
        c = self.contour
        keep = ~self.ignore[c[:, 1], c[:, 0]]
        c = c[keep]
        return (din[c[:, 1], c[:, 0]] - dout[c[:, 1], c[:, 0]]) / SCALE, c

    def overlay(self, model, path):
        im = (self.photo * 0.55).astype(np.uint8)
        e1 = cv2.morphologyEx(self.mask, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8)) > 0
        e2 = cv2.morphologyEx(model, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8)) > 0
        im[e1] = (0, 255, 255); im[e2] = (0, 0, 255)
        im[self.ignore] = (im[self.ignore] * 0.5).astype(np.uint8)
        cv2.imwrite(str(path), im)


def default_views(photos=None, out="out", names="ABCD"):
    import os
    photos = photos or os.environ.get("FOCUS_PHOTOS", "local/photos")
    files = {"A": "blau_front", "B": "blau_front1", "C": "blau_rear", "D": "blau_rear1"}
    return [View(n, f"{out}/camera_{n}.json", f"{photos}/{files[n]}_mask.png", f"{photos}/{files[n]}.png") for n in names]


if __name__ == "__main__":
    import sys
    meshes = load_glb(sys.argv[1])
    for v in default_views():
        m = v.render(meshes)
        d, _ = v.distances(m)
        inter = (m & v.mask).sum(); union = (m | v.mask).sum()
        print(f"{v.name}: IoU {inter/union:.3f}  |d| średnio {np.abs(d).mean():.1f}px  p95 {np.percentile(np.abs(d),95):.1f}px  (pełna skala)")
        v.overlay(m, f"out/overlay_{v.name}.jpg")
