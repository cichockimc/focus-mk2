"""Buduje model Forda Focusa II 5d (przed liftem) i zapisuje GLB.

Użycie: python generator/build.py out/focus.glb
Kształt poszycia: generator/shape.json (dopasowany do zdjęć, patrz tools/fit_silhouette.py).
Położenie detali: reference/reconstruction.json (punkty 3D wyznaczone ze zdjęć).
"""
import json
import sys
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import Polygon, box

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from glb import Scene, revolve, vertex_normals, orient_outward
from skin import Skin
from surface import Body, X_FRONT, X_REAR
import details

AXLE_X = 1.320
TRACK_F, TRACK_R = 1.535, 1.531


def photo_features():
    p = HERE.parent / "reference" / "photo_features.json"
    return json.loads(p.read_text()) if p.exists() else {"polygons": {}, "arches": {}}


def materials(sc):
    m = {}
    m["paint"] = sc.material("lakier", (0.006, 0.13, 0.50), 0.55, 0.32, clearcoat=1.0)
    m["glass"] = sc.material("szyba", (0.03, 0.05, 0.06), 0.0, 0.05, alpha=0.38, double=True)
    m["trim"] = sc.material("tworzywo", (0.018, 0.018, 0.02), 0.0, 0.72)
    m["gap"] = sc.material("szczelina", (0.004, 0.004, 0.005), 0.0, 0.9, double=True)
    m["chrome"] = sc.material("chrom", (0.9, 0.9, 0.92), 1.0, 0.12)
    m["reflector"] = sc.material("odbłyśnik", (0.82, 0.83, 0.85), 1.0, 0.22, double=True)
    m["lens"] = sc.material("klosz", (1.0, 1.0, 1.0), 0.0, 0.04, alpha=0.22, double=True)
    m["red"] = sc.material("klosz czerwony", (0.55, 0.01, 0.01), 0.0, 0.15, alpha=0.82, double=True)
    m["amber"] = sc.material("klosz pomarańczowy", (0.9, 0.35, 0.02), 0.0, 0.2, alpha=0.85, double=True)
    m["white"] = sc.material("klosz mleczny", (0.85, 0.85, 0.85), 0.0, 0.2, alpha=0.8, double=True)
    m["tyre"] = sc.material("opona", (0.015, 0.015, 0.015), 0.0, 0.88)
    m["cover"] = sc.material("kołpak", (0.62, 0.63, 0.65), 0.75, 0.33, double=True)
    m["dark"] = sc.material("ciemne", (0.008, 0.008, 0.009), 0.0, 0.85, double=True)
    m["capblue"] = sc.material("emblemat", (0.01, 0.03, 0.18), 0.3, 0.25)
    m["cabin"] = sc.material("wnętrze", (0.10, 0.10, 0.11), 0.0, 0.9, double=True)
    m["seat"] = sc.material("tapicerka", (0.16, 0.17, 0.19), 0.0, 0.95, double=True)
    m["dash"] = sc.material("deska", (0.055, 0.055, 0.06), 0.0, 0.7, double=True)
    m["plate"] = sc.material("tablica", (0.9, 0.9, 0.88), 0.0, 0.45)
    m["plateblue"] = sc.material("tablica pas UE", (0.0, 0.05, 0.45), 0.0, 0.45)
    m["ink"] = sc.material("tablica znaki", (0.01, 0.01, 0.01), 0.0, 0.5)
    m["mirror"] = sc.material("lustro", (0.75, 0.78, 0.8), 1.0, 0.03)
    return m


def landmarks():
    rep = json.loads((HERE.parent / "reference" / "reconstruction.json").read_text())
    return {n: np.array(q["xyz"]) for n, q in rep["points"].items()}


def regions(skin, lm):
    """Obszary prawej połowy poszycia w (x, v). Zwraca słownik nazw -> wielokąt."""
    L = lambda n: skin.locate(lm[n])
    yz = skin.locate_yz
    R = {}
    PF = photo_features()
    from_photo = lambda n: Polygon(PF["polygons"][n]["xv"]).buffer(0) if n in PF["polygons"] else None
    bf, bt, br = L("bpillar_belt_front"), L("bpillar_top_front"), L("bpillar_belt_rear")
    rr, qt, st = L("reardoor_glass_rear_low"), L("quarter_glass_tip"), L("sail_tip")
    wt, hr, tl = L("windshield_top_R"), L("hood_rear_R"), L("taillamp_low_inner_R")
    VB, VT = 1.97, float(np.clip(bt[1], 1.04, 1.2))
    rnd = lambda p, r=0.018: p.buffer(-r).buffer(r)

    R["glass_front_door"] = rnd(Polygon([(bf[0], VB), (st[0] - 0.10, VB), (st[0] - 0.10, VT + 0.04), (wt[0] - 0.03, VT), (bt[0], VT)]))
    R["sail"] = Polygon([(st[0] - 0.10, VB), (st[0], VB), (st[0] - 0.10, VT + 0.07)])
    R["glass_rear_door"] = rnd(Polygon([(br[0], VB), (br[0] + 0.03, VT), (-0.70, VT + 0.03), (rr[0] + 0.06, VT + 0.14), (rr[0], VB)]))
    R["glass_quarter"] = rnd(Polygon([(rr[0] - 0.055, VB), (rr[0] - 0.055, VT + 0.17), ((rr[0] + qt[0]) / 2 - 0.02, VT + 0.29),
                                      (qt[0] + 0.03, qt[1] - 0.11), (qt[0], qt[1]), (qt[0] + 0.035, VB), (rr[0] - 0.25, VB)]), 0.012)
    outer = Polygon([(st[0] + 0.02, VB + 0.035), (st[0] - 0.10, VT - 0.005), (wt[0] - 0.01, VT - 0.045), (bt[0], VT - 0.045), (-0.70, VT - 0.015),
                     (rr[0] + 0.05, VT + 0.095), ((rr[0] + qt[0]) / 2 - 0.03, VT + 0.24), (qt[0] - 0.035, qt[1] - 0.03), (qt[0] - 0.01, VB + 0.035)])
    glasses = shapely.unary_union([R["glass_front_door"], R["glass_rear_door"], R["glass_quarter"]])
    R["dlo_frame"] = outer.difference(glasses).difference(R["sail"])

    R["windshield"] = rnd(Polygon([(wt[0] + 0.035, 0), (wt[0] + 0.02, 0.5), (wt[0] + 0.005, 0.90), (hr[0] - 0.05, 0.90),
                                   (hr[0] + 0.05, 0.6), (hr[0] + 0.11, 0.3), (hr[0] + 0.12, 0), (hr[0] + 0.12, -0.2), (wt[0] + 0.035, -0.2)]), 0.02)
    R["cowl"] = Polygon([(hr[0] + 0.12, 0), (hr[0] + 0.11, 0.3), (hr[0] + 0.05, 0.6), (hr[0] - 0.05, 0.90), (hr[0] - 0.045, 0.975),
                         (hr[0] + 0.09, 0.65), (hr[0] + 0.16, 0.3), (hr[0] + 0.175, 0)]).difference(R["windshield"])
    R["backlight"] = rnd(Polygon([(-1.648, -0.2), (-1.648, 0.80), (-1.75, 0.87), (tl[0] + 0.01, 0.86), (tl[0] - 0.03, 0.5),
                                  (tl[0] - 0.035, 0), (tl[0] - 0.035, -0.2)]), 0.02)
    R["chmsl"] = Polygon([(-1.632, 0), (-1.632, 0.27), (-1.606, 0.27), (-1.606, 0)])
    R["taillamp"] = rnd(Polygon([tl, (tl[0], 0.935), (-1.76, 0.945), (-1.665, 0.90), (-1.63, 1.0), (-1.665, 1.25), (-1.76, 1.5),
                                 (tl[0] + 0.03, tl[1] + 0.30)]).buffer(0), 0.012)
    if from_photo("taillamp") is not None:
        R["taillamp"] = from_photo("taillamp")       # obrys zmierzony na zdjęciu D
    hi, gt, hl = L("headlamp_R_inner_low"), L("grille_top_R"), L("headlamp_R_rear_low")
    R["headlamp"] = rnd(Polygon([hi, (gt[0] - 0.005, gt[1] + 0.06), (1.93, 1.03), (1.76, 1.03), (1.62, 1.22), (1.70, 1.62), (1.83, 2.15), hl,
                                 ((hi[0] + hl[0]) / 2 + 0.02, (hi[1] + hl[1]) / 2)]).buffer(0), 0.012)

    if from_photo("headlamp") is not None:
        R["headlamp"] = from_photo("headlamp")       # obrys zmierzony na zdjęciu A
    g, gl = lm["grille_top_R"], lm["grille_low_R"]
    R["grille"] = skin.poly_yz([(0, 0.705), (0.2, 0.70), (g[2], g[1]), (g[2] - 0.02, (g[1] + gl[1]) / 2), (gl[2], gl[1]), (0.15, 0.588), (0, 0.585)])
    R["lower_grille"] = skin.poly_yz([(0, 0.40), (0.30, 0.40), (0.39, 0.39), (0.37, 0.315), (0.2, 0.30), (0, 0.295)])
    fb = [lm[n] for n in ("fogbezel_TL", "fogbezel_TR", "fogbezel_BR", "fogbezel_BL")]
    R["fog_bezel"] = skin.poly_yz([(p[2], p[1]) for p in fb], round_r=0.006)
    if from_photo("fog_bezel") is not None:
        R["fog_bezel"] = from_photo("fog_bezel")     # obrys zmierzony na zdjęciu A
    R["fog_lamp"] = skin.disc(*yz(lm["fog_R"][1], lm["fog_R"][2]), 0.042)
    rf = [lm[n] for n in ("rearfog_TL", "rearfog_TR", "rearfog_bottom")]
    R["rear_fog"] = skin.poly_yz([(rf[0][2], rf[0][1]), (rf[1][2], rf[1][1]), (rf[1][2] - 0.02, rf[2][1] + 0.015), (rf[2][2], rf[2][1]),
                                  (rf[0][2] + 0.03, rf[2][1] + 0.015)], front=False)
    pt, pb = lm["plate_rear_top_R"], lm["plate_rear_bot_R"]
    R["plate_recess"] = skin.poly_yz([(0, pt[1] + 0.03), (pt[2] + 0.05, pt[1] + 0.03), (pt[2] + 0.07, pb[1] - 0.03), (0, pb[1] - 0.03)], front=False)
    tip = lm["bumperstrip_R_tip"]
    y0, y1 = tip[1] - 0.035, tip[1] + 0.035
    xs_tip = tip[0]
    if from_photo("rear_strip") is not None:         # wysokość i koniec listwy ze zdjęcia D
        c = np.asarray(from_photo("rear_strip").exterior.coords)
        Sp = skin.body.point(c[:, 0], c[:, 1])
        y0, y1 = np.percentile(Sp[:, 1], 12), np.percentile(Sp[:, 1], 88)
        xs_tip = c[:, 0].max()
    R["rear_strip"] = skin.region_where(lambda S, X, V: (X < xs_tip) & (S[..., 1] > y0) & (S[..., 1] < y1) & (V < 3.6))
    R["repeater"] = skin.disc(*L("repeater"), 0.02)
    fc = L("fuel_cap")
    R["fuel_cap_gap"] = skin.disc(*fc, 0.086).difference(skin.disc(*fc, 0.082))

    # nadkola
    for name, xc, key in (("arch_front", AXLE_X, "front"), ("arch_rear", -AXLE_X, "rear")):
        a = PF["arches"].get(key, {"radius_m": 0.35, "center_y_m": 0.32})   # promień i środek łuku zmierzone na zdjęciach
        R[name] = skin.region_where(lambda S, X, V, xc=xc, a=a: ((S[..., 0] - xc) ** 2 + (S[..., 1] - a["center_y_m"]) ** 2 < a["radius_m"] ** 2) & (V > 2.05) & (V < 4.6))
    arches = shapely.unary_union([R["arch_front"], R["arch_rear"]])
    R["valance_front"] = skin.region_where(lambda S, X, V: (X > 1.60) & (S[..., 1] < 0.295) & (V > 2.5) & (V < 4.0)).difference(arches)
    R["valance_rear"] = skin.region_where(lambda S, X, V: (X < -1.62) & (S[..., 1] < 0.405) & (V > 2.5) & (V < 4.0)).difference(arches).difference(R["rear_fog"])
    R["underbody"] = box(X_REAR, 4.0, X_FRONT, 5.2).difference(arches)

    # szczeliny (linie podziału blach)
    d1, dg, d3 = L("door1_front_bottom"), L("doorgap_bottom"), L("reardoor_rear_bottom")
    lines = {
        "hood_side": [(hr[0] - 0.045, 0.992), (1.40, 1.0), (1.76, 1.0)],
        "hood_front": [(gt[0] - 0.005, gt[1] + 0.02), yz(0.712, 0.2), yz(0.716, 0.0), (yz(0.716, 0.0)[0], -0.1)],
        "door_front": [(st[0] + 0.004, VB + 0.03), (st[0] - 0.03, 2.3), ((st[0] + d1[0]) / 2, 3.0), d1],
        "door_b": [(bf[0] - 0.085, VB + 0.03), (dg[0], 2.8), dg],
        "door_rear": [(rr[0] - 0.028, VB + 0.03), (rr[0] - 0.028, 2.45), (rr[0] + 0.04, 2.9), (rr[0] + 0.12, 3.3), d3],
        "door_bottom_1": [d1, dg], "door_bottom_2": [dg, d3],
        "gate_bottom": [yz(0.725, 0.585, False), yz(0.712, 0.3, False), yz(0.708, 0.0, False), (yz(0.708, 0.0, False)[0], -0.1)],
    }
    gaps = [skin.strip(p, 0.005) for p in lines.values()] + [R["fuel_cap_gap"]]
    R["gaps"] = shapely.unary_union(gaps)

    # listwy boczne (wystają ponad poszycie, nie wycinają lakieru)
    sf, sr = L("strip_front_end"), L("strip_rear_end")
    vline = lambda x: sf[1] + (sr[1] - sf[1]) * (x - sf[0]) / (sr[0] - sf[0])
    xb = dg[0]
    R["moulding_front"] = skin.strip([(sf[0], vline(sf[0])), (xb + 0.035, vline(xb + 0.035))], 0.036)
    R["moulding_rear"] = skin.strip([(xb - 0.035, vline(xb - 0.035)), (sr[0], vline(sr[0]))], 0.036)
    gs = lm["gate_strip_R"]
    R["gate_strip"] = skin.poly_yz([(0, gs[1] + 0.02), (gs[2], gs[1] + 0.017), (gs[2], gs[1] - 0.02), (0, gs[1] - 0.018)], front=False)
    return R


RIGHT_ONLY = {"rear_fog", "fuel_cap_gap"}


def add_skin(sc, M, skin, R, side):
    s = "R" if side > 0 else "L"
    mesh, wall = skin.mesh, skin.wall
    domain = box(X_REAR, 0.0, X_FRONT, 5.0)
    clip = lambda p: p.intersection(domain)

    def put(node, mat, poly, offset=0.0):
        P, N, T = mesh(clip(poly), side, offset)
        sc.add(node, mat, P, N, T)

    def rim(node, mat, poly, d0, d1):
        P, N, T = wall(clip(poly), side, d0, d1)
        sc.add(node, mat, P, N, T)

    cut = []   # wszystko, co nie jest lakierem
    use = lambda n: (side > 0 or n not in RIGHT_ONLY) and n in R and not R[n].is_empty
    gaps = R["gaps"] if side > 0 else R["gaps"].difference(R["fuel_cap_gap"])

    # szyby: tafla cofnięta o 5 mm, wąska ścianka uszczelki
    for n in ("windshield", "backlight", "glass_front_door", "glass_rear_door", "glass_quarter"):
        put(f"Glass.{n}.{s}", M["glass"], R[n], -0.005); rim(f"Trim.seal.{s}", M["trim"], R[n], 0.0, -0.006); cut.append(R[n])
    for n in ("dlo_frame", "sail", "cowl"):
        put(f"Trim.{n}.{s}", M["trim"], R[n], -0.001); cut.append(R[n])

    # reflektor: klosz równo z poszyciem, za nim misa odbłyśnika z dwiema wnękami
    hp = R["headlamp"]
    put(f"Lamp.Head.{s}", M["lens"], hp); rim(f"Lamp.Head.{s}", M["trim"], hp, 0.0, -0.05); cut.append(hp)
    c = np.array(hp.centroid.coords[0])
    bowl = lambda x, v: -0.05 - 0.04 * np.exp(-(((x - c[0] - 0.07) / 0.06) ** 2 + ((v - c[1] + 0.05) / 0.22) ** 2)) \
                              - 0.04 * np.exp(-(((x - c[0] + 0.07) / 0.06) ** 2 + ((v - c[1] - 0.1) / 0.22) ** 2))
    put(f"Lamp.Head.{s}", M["reflector"], hp, bowl)
    # lampa tylna
    tp = R["taillamp"]
    put(f"Lamp.Tail.{s}", M["red"], tp); rim(f"Lamp.Tail.{s}", M["trim"], tp, 0.0, -0.03); put(f"Lamp.Tail.{s}", M["reflector"], tp, -0.03); cut.append(tp)
    put(f"Lamp.Chmsl.{s}", M["red"], R["chmsl"]); cut.append(R["chmsl"])
    put(f"Lamp.Repeater.{s}", M["white"], R["repeater"], 0.004); rim(f"Lamp.Repeater.{s}", M["white"], R["repeater"], 0.0, 0.004); cut.append(R["repeater"])
    if use("rear_fog"):
        rp = R["rear_fog"]
        put("Lamp.RearFog", M["red"], rp); rim("Lamp.RearFog", M["trim"], rp, 0.0, -0.025); put("Lamp.RearFog", M["reflector"], rp, -0.025); cut.append(rp)

    # wloty: wnęka 35 mm, w niej żebra
    for n, depth in (("grille", 0.035), ("lower_grille", 0.045)):
        put(f"Trim.{n}.{s}", M["dark"], R[n], -depth); rim(f"Trim.{n}.{s}", M["trim"], R[n], 0.0, -depth); cut.append(R[n])
    rim(f"Trim.grille_frame.{s}", M["chrome"], R["grille"], 0.004, -0.004)
    ring = R["grille"].difference(R["grille"].buffer(-0.0035))
    put(f"Trim.grille_frame.{s}", M["chrome"], ring, 0.004)
    fbz = R["fog_bezel"].difference(R["fog_lamp"])
    put(f"Trim.fog_bezel.{s}", M["trim"], fbz, -0.012); rim(f"Trim.fog_bezel.{s}", M["trim"], R["fog_bezel"], 0.0, -0.012); cut.append(R["fog_bezel"])
    put(f"Lamp.Fog.{s}", M["lens"], R["fog_lamp"], -0.014); put(f"Lamp.Fog.{s}", M["reflector"], R["fog_lamp"], lambda x, v: -0.06 + 0 * x)
    rim(f"Lamp.Fog.{s}", M["reflector"], R["fog_lamp"], -0.012, -0.06)

    put(f"Trim.rear_strip.{s}", M["trim"], R["rear_strip"], 0.004); rim(f"Trim.rear_strip.{s}", M["trim"], R["rear_strip"], 0.0, 0.004); cut.append(R["rear_strip"])
    for n in ("valance_front", "valance_rear"):
        put(f"Trim.{n}.{s}", M["trim"], R[n]); cut.append(R[n])
    put(f"Underbody.{s}", M["dark"], R["underbody"]); cut.append(R["underbody"])
    put(f"Trim.gaps.{s}", M["gap"], gaps, -0.006); cut.append(gaps)
    for n in ("arch_front", "arch_rear"):
        cut.append(R[n])
        details.arch_liner(sc, M, skin, clip(R[n]), side, f"Trim.{n}.{s}")

    paint = domain.difference(shapely.unary_union(cut))
    put("Body", M["paint"], paint)
    # listwy i klamka klapy: lakierowane, wystają
    for n, h in (("moulding_front", 0.003), ("moulding_rear", 0.003), ("gate_strip", 0.014)):
        put("Body", M["paint"], R[n], h); rim("Body", M["paint"], R[n], 0.0, h)


def build(path):
    body = Body()
    skin = Skin(body)
    sc = Scene()
    M = materials(sc)
    lm = landmarks()
    R = regions(skin, lm)
    for side in (1.0, -1.0):
        add_skin(sc, M, skin, R, side)
    details.wheels(sc, M)
    details.exterior(sc, M, skin, lm, R)
    details.plates(sc, M, skin, lm)
    details.interior(sc, M, skin, lm)
    sc.save(path)
    return sc


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "out/focus.glb")
