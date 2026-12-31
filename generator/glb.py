"""Minimalny zapis GLB 2.0: węzły, siatki z wieloma prymitywami, materiały PBR."""
import json
import struct

import numpy as np


class Scene:
    def __init__(self):
        self.doc = {"asset": {"version": "2.0", "generator": "focus-mk2 generator"}, "scene": 0,
                    "scenes": [{"nodes": []}], "nodes": [], "meshes": [], "accessors": [], "bufferViews": [],
                    "materials": [], "extensionsUsed": []}
        self.bin = bytearray()
        self.mat_index = {}
        self.nodes = {}

    def _put(self, arr, ctype, kind, target=None):
        arr = np.ascontiguousarray(arr)
        while len(self.bin) % 4:
            self.bin.append(0)
        view = {"buffer": 0, "byteOffset": len(self.bin), "byteLength": arr.nbytes}
        if target:
            view["target"] = target
        self.doc["bufferViews"].append(view)
        self.bin.extend(arr.tobytes())
        acc = {"bufferView": len(self.doc["bufferViews"]) - 1, "componentType": ctype, "count": len(arr), "type": kind}
        if kind == "VEC3" and ctype == 5126:
            acc["min"] = arr.min(0).tolist(); acc["max"] = arr.max(0).tolist()
        self.doc["accessors"].append(acc)
        return len(self.doc["accessors"]) - 1

    def material(self, name, color, metallic=0.0, roughness=0.5, alpha=1.0, double=False, emissive=None,
                 clearcoat=None, transmission=None):
        if name in self.mat_index:
            return self.mat_index[name]
        m = {"name": name, "pbrMetallicRoughness": {"baseColorFactor": [*color, alpha], "metallicFactor": metallic,
                                                    "roughnessFactor": roughness}}
        if alpha < 1:
            m["alphaMode"] = "BLEND"
        if double:
            m["doubleSided"] = True
        if emissive:
            m["emissiveFactor"] = list(emissive)
        ext = {}
        if clearcoat is not None:
            ext["KHR_materials_clearcoat"] = {"clearcoatFactor": clearcoat, "clearcoatRoughnessFactor": 0.05}
        if transmission is not None:
            ext["KHR_materials_transmission"] = {"transmissionFactor": transmission}
        if ext:
            m["extensions"] = ext
            for e in ext:
                if e not in self.doc["extensionsUsed"]:
                    self.doc["extensionsUsed"].append(e)
        self.doc["materials"].append(m)
        self.mat_index[name] = len(self.doc["materials"]) - 1
        return self.mat_index[name]

    def add(self, node, material, positions, normals, triangles):
        """Dokłada prymityw do węzła `node` (tworzy go przy pierwszym użyciu)."""
        positions = np.asarray(positions, "<f4").reshape(-1, 3)
        normals = np.asarray(normals, "<f4").reshape(-1, 3)
        triangles = np.asarray(triangles, "<u4").reshape(-1, 3)
        if len(triangles) == 0:
            return
        ln = np.linalg.norm(normals, axis=1, keepdims=True)
        normals = (normals / np.maximum(ln, 1e-12)).astype("<f4")
        prim = {"attributes": {"POSITION": self._put(positions, 5126, "VEC3", 34962),
                               "NORMAL": self._put(normals, 5126, "VEC3", 34962)},
                "indices": self._put(triangles.ravel(), 5125, "SCALAR", 34963), "material": material}
        if node not in self.nodes:
            self.doc["meshes"].append({"name": node, "primitives": []})
            self.doc["nodes"].append({"name": node, "mesh": len(self.doc["meshes"]) - 1})
            self.doc["scenes"][0]["nodes"].append(len(self.doc["nodes"]) - 1)
            self.nodes[node] = len(self.doc["meshes"]) - 1
        self.doc["meshes"][self.nodes[node]]["primitives"].append(prim)

    def save(self, path):
        if not self.doc["extensionsUsed"]:
            del self.doc["extensionsUsed"]
        while len(self.bin) % 4:
            self.bin.append(0)
        self.doc["buffers"] = [{"byteLength": len(self.bin)}]
        js = json.dumps(self.doc, separators=(",", ":")).encode()
        js += b" " * (-len(js) % 4)
        with open(path, "wb") as f:
            f.write(struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(js) + 8 + len(self.bin)))
            f.write(struct.pack("<I4s", len(js), b"JSON")); f.write(js)
            f.write(struct.pack("<I4s", len(self.bin), b"BIN\0")); f.write(bytes(self.bin))


def revolve(profile, segments, axis_point, flatten_y=None):
    """Bryła obrotowa wokół osi równoległej do z. profile: [(r, z_local)], zamknięty obrys przekroju."""
    profile = np.asarray(profile, float)
    ang = np.linspace(0, 2 * np.pi, segments, endpoint=False)
    n = len(profile)
    P = np.zeros((segments, n, 3))
    P[..., 0] = axis_point[0] + profile[None, :, 0] * np.cos(ang)[:, None]
    P[..., 1] = axis_point[1] + profile[None, :, 0] * np.sin(ang)[:, None]
    P[..., 2] = axis_point[2] + profile[None, :, 1]
    if flatten_y is not None:
        P[..., 1] = np.maximum(P[..., 1], flatten_y)
    tri = []
    for a in range(segments):
        b = (a + 1) % segments
        for k in range(n):
            l = (k + 1) % n
            tri += [(a * n + k, b * n + k, a * n + l), (b * n + k, b * n + l, a * n + l)]
    P = P.reshape(-1, 3); tri = np.array(tri)
    return P, tri


def vertex_normals(P, tri):
    n = np.zeros_like(P)
    a, b, c = P[tri[:, 0]], P[tri[:, 1]], P[tri[:, 2]]
    fn = np.cross(b - a, c - a)
    for k in range(3):
        np.add.at(n, tri[:, k], fn)
    return n


def orient_outward(P, tri, center):
    a, b, c = P[tri[:, 0]], P[tri[:, 1]], P[tri[:, 2]]
    fn = np.cross(b - a, c - a)
    flip = ((a + b + c) / 3 - center) * fn
    if flip.sum() < 0:
        tri = tri[:, ::-1]
    return tri
