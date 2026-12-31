"""Testy modelu: wszystko, co da się sprawdzić, jest porównywane z wartościami ze źródeł (reference/),
nie ze stałymi generatora.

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
REF = ROOT / "reference"


def load_doc(path):
    data = path.read_bytes()
    jl = struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20:20 + jl]), data[28 + jl:]


def load_nodes(path):
    doc, binary = load_doc(path)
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
        if node["name"] in nodes:
            nodes[node["name"]] = (np.vstack([nodes[node["name"]][0]] + pts), nodes[node["name"]][1] + tris)
        else:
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
        cls.spec = json.loads((REF / "measure.json").read_text())
        cls.sources = json.loads((REF / "dimensions.json").read_text())

    def test_every_check_cites_a_source_with_link(self):
        for item in self.spec:
            self.assertIn("http", item.get("source", ""), item["name"])

    def test_spec_values_come_from_sources_file(self):
        for item in self.spec:
            self.assertEqual(item["mm"], self.sources["values"][item["key"]]["mm"], item["name"])

    def test_model_matches_sources(self):
        for item in self.spec:
            with self.subTest(item["name"]):
                k0, p0 = item["from"].split(":", 1); k1, p1 = item["to"].split(":", 1)
                got = abs(extent(self.nodes, p1, item["axis"], k1) - extent(self.nodes, p0, item["axis"], k0)) * 1000
                self.assertLessEqual(abs(got - item["mm"]), item["tolerance_mm"], f"{got:.1f} mm, źródło {item['mm']} mm")

    def test_tyre_matches_designation_from_source(self):
        t = self.sources["values"]["tyre"]
        w, ar, rim = map(float, re.fullmatch(r"(\d+)/(\d+) R(\d+)", t["designation"]).groups())
        od = rim * 25.4 + 2 * ar / 100 * w
        for n in ("Wheel.Front.L", "Wheel.Front.R", "Wheel.Rear.L", "Wheel.Rear.R"):
            p = self.nodes[n][0]
            self.assertLessEqual(abs((p[:, 0].max() - p[:, 0].min()) * 1000 - od), 4, n)

    def test_wheel_cover_matches_photo_measurement(self):
        m = self.sources["values"]["tyre"]["measured"]
        p = self.nodes["Rim.Front.L"][0]
        self.assertLessEqual(abs((p[:, 1].max() - p[:, 1].min()) * 1000 - m["cover_diameter_mm"]), 2 * m["sigma_mm"])


class MeasuredPoints(unittest.TestCase):
    """Punkty zmierzone na zdjęciach (triangulacja z dwóch zdjęć, symetria na jednym) mają leżeć na modelu.
    Tolerancje wynikają z dokładności pomiaru (kilkanaście mm), nie z modelu."""

    @classmethod
    def setUpClass(cls):
        nodes = load_nodes(GLB)
        cls.cloud = np.vstack([p for n, (p, _) in nodes.items() if not n.startswith(("Interior", "Wheel", "Rim", "Underbody"))])
        rec = json.loads((REF / "reconstruction.json").read_text())["points"]
        skip = ("wheel", "ground", "handle", "antenna", "washer", "plate_f")          # części wystające ponad poszycie albo poza nim
        cls.points = {n: np.array(q["xyz"]) for n, q in rec.items() if not n.startswith(skip) and len(q["views"]) >= 2}
        for q in json.loads((REF / "sym_points.json").read_text())["points"]:
            if q["rms_px"] <= 8 and not q["name"].startswith("plate"):
                cls.points[q["view"] + ":" + q["name"]] = np.array(q["xyz"])

    def distances(self):
        return {n: float(np.sqrt(((self.cloud - p) ** 2).sum(1)).min()) * 1000 for n, p in self.points.items()}

    def test_enough_points(self):
        self.assertGreaterEqual(len(self.points), 40)

    def test_points_lie_on_model(self):
        d = self.distances()
        vals = np.array(list(d.values()))
        worst = max(d, key=d.get)
        self.assertLessEqual(np.median(vals), 12, f"mediana {np.median(vals):.0f} mm")
        self.assertLessEqual(np.percentile(vals, 90), 30, f"90 centyl {np.percentile(vals, 90):.0f} mm")
        self.assertLessEqual(vals.max(), 45, f"{worst}: {d[worst]:.0f} mm")


class Geometry(unittest.TestCase):
    """Szyby, lampy, koła i wnętrze mają być geometrią, nie teksturą."""

    @classmethod
    def setUpClass(cls):
        cls.nodes = load_nodes(GLB)
        cls.variant = json.loads((REF / "variant.json").read_text())

    def test_parts_exist_as_meshes(self):
        for pattern, least in ((r"Glass[.].*", 10), (r"Lamp[.]Head[.].*", 2), (r"Lamp[.]Tail[.].*", 2), (r"Lamp[.](RearFog|Reverse|Fog[.].*|Chmsl[.].*)", 6), (r"Wheel[.].*", 4),
                               (r"Rim[.].*", 4), (r"Interior[.].*", 6), (r"Plate[.].*", 2), (r"Mirror[.].*", 2)):
            found = [n for n in self.nodes if re.fullmatch(pattern, n)]
            self.assertGreaterEqual(len(found), least, pattern)
            for n in found:
                self.assertGreater(self.nodes[n][1], 10, n)

    def test_glass_is_recessed_from_paint(self):
        glass = self.nodes["Glass.glass_front_door.R"][0]
        body = self.nodes["Body"][0]
        near = body[(np.abs(body[:, 0] - glass[:, 0].mean()) < 0.6) & (body[:, 1] > glass[:, 1].min()) & (body[:, 1] < glass[:, 1].max())]
        self.assertLess(glass[:, 2].max(), near[:, 2].max())

    def test_no_textures(self):
        doc, _ = load_doc(GLB)
        self.assertFalse(doc.get("images")); self.assertFalse(doc.get("textures"))

    def test_plate_characters_are_solid(self):
        for n in ("Plate.Front", "Plate.Rear"):
            self.assertGreater(self.nodes[n][1], 300, n)

    def test_plate_text_is_the_agreed_one(self):
        import sys
        sys.path.insert(0, str(ROOT / "generator"))
        import details
        self.assertEqual(details.PLATE_TEXT, self.variant["plate_text"])

    def test_steering_side(self):
        z = self.nodes["Interior.steering"][0][:, 2]
        left = (z.min() + z.max()) / 2 < 0          # oś z wskazuje w prawo
        self.assertEqual("LHD" if left else "RHD", self.variant["steering"])


class HeldOut(unittest.TestCase):
    """Zdjęcie odłożone (tył wzorca) nie może występować w danych, z których powstał kształt i detale."""

    def test_held_out_photo_not_used_for_fitting(self):
        import sys
        sys.path.insert(0, str(ROOT / "tools"))
        import views
        self.assertNotIn(views.HELD_OUT, views.FIT)
        for f in ("landmarks.json", "outlines.json", "sym_pairs.json", "photo_features.json", "sym_points.json"):
            text = (REF / f).read_text()
            self.assertNotIn("b_rear", text, f)
            self.assertNotIn('"BR"', text, f)

    def test_held_out_comparison_is_reported(self):
        r = json.loads((REF / "results.json").read_text())["views"]
        self.assertIn("BR", r)
        self.assertIn("KONTROLA", r["BR"]["role"])


if __name__ == "__main__":
    unittest.main()
