"""Testy modelu: wymiary porównywane z wartościami ze źródeł (reference/), nie ze stałymi generatora.

Uruchomienie: python -m unittest discover -s tests -v
"""
import json
import re
import struct
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
GLB = ROOT / "docs" / "focus.glb"


def load_nodes(path):
    data = path.read_bytes()
    jl = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + jl]); binary = data[28 + jl:]
    nodes = {}
    for node in doc["nodes"]:
        if "mesh" not in node:
            continue
        pts, tris = [], 0
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            a = doc["accessors"][prim["attributes"]["POSITION"]]; bv = doc["bufferViews"][a["bufferView"]]
            arr = np.frombuffer(binary, "<f4", a["count"] * 3, bv.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, 3)
            ia = doc["accessors"][prim["indices"]]; ib = doc["bufferViews"][ia["bufferView"]]
            dt = {5125: "<u4", 5123: "<u2"}[ia["componentType"]]
            idx = np.frombuffer(binary, dt, ia["count"], ib.get("byteOffset", 0) + ia.get("byteOffset", 0))
            pts.append(arr[np.unique(idx)]); tris += ia["count"] // 3
        nodes[node["name"]] = (np.vstack(pts), tris)
    return nodes


def extent(nodes, pattern, axis, kind):
    sel = [p for n, (p, _) in nodes.items() if re.fullmatch(pattern, n)]
    assert sel, f"brak węzłów pasujących do {pattern}"
    v = np.vstack(sel)[:, "xyz".index(axis)]
    return {"min": v.min(), "max": v.max(), "center": (v.min() + v.max()) / 2}[kind]


class Dimensions(unittest.TestCase):
    """Każdy wpis reference/measure.json: wartość ze źródła, tolerancja i odnośnik do źródła."""

    @classmethod
    def setUpClass(cls):
        cls.nodes = load_nodes(GLB)
        cls.spec = json.loads((ROOT / "reference" / "measure.json").read_text())
        cls.sources = json.loads((ROOT / "reference" / "dimensions.json").read_text())

    def test_every_check_cites_a_source(self):
        for item in self.spec:
            self.assertTrue(item.get("source"), item["name"])

    def test_spec_values_come_from_sources_file(self):
        documented = {v["mm"] for v in self.sources["values"].values()} | {v["conflict"]["mm"] for v in self.sources["values"].values() if "conflict" in v}
        for item in self.spec:
            self.assertIn(item["mm"], documented, f"{item['name']}: {item['mm']} mm nie występuje w reference/dimensions.json")

    def test_model_matches_sources(self):
        for item in self.spec:
            with self.subTest(item["name"]):
                k0, p0 = item["from"].split(":", 1); k1, p1 = item["to"].split(":", 1)
                got = abs(extent(self.nodes, p1, item["axis"], k1) - extent(self.nodes, p0, item["axis"], k0)) * 1000
                self.assertLessEqual(abs(got - item["mm"]), item["tolerance_mm"], f"{got:.1f} mm, źródło {item['mm']} mm")


class Geometry(unittest.TestCase):
    """Szyby, lampy, koła i wnętrze mają być geometrią, nie teksturą."""

    @classmethod
    def setUpClass(cls):
        cls.nodes = load_nodes(GLB)

    def test_parts_exist_as_meshes(self):
        for pattern, least in ((r"Glass[.].*", 10), (r"Lamp[.]Head[.].*", 2), (r"Lamp[.]Tail[.].*", 2), (r"Wheel[.].*", 4),
                               (r"Rim[.].*", 4), (r"Interior[.].*", 6), (r"Plate[.].*", 2), (r"Mirror[.].*", 2)):
            found = [n for n in self.nodes if re.fullmatch(pattern, n)]
            self.assertGreaterEqual(len(found), least, pattern)
            for n in found:
                self.assertGreater(self.nodes[n][1], 10, n)

    def test_glass_is_recessed_from_paint(self):
        # tafla szyby bocznej leży pod powierzchnią lakieru (cofnięta), a nie na niej
        glass = self.nodes["Glass.glass_front_door.R"][0]
        body = self.nodes["Body"][0]
        near = body[(np.abs(body[:, 0] - glass[:, 0].mean()) < 0.6) & (body[:, 1] > glass[:, 1].min()) & (body[:, 1] < glass[:, 1].max())]
        self.assertLess(glass[:, 2].max(), near[:, 2].max())

    def test_no_textures(self):
        data = GLB.read_bytes(); jl = struct.unpack_from("<I", data, 12)[0]
        doc = json.loads(data[20:20 + jl])
        self.assertFalse(doc.get("images")); self.assertFalse(doc.get("textures"))

    def test_plate_characters_are_solid(self):
        pts, tris = self.nodes["Plate.Rear"]
        self.assertGreater(tris, 300)


if __name__ == "__main__":
    unittest.main()
