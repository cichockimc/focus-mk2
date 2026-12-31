"""Buduje model Forda Focusa II 5d po liftingu (2008-2011) i zapisuje GLB.

Użycie: python generator/build.py out/focus.glb
Kształt poszycia: generator/shape.json (dopasowany do zdjęć, tools/fit_joint.py).
Obrysy szyb, lamp, wlotów i linii podziału: reference/photo_features.json (obrysowane na zdjęciach
i przeniesione na poszycie, tools/photo_features.py).
Położenie klamek, znaczków, anteny, tablic: reference/reconstruction.json (triangulacja z kilku zdjęć).
"""
import json
import sys
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import Polygon, LineString, box

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from glb import Scene
from skin import Skin
from surface import Body, AXLE
import details

REF = HERE.parent / "reference"


def materials(sc):
    m = {}
    m["paint"] = sc.material("lakier", (0.160, 0.215, 0.265), 0.40, 0.36, clearcoat=1.0)
    m["glass"] = sc.material("szyba", (0.012, 0.018, 0.02), 0.0, 0.04, alpha=0.86, double=True)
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
    m["cabin"] = sc.material("wnętrze", (0.06, 0.06, 0.065), 0.0, 0.9, double=True)
    m["seat"] = sc.material("tapicerka", (0.10, 0.105, 0.115), 0.0, 0.95, double=True)
    m["dash"] = sc.material("deska", (0.055, 0.055, 0.06), 0.0, 0.7, double=True)
    m["plate"] = sc.material("tablica", (0.9, 0.9, 0.88), 0.0, 0.45)
    m["plateblue"] = sc.material("tablica pas UE", (0.0, 0.05, 0.45), 0.0, 0.45)
    m["ink"] = sc.material("tablica znaki", (0.01, 0.01, 0.01), 0.0, 0.5)
    m["mirror"] = sc.material("lustro", (0.75, 0.78, 0.8), 1.0, 0.03)
    return m


def landmarks():
    rep = json.loads((REF / "reconstruction.json").read_text())
    return {n: np.array(q["xyz"]) for n, q in rep["points"].items()}


def photo_features():
    d = json.loads((REF / "photo_features.json").read_text())
    polys = {n: Polygon(q["xv"]).buffer(0) for n, q in d["polygons"].items()}
    lines = {n: np.array(q["xv"]) for n, q in d.get("lines", {}).items()}
    return polys, lines, d["arches"]


def arch_polygon(body, xc, cy, radius, v0=2.05, v1=4.6):
    """Otwór nadkola: część poszycia wewnątrz okręgu (w rzucie z boku) wokół osi koła. Brzeg liczony dokładnie
    (przecięcie okręgu z poszyciem dla kolejnych v), żeby krawędź nadkola była gładka."""
    us = np.linspace(xc - 0.45, xc + 0.45, 901); vs = np.linspace(v0, v1, 420)
    U, V = np.meshgrid(us, vs, indexing="ij"); S = body.point(U, V)
    f = (S[..., 0] - xc) ** 2 + (S[..., 1] - cy) ** 2 - radius ** 2
    lo, hi = [], []
    for j, v in enumerate(vs):
        ins = np.where(f[:, j] < 0)[0]
        if len(ins) < 2:
            continue
        a, b = ins[0], ins[-1]
        ua = us[a] if a == 0 else us[a - 1] + (us[a] - us[a - 1]) * f[a - 1, j] / (f[a - 1, j] - f[a, j])
        ub = us[b] if b == len(us) - 1 else us[b] + (us[b + 1] - us[b]) * f[b, j] / (f[b, j] - f[b + 1, j])
        lo.append((ua, v)); hi.append((ub, v))
    if len(lo) < 3:
        return Polygon()
    return Polygon(lo + hi[::-1]).buffer(0)


def regions(skin, lm):
    """Obszary prawej połowy poszycia w parametrach (x, v). Zwraca słownik nazwa -> wielokąt."""
    body = skin.body
    PF, LN, ARCH = photo_features()
    XF, XR = body.u_max, body.u_min          # zakres parametru u (w czołach szerszy niż zakres x auta)
    dom = box(XR, 0.0, XF, 5.0)
    R = {}
    rnd = lambda p, r=0.012: p.buffer(-r).buffer(r)
    caps = [Polygon([(c.u_end, -0.3), (float(c.seam(0.0)), -0.3)] + [(float(c.seam(v)), float(v)) for v in np.linspace(0, 5, 101)] + [(float(c.seam(5.0)), 5.3), (c.u_end, 5.3)])
            for c in body.caps]
    R["caps"] = shapely.unary_union(caps) if caps else Polygon()

    # --- szyby boczne: pełne obrysy ze zdjęcia FR
    for n in ("glass_front_door", "glass_rear_door", "glass_quarter"):
        R[n] = PF[n]
    glasses = shapely.unary_union([R["glass_front_door"], R["glass_rear_door"], R["glass_quarter"]])
    # czarne ramki i słupki między szybami: otoczka trzech szyb poszerzona o ramkę
    R["dlo_frame"] = glasses.convex_hull.buffer(0.022).intersection(box(XR, 0.80, XF, 2.20)).difference(glasses)

    # --- szyba czołowa (BF) i podszybie
    R["windshield"] = PF["windshield"].intersection(dom)
    wb = R["windshield"].bounds
    cowl = shapely.affinity.translate(R["windshield"], 0.075, 0.0).difference(R["windshield"]).intersection(box(wb[2] - 0.30, 0, wb[2] + 0.08, 1.75))
    R["cowl"] = cowl.difference(R["windshield"].buffer(0.001))

    # --- tył: szyba (ER), spojler nad szybą, lampy (FR + ER)
    bl = PF["backlight"].intersection(dom)
    x_te = float(body.shape["spoiler"]["x_tip"])                 # krawędź spływu spojlera w osi (generator/shape.json)
    blb = bl.bounds
    zmax_v = lambda x: 0.92
    under = box(blb[0], 0.0, x_te + 0.11, 0.86)                    # szyba pod spojlerem, do zawiasów klapy
    R["backlight"] = rnd(shapely.unary_union([bl, under.intersection(box(blb[0], 0, x_te + 0.11, blb[3]))]).intersection(dom), 0.006)
    R["spoiler"] = box(x_te, 0.0, x_te + 0.12, 0.93)               # pas szyby schowany pod spojlerem (bryła spojlera: details.spoiler)
    R["x_te"] = x_te
    # lampa: suma obrysów z ujęcia bocznego (FR) i tylnego (ER); domknięcie i otwarcie usuwa strzępy po niedokładnym nałożeniu
    lamp = shapely.unary_union([PF[n] for n in ("taillamp", "taillamp_rear_face") if n in PF]).buffer(0.012).buffer(-0.024).buffer(0.012)
    if lamp.geom_type == "MultiPolygon":
        lamp = max(lamp.geoms, key=lambda g: g.area)
    R["taillamp"] = lamp.intersection(dom)          # lampa ma pierwszeństwo przed szybą: jej obrys pochodzi z dwóch zdjęć (FR, ER)
    if R["taillamp"].geom_type == "MultiPolygon":
        R["taillamp"] = max(R["taillamp"].geoms, key=lambda g: g.area)
    R["taillamp_clear"] = PF["taillamp_clear"].intersection(R["taillamp"].buffer(-0.004))
    R["backlight"] = R["backlight"].difference(R["taillamp"].buffer(0.003))

    # --- klapa: wnęka tablicy, listwa nad wnęką
    R["plate_recess"] = PF["plate_recess"].intersection(dom)
    R["plate_plane"] = (tuple(lm["plate_r_top_R"][:2]), tuple(lm["plate_r_bot_R"][:2]))     # (x, y) górnej i dolnej krawędzi tablicy
    R["gate_bar"] = PF["gate_handle_bar"].intersection(dom).difference(R["plate_recess"])

    # --- przód: reflektor, wloty, listwa, halogeny (BF)
    R["headlamp"] = PF["headlamp"].intersection(dom)
    R["grille"] = PF["grille"].intersection(dom)
    R["chrome_strip"] = PF["chrome_strip"].intersection(dom).difference(R["grille"])
    R["lower_grille"] = PF["lower_grille"].intersection(dom).difference(R["grille"].buffer(0.002))
    R["fog_bezel"] = PF["fog_bezel"].intersection(dom)
    R["fog_lamp"] = PF["fog_lamp"].intersection(R["fog_bezel"])
    for n in ("headlamp", "fog_bezel"):
        R[n] = R[n].difference(R["lower_grille"]).difference(R["grille"])

    # --- zderzak tylny: lampy w zderzaku, czarna dolna część
    R["rear_fog"] = PF["rear_fog"].intersection(dom)
    R["fuel_flap"] = PF["fuel_flap"].intersection(dom)

    # --- nadkola: łuk dobrany na zdjęciach (reference/outlines.json)
    for name, xc, key in (("arch_front", AXLE, "front"), ("arch_rear", -AXLE, "rear")):
        a = ARCH[key]
        R[name] = arch_polygon(body, xc, a["center_y_m"], a["radius_m"])
    arches = shapely.unary_union([R["arch_front"], R["arch_rear"]])
    # czarna wstawka u dołu zderzaka tylnego: tylko środek, między lampami (jak na egzemplarzu A)
    # dolna wstawka zderzaka: obrys ze zdjęcia tyłu (widok GR)
    R["valance_rear"] = PF["rear_insert"].intersection(dom).intersection(R["caps"]).difference(R["rear_fog"].buffer(0.004))
    # Pod dolną krawędzią czoła tabele opisują prawie poziomy spód zderzaka, który wystawałby spod czoła jak taca.
    # Ten pas jest wycinany; zamyka go płaski spód poprowadzony od dolnej krawędzi czoła (add_skin).
    trays = []
    for c in body.caps:
        vv = np.linspace(2.5, 5.0, 251); us = c.seam(vv)
        m = np.abs(us - c.plane) > 0.004
        if m.any():
            va = vv[m][0]; vq = vv[vv >= va]; uq = c.seam(vq)
            trays.append(Polygon([(float(u), float(v)) for u, v in zip(uq, vq)] + [(float(uq[-1]), 5.3), (c.plane, 5.3), (c.plane, float(va))]).buffer(0))
    R["trays"] = shapely.unary_union(trays) if trays else Polygon()
    R["underbody"] = box(XR, 4.0, XF, 5.2).difference(arches).difference(R["lower_grille"]).difference(R["caps"]).difference(R["trays"])     # w czołach (u, v) to siatka biegunowa

    # --- szczeliny (linie podziału blach)
    strips = []
    for n in ("door_front_edge", "door_b_gap", "door_rear_edge", "door_bottom"):
        strips.append(skin.strip(LN[n], 0.005))
    # szczelina klapy: boki i dół obrysu ze zdjęcia. Obrys jest zamknięty wzdłuż osi auta i (umownie) wzdłuż dołu szyby;
    # te dwa odcinki nie są szczeliną. Ciąg punktów jest dzielony tam, gdzie kolejne punkty leżą daleko od siebie.
    go = PF["gate_outline"].intersection(dom)
    ring = np.asarray(shapely.segmentize(go.exterior, 0.02).coords)[:-1]
    S3 = body.point(ring[:, 0], np.clip(ring[:, 1], 0, 5))
    keep = (S3[:, 2] > 0.012) & (S3[:, 1] < 1.02)
    k0 = int(np.argmin(keep)) if not keep.all() else 0           # zacznij od punktu odrzuconego, żeby ciągi nie zawijały się przez początek
    order = np.roll(np.arange(len(ring)), -k0)
    piece = []
    for k in list(order) + [None]:
        if k is not None and keep[k] and (not piece or np.linalg.norm(S3[k] - S3[piece[-1]]) < 0.08):
            piece.append(k)
            continue
        if len(piece) > 3:
            strips.append(skin.strip(ring[piece], 0.005))
        piece = [k] if (k is not None and keep[k]) else []
    fl = R["fuel_flap"]
    strips.append(fl.difference(fl.buffer(-0.004)))
    # maska: krawędź boczna od podszybia do reflektora
    hb = R["headlamp"].bounds
    hl_top = min(np.asarray(R["headlamp"].exterior.coords), key=lambda p: p[1])
    strips.append(skin.strip([(wb[2] + 0.02, 1.02), (1.35, 0.99), (hl_top[0], hl_top[1])], 0.005))
    R["gaps"] = shapely.unary_union([s for s in strips if not s.is_empty]).intersection(dom)
    R["tow_cover_gap"] = PF["tow_cover"].intersection(dom)
    # czujniki parkowania: położenie z egzemplarza D (reference/aux_points.json), po dwa na stronę
    R["sensor_ring"] = Polygon(); R["sensor_cap"] = Polygon()
    aux = REF / "aux_points.json"
    if aux.exists():
        pts = json.loads(aux.read_text())["points"]
        rings, caps_ = [], []
        for names in (("parking_sensor_outer_L",), ("parking_sensor_inner_L", "parking_sensor_inner_R")):
            xyz = np.array([pts[n]["xyz"] for n in names if n in pts])
            if len(xyz):
                u, v = skin.locate_yz(float(xyz[:, 1].mean()), float(np.abs(xyz[:, 2]).mean()), False)
                rings.append(skin.disc(u, v, 0.0105).difference(skin.disc(u, v, 0.0085))); caps_.append(skin.disc(u, v, 0.0085))
        if rings:
            R["sensor_ring"] = shapely.unary_union(rings).intersection(dom); R["sensor_cap"] = shapely.unary_union(caps_).intersection(dom)
    return R


def add_skin(sc, M, skin, R, side):
    s = "R" if side > 0 else "L"
    body = skin.body
    mesh, wall = skin.mesh, skin.wall
    domain = box(body.u_min, 0.0, body.u_max, 5.0)
    clip = lambda p: p.intersection(domain)

    def put(node, mat, poly, offset=0.0):
        P, N, T = mesh(clip(poly), side, offset)
        sc.add(node, mat, P, N, T)

    def rim(node, mat, poly, d0, d1):
        P, N, T = wall(clip(poly), side, d0, d1)
        sc.add(node, mat, P, N, T)

    cut = []
    x_te = R["x_te"]

    # szyby: tafla cofnięta, wąska ścianka uszczelki
    for n in ("windshield", "glass_front_door", "glass_rear_door", "glass_quarter"):
        put(f"Glass.{n}.{s}", M["glass"], R[n], -0.005); rim(f"Trim.seal.{s}", M["trim"], R[n], 0.0, -0.006); cut.append(R[n])
    # szyba tylna schodzi pod spojler: im bliżej dachu, tym głębiej pod poszyciem
    deep = lambda x, v: -0.006 - 0.30 * np.clip(x - (x_te - 0.02), 0.0, 0.14)
    put(f"Glass.backlight.{s}", M["glass"], R["backlight"], deep); rim(f"Trim.seal.{s}", M["trim"], R["backlight"].difference(R["spoiler"]), 0.0, -0.007)
    cut.append(R["backlight"])
    # czarny pas (sitodruk) wzdłuż brzegu szyby tylnej i czołowej: na tafli, od strony wnętrza
    for n, width, off in (("backlight", 0.045, deep), ("windshield", 0.030, -0.005)):
        frit = R[n].difference(R[n].buffer(-width))
        o2 = (lambda x, v, f=off: f(x, v) - 0.0008) if callable(off) else off - 0.0008
        put(f"Trim.frit.{s}", M["dark"], frit, o2)
    for n in ("dlo_frame", "cowl"):
        put(f"Trim.{n}.{s}", M["trim"], R[n], -0.001); cut.append(R[n])


    # reflektor: klosz równo z poszyciem, za nim misa odbłyśnika z dwiema wnękami i kierunkowskaz przy kracie
    hp = R["headlamp"]
    put(f"Lamp.Head.{s}", M["lens"], hp); rim(f"Lamp.Head.{s}", M["trim"], hp, 0.0, -0.06); cut.append(hp)
    c = np.array(hp.centroid.coords[0]); hb = hp.bounds
    bowl = lambda x, v: -0.05 - 0.05 * np.exp(-(((x - c[0] - 0.10) / 0.07) ** 2 + ((v - c[1] + 0.10) / 0.25) ** 2)) \
                              - 0.05 * np.exp(-(((x - c[0] + 0.06) / 0.07) ** 2 + ((v - c[1] - 0.10) / 0.25) ** 2))
    put(f"Lamp.Head.{s}", M["reflector"], hp, bowl)
    ind = hp.intersection(box(hb[2] - 0.14, hb[1], hb[2], c[1] + 0.25)).buffer(-0.012)
    if not ind.is_empty:
        put(f"Lamp.Head.{s}", M["amber"], ind, -0.03)

    # lampa tylna: czerwony klosz, bezbarwna wstawka, odbłyśnik w głębi
    tp, tc = R["taillamp"], R["taillamp_clear"]
    put(f"Lamp.Tail.{s}", M["red"], tp.difference(tc)); put(f"Lamp.Tail.{s}", M["lens"], tc)
    rim(f"Lamp.Tail.{s}", M["trim"], tp, 0.0, -0.03); put(f"Lamp.Tail.{s}", M["reflector"], tp, -0.03); cut.append(tp)

    # lampy w zderzaku: lewa przeciwmgielna (czerwona), prawa cofania (bezbarwny środek w czerwonej ramce)
    rp = R["rear_fog"]
    if side < 0:
        put("Lamp.RearFog", M["red"], rp)
    else:
        inner = rp.buffer(-0.012)
        put("Lamp.Reverse", M["red"], rp.difference(inner)); put("Lamp.Reverse", M["lens"], inner)
    node = "Lamp.RearFog" if side < 0 else "Lamp.Reverse"
    rim(node, M["trim"], rp, 0.0, -0.025); put(node, M["reflector"], rp, -0.025); cut.append(rp)

    # wloty: wnęka, w niej żebra (details.grilles)
    for n, depth in (("grille", 0.04), ("lower_grille", 0.05)):
        put(f"Trim.{n}.{s}", M["dark"], R[n], -depth); rim(f"Trim.{n}.{s}", M["trim"], R[n], 0.0, -depth); cut.append(R[n])
    put(f"Trim.chrome_strip.{s}", M["chrome"], R["chrome_strip"], 0.006); rim(f"Trim.chrome_strip.{s}", M["chrome"], R["chrome_strip"], 0.0, 0.006)
    cut.append(R["chrome_strip"])
    fbz = R["fog_bezel"].difference(R["fog_lamp"])
    put(f"Trim.fog_bezel.{s}", M["trim"], fbz, -0.012); rim(f"Trim.fog_bezel.{s}", M["trim"], R["fog_bezel"], 0.0, -0.012); cut.append(R["fog_bezel"])
    put(f"Lamp.Fog.{s}", M["lens"], R["fog_lamp"], -0.014); put(f"Lamp.Fog.{s}", M["reflector"], R["fog_lamp"], lambda x, v: -0.06 + 0 * x)
    rim(f"Lamp.Fog.{s}", M["chrome"], R["fog_lamp"], -0.010, -0.06)

    # klapa: wnęka tablicy (lakierowana, cofnięta), listwa nad wnęką (wystaje)
    pr = R["plate_recess"]
    (xt, yt), (xb, yb) = R["plate_plane"]

    def recess(x, v):
        # dno wnęki jest płaszczyzną równoległą do tablicy (położenie tablicy zmierzone na zdjęciach), 10 mm przed jej licem
        S = body.point(x, v, side); N = body.normal(x, v, side)
        floor = xb + (S[..., 1] - yb) * (xt - xb) / (yt - yb) + 0.010
        return np.minimum((floor - S[..., 0]) / np.minimum(N[..., 0], -0.3), -0.003)

    put("Body", M["paint"], pr, recess); rim("Body", M["paint"], pr, 0.0, recess); cut.append(pr)
    bar = R["gate_bar"]                      # listwa z uchwytem nad wnęką: wystaje z klapy (obrys ze zdjęcia)
    put("Body", M["paint"], bar.buffer(-0.003), 0.008); rim("Body", M["paint"], bar.buffer(-0.003), 0.0, 0.008)
    bar_line = bar.difference(bar.buffer(-0.003))            # cień pod krawędzią listwy
    put(f"Trim.gaps.{s}", M["gap"], bar_line, -0.002); cut.append(bar)

    put(f"Trim.valance_rear.{s}", M["trim"], R["valance_rear"]); cut.append(R["valance_rear"])
    cut.append(R["trays"])
    if not R["sensor_ring"].is_empty:      # czujniki parkowania: krążek w kolorze nadwozia w ciemnym pierścieniu
        put("Detail.sensors", M["gap"], R["sensor_ring"], -0.0012); put("Detail.sensors", M["paint"], R["sensor_cap"], -0.0004)
        cut.append(R["sensor_ring"]); cut.append(R["sensor_cap"])
    for c in body.caps:                      # płaski spód od dolnej krawędzi czoła do przekroju szwu
        vv = np.linspace(2.5, 5.0, 126); us = c.seam(vv); m = np.abs(us - c.plane) > 0.004
        if m.sum() > 2:
            A = body.point(us[m], vv[m], side); B = A.copy(); B[:, 0] = c.plane
            n = len(A); P = np.vstack([A, B]); k = np.arange(n - 1)
            T = np.concatenate([np.stack([k, k + 1, k + n], 1), np.stack([k + 1, k + n + 1, k + n], 1)])
            Nn = np.tile([0.0, -1.0, 0.0], (2 * n, 1))
            sc.add(f"Underbody.{s}", M["dark"], P, Nn, T)
    put(f"Underbody.{s}", M["dark"], R["underbody"]); cut.append(R["underbody"])
    gaps = R["gaps"] if side > 0 else R["gaps"].difference(R["fuel_flap"].buffer(0.003))
    if side > 0:
        tc_ = R["tow_cover_gap"]
        gaps = shapely.unary_union([gaps, tc_.difference(tc_.buffer(-0.002))])
    put(f"Trim.gaps.{s}", M["gap"], gaps, -0.003); rim(f"Trim.gaps.{s}", M["gap"], gaps, 0.0, -0.003); cut.append(gaps)
    for n in ("arch_front", "arch_rear"):
        cut.append(R[n])
        details.arch_liner(sc, M, skin, clip(R[n]), side, f"Trim.{n}.{s}")

    paint = domain.difference(shapely.unary_union([c_ for c_ in cut if not c_.is_empty]))
    put("Body", M["paint"], paint)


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
    details.spoiler(sc, M, skin)
    details.plates(sc, M, skin, lm, R)
    details.interior(sc, M, skin, lm, R)
    sc.save(path)
    return sc


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "out/focus.glb")
