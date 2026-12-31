"""Części dokładane do poszycia: koła, lusterka, klamki, wycieraczki, znaczki, tablice, wnętrze."""
import mapbox_earcut as earcut
import json

from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import Polygon

from glb import revolve, vertex_normals, orient_outward

AXLE_X, AXLE_Y = 1.320, 0.300           # oś nad jezdnią: promień obciążonej opony 205/55 R16
TRACK_F, TRACK_R = 1.535, 1.531
# Opony 205/55 R16. Rozmiar z pomiaru: kołpak wzorca ma na zdjęciu 445,5 ± 3 mm (reference/wheel_size.json),
# kołnierz obręczy 16" ma około 441 mm, a 15" około 416 mm.
TYRE_OD, TYRE_W, RIM_D = 0.632, 0.205, 0.4064
COVER_R = 0.2205
PLATE_TEXT = json.loads((Path(__file__).resolve().parent.parent / "reference" / "variant.json").read_text())["plate_text"]     # tablice ustalone z użytkownikiem


# ---------- bryły pomocnicze
def flat(P, T):
    """Rozdziela wierzchołki, żeby ścianki były płaskie."""
    P = np.asarray(P, float); T = np.asarray(T, int)
    Q = P[T].reshape(-1, 3)
    n = np.cross(Q[1::3] - Q[0::3], Q[2::3] - Q[0::3])
    return Q, np.repeat(n, 3, 0), np.arange(len(Q)).reshape(-1, 3)


def rot_z(deg):
    a = np.radians(deg); c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])


def rot_y(deg):
    a = np.radians(deg); c, s = np.cos(a), np.sin(a)
    return np.array([[c, 0, s], [0, 1.0, 0], [-s, 0, c]])


def cuboid(center, size, R=None):
    h = np.array(size, float) / 2
    c = np.array([[sx, sy, sz] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)], float) * h
    if R is not None:
        c = c @ np.asarray(R).T
    P = c + np.array(center, float)
    T = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]
    return flat(P, T)


def ellipsoid(center, radii, n=18, R=None):
    th = np.linspace(0, np.pi, n); ph = np.linspace(0, 2 * np.pi, 2 * n, endpoint=False)
    TH, PH = np.meshgrid(th, ph, indexing="ij")
    U = np.stack([np.sin(TH) * np.cos(PH), np.cos(TH), np.sin(TH) * np.sin(PH)], -1).reshape(-1, 3)
    P = U * np.array(radii, float)
    Nn = U / np.array(radii, float)
    if R is not None:
        P = P @ np.asarray(R).T; Nn = Nn @ np.asarray(R).T
    m = 2 * n
    T = []
    for i in range(n - 1):
        for j in range(m):
            a, b, c, d = i * m + j, i * m + (j + 1) % m, (i + 1) * m + j, (i + 1) * m + (j + 1) % m
            T += [(a, b, c), (b, d, c)]
    return P + np.array(center, float), Nn, np.array(T)


def tube(points, radius, n=8, closed=False):
    pts = np.asarray(points, float)
    m = len(pts)
    P, T = [], []
    up = np.array([0, 1.0, 0])
    for k in range(m):
        a = pts[(k - 1) % m] if (closed or k > 0) else pts[k]
        b = pts[(k + 1) % m] if (closed or k < m - 1) else pts[k]
        t = b - a; t /= max(np.linalg.norm(t), 1e-9)
        u = np.cross(t, up)
        if np.linalg.norm(u) < 1e-6:
            u = np.cross(t, [1.0, 0, 0])
        u /= np.linalg.norm(u); w = np.cross(t, u)
        ang = np.linspace(0, 2 * np.pi, n, endpoint=False)
        P.append(pts[k] + radius * (np.cos(ang)[:, None] * u + np.sin(ang)[:, None] * w))
    P = np.vstack(P)
    last = m if closed else m - 1
    for k in range(last):
        l = (k + 1) % m
        for j in range(n):
            j2 = (j + 1) % n
            T += [(k * n + j, l * n + j, k * n + j2), (l * n + j, l * n + j2, k * n + j2)]
    T = np.array(T)
    c = pts.mean(0)
    Nn = P - np.repeat(pts, n, 0)
    return P, Nn, T


def extrude(poly, origin, u, v, w, depth):
    """Wyciąga płaski wielokąt (shapely, współrzędne w m) w układzie origin + a*u + b*v, grubość wzdłuż w."""
    Ps, Ts = [], []
    n = 0
    origin, u, v, w = (np.asarray(a, float) for a in (origin, u, v, w))
    for pg in (poly.geoms if hasattr(poly, "geoms") else [poly]):
        if pg.is_empty or pg.geom_type != "Polygon":
            continue
        rings = [np.asarray(pg.exterior.coords)[:-1]] + [np.asarray(r.coords)[:-1] for r in pg.interiors]
        pts = np.vstack(rings)
        ends = np.cumsum([len(r) for r in rings]).astype(np.uint32)
        idx = earcut.triangulate_float64(pts, ends).reshape(-1, 3)
        top = origin + pts[:, :1] * u + pts[:, 1:2] * v + depth * w
        bot = origin + pts[:, :1] * u + pts[:, 1:2] * v
        Ps += [top, bot]
        Ts += [idx + n]
        m = len(pts); start = 0
        for e in ends:
            k = np.arange(start, e); l = np.roll(k, -1)
            Ts += [np.stack([n + k, n + l, n + m + k], 1), np.stack([n + l, n + m + l, n + m + k], 1)]
            start = e
        n += 2 * m
    if not Ps:
        return np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 3), int)
    P = np.vstack(Ps); T = np.vstack(Ts)
    P, Nn, T = flat(P, T)
    # orientacja na zewnątrz względem środka bryły
    c = P.mean(0)
    f = ((P[T].mean(1) - c) * Nn[T[:, 0]]).sum(1) < 0
    T = np.where(f[:, None], T[:, ::-1], T); Nn[T[f].ravel()] *= -1
    return P, Nn, T


def add(sc, node, mat, mesh, mirror=False):
    P, Nn, T = mesh
    if mirror:
        P = P * [1, 1, -1]; Nn = Nn * [1, 1, -1]; T = T[:, ::-1]
    sc.add(node, mat, P, Nn, T)


# ---------- nadkola
def arch_liner(sc, M, skin, poly, side, node):
    if poly.is_empty:
        return
    pg = max(poly.geoms, key=lambda g: g.area) if hasattr(poly, "geoms") else poly
    c = np.asarray(shapely.segmentize(pg.exterior, 0.03).coords)[:-1]
    S = skin.body.point(c[:, 0], c[:, 1], side)
    inner = S.copy(); inner[:, 2] = side * 0.47
    m = len(S)
    P = np.vstack([S, inner])
    T = np.array([(k, (k + 1) % m, m + k) for k in range(m)] + [((k + 1) % m, m + (k + 1) % m, m + k) for k in range(m)])
    sc.add(node, M["dark"], P, vertex_normals(P, T), T)
    idx = earcut.triangulate_float64(inner[:, :2].copy(), np.array([m], np.uint32)).reshape(-1, 3)
    n = np.zeros_like(inner); n[:, 2] = side
    sc.add(node, M["dark"], inner, n, idx)


# ---------- koła
def cover(center, s):
    """Kołpak 16" wzorca: pięć szerokich ramion, między nimi pięć dużych okien, pośrodku piasta z pięcioma nakrętkami."""
    nr, nt = 18, 180
    r = np.linspace(0.030, COVER_R, nr); th = np.linspace(0, 2 * np.pi, nt + 1)
    RR, TT = np.meshgrid(r, th, indexing="ij")
    face = 0.098 + 0.014 * (RR / COVER_R) ** 2 - 0.010 * np.exp(-((RR - 0.070) / 0.03) ** 2)
    d_win = np.abs((np.degrees(TT) - 90 + 36) % 72 - 36)      # odległość kątowa od osi okna (okna między ramionami)
    half = 15.0 + 7.0 * (RR - 0.085) / 0.11                  # okno poszerza się ku obrzeżu
    win = (d_win < half) & (RR > 0.086) & (RR < 0.196)
    out = {"cover": [[], []], "dark": [[], []]}
    for i in range(nr - 1):
        for j in range(nt):
            cm = win[i, j] and win[i + 1, j] and win[i, j + 1] and win[i + 1, j + 1]
            key = "dark" if cm else "cover"
            q = []
            for (a, b) in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                z = face[a, b] - (0.022 if cm else 0.0)
                q.append([center[0] + RR[a, b] * np.cos(TT[a, b]), center[1] + RR[a, b] * np.sin(TT[a, b]), center[2] + s * z])
            P, T = out[key]
            k = len(P); P += q
            T += [(k, k + 1, k + 2), (k, k + 2, k + 3)] if s > 0 else [(k, k + 2, k + 1), (k, k + 3, k + 2)]
    return {k: (np.array(P), np.tile([0, 0, s], (len(P), 1)).astype(float), np.array(T)) for k, (P, T) in out.items()}


def wheels(sc, M):
    r, w, rr = TYRE_OD / 2, TYRE_W / 2, RIM_D / 2
    prof = [(rr, -w * 0.80), (r - 0.05, -w), (r - 0.014, -w * 0.95), (r - 0.002, -w * 0.78), (r, -w * 0.4), (r, w * 0.4),
            (r - 0.002, w * 0.78), (r - 0.014, w * 0.95), (r - 0.05, w), (rr, w * 0.80)]
    for name, x, z in (("Wheel.Front.R", AXLE_X, TRACK_F / 2), ("Wheel.Front.L", AXLE_X, -TRACK_F / 2),
                       ("Wheel.Rear.R", -AXLE_X, TRACK_R / 2), ("Wheel.Rear.L", -AXLE_X, -TRACK_R / 2)):
        c = np.array([x, AXLE_Y, z]); s = 1.0 if z > 0 else -1.0
        P, T = revolve(prof, 72, c, flatten_y=0.0)
        T = orient_outward(P, T, c)
        sc.add(name, M["tyre"], P, vertex_normals(P, T), T)      # węzeł Wheel.* to sama opona: jej środek wyznacza rozstaw kół i osi
        name = name.replace("Wheel.", "Rim.")
        barrel = [(rr + 0.004, -0.085), (rr + 0.004, 0.09), (rr - 0.01, 0.09), (rr - 0.01, -0.085)]
        P, T = revolve(barrel, 48, c)
        sc.add(name, M["dark"], P, vertex_normals(P, T), T)
        back = [(0.0, s * 0.04), (rr, s * 0.04), (rr, s * 0.03), (0.0, s * 0.03)]
        P, T = revolve(back, 40, c)
        sc.add(name, M["dark"], P, vertex_normals(P, T), T)
        parts = cover(c, s)
        sc.add(name, M["cover"], *parts["cover"]); sc.add(name, M["dark"], *parts["dark"])
        cap = [(0.0, s * 0.104), (0.026, s * 0.104), (0.032, s * 0.098), (0.032, s * 0.090), (0.0, s * 0.090)]
        P, T = revolve(cap, 32, c); T = orient_outward(P, T, c + [0, 0, s * 0.097])
        sc.add(name, M["cover"], P, vertex_normals(P, T), T)
        for k in range(5):                                   # atrapy nakrętek wokół piasty
            a = np.radians(90 + 72 * k)
            cn = c + [0.050 * np.cos(a), 0.050 * np.sin(a), 0.0]
            nut = [(0.0, s * 0.106), (0.009, s * 0.106), (0.011, s * 0.096), (0.0, s * 0.096)]
            P, T = revolve(nut, 10, cn); T = orient_outward(P, T, cn + [0, 0, s * 0.10])
            sc.add(name, M["cover"], P, vertex_normals(P, T), T)


# ---------- nadwozie: części dokładane
def oval(w, h, n=40):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return Polygon(np.stack([w / 2 * np.cos(a), h / 2 * np.sin(a)], 1))


def ribbon(points, width_dir, width):
    pts = np.asarray(points, float); wd = np.asarray(width_dir, float) * width / 2
    P = np.vstack([pts + wd, pts - wd]); m = len(pts)
    T = [(k, k + 1, m + k) for k in range(m - 1)] + [(k + 1, m + k + 1, m + k) for k in range(m - 1)]
    T = np.array(T)
    return P, vertex_normals(P, T), T


def yz_polygon(skin, poly, n=160):
    """Obrys obszaru (x, v) w widoku z przodu/tyłu: wielokąt (z, y) obu połówek auta."""
    c = np.asarray(shapely.segmentize(poly.exterior, 0.01).coords)
    S = skin.body.point(c[:, 0], np.clip(c[:, 1], 0, 5))
    half = Polygon(np.stack([np.maximum(S[:, 2], 0.0), S[:, 1]], 1)).buffer(0)
    return shapely.unary_union([half, shapely.affinity.scale(half, -1, 1, origin=(0, 0))]).buffer(0.001)


def exterior(sc, M, skin, lm, R):
    body = skin.body
    A_ = lambda v: np.array(v, float)
    surf = lambda x, v, side=1.0, off=0.0: body.point(A_(x), A_(v), side) + off * body.normal(A_(x), A_(v), side)
    gf = R["glass_front_door"]; gb = gf.bounds
    # przedni dolny narożnik szyby drzwi przednich: tam stoi lusterko
    corner = max(np.asarray(gf.exterior.coords), key=lambda p: p[0] + 0.3 * p[1])
    cp = body.point(A_(corner[0]), A_(corner[1]))
    for s, tag in ((1.0, "R"), (-1.0, "L")):
        mir = s < 0
        # lusterko: szerokość z lusterkami 1995 mm wg ADAC, stąd skrajny punkt z = 0,9975
        c = np.array([cp[0] - 0.02, cp[1] + 0.075, 0.9975 - 0.105])
        add(sc, f"Mirror.{tag}", M["paint"], ellipsoid(c, (0.085, 0.065, 0.105)), mir)
        add(sc, f"Mirror.{tag}", M["trim"], cuboid(c + [0.02, -0.062, -0.085], (0.10, 0.03, 0.10)), mir)
        foot = np.array([cp[0] - 0.035, cp[1] + 0.02, cp[2] + 0.005])          # stopa lusterka w narożniku szyby
        add(sc, f"Mirror.{tag}", M["trim"], tube([foot, c + [0.0, -0.045, -0.07]], 0.022), mir)
        add(sc, f"Mirror.{tag}", M["mirror"], extrude(oval(0.18, 0.10), c + [-0.078, 0, 0.0], (0, 0, 1), (0, 1, 0), (-1, 0, 0), 0.004), mir)
        # kierunkowskaz w obudowie lusterka (pasek od czoła ku zewnętrznej krawędzi)
        pts = [c + [0.082 * np.cos(a), -0.022, 0.100 * np.sin(a)] for a in np.radians(np.linspace(8, 78, 8))]
        add(sc, f"Mirror.{tag}", M["amber"], tube(pts, 0.009), mir)
        # klamki w kolorze nadwozia
        for n in ("handle_front_R", "handle_rear_R"):
            h = lm[n] * [1, 1, 1]
            x, v = skin.locate(h); base = body.point(A_(x), A_(v))
            h = np.array([h[0], h[1], base[2] + 0.022])
            add(sc, f"Detail.handle.{tag}", M["paint"], ellipsoid(h + [0, 0, -0.004], (0.075, 0.016, 0.012)), mir)
            for dx in (-0.055, 0.055):
                add(sc, f"Detail.handle.{tag}", M["paint"], cuboid(h + [dx, 0, -0.016], (0.024, 0.022, 0.024)), mir)
            add(sc, f"Detail.handle.{tag}", M["dark"], ellipsoid(h + [0, -0.012, -0.024], (0.065, 0.03, 0.008)), mir)
    # antena dachowa
    a0 = lm["antenna"].copy()
    x, v = skin.locate(a0); a0 = body.point(A_(x), A_(v)); a0[2] = 0.0
    add(sc, "Detail.antenna", M["trim"], tube([a0, a0 + [-0.11, 0.17, 0]], 0.0035))
    add(sc, "Detail.antenna", M["trim"], ellipsoid(a0 + [0, 0.006, 0], (0.035, 0.012, 0.02)))
    # dysze spryskiwaczy na masce
    if "washer_R" in lm:
        for sgn in (1.0, -1.0):
            x, v = skin.locate(lm["washer_R"])
            add(sc, "Detail.washers", M["trim"], ellipsoid(surf(x, v, sgn, 0.002), (0.018, 0.006, 0.011)))
    # wycieraczki przednie: ramię i pióro tuż nad szybą przy podszybiu
    wb = R["windshield"].bounds
    for z0, z1 in ((-0.62, -0.04), (0.02, 0.60)):
        pts = []
        for z in np.linspace(z0, z1, 14):
            t = min(abs(z) / 0.74, 1.0)
            x, v = wb[2] - 0.035 - 0.13 * t ** 2, t * 1.25
            pts.append(surf(x, v, 1.0 if z >= 0 else -1.0, 0.018))
        add(sc, "Detail.wipers", M["trim"], tube(pts, 0.0065))
        add(sc, "Detail.wipers", M["trim"], tube([pts[0] + [0.06, -0.012, 0], pts[6] + [0.012, 0.006, 0]], 0.008))
    # wycieraczka tylna: oś nad dolną krawędzią szyby, pióro w prawo
    bb = R["backlight"].bounds
    pts = [surf(bb[0] + 0.035 + 0.012 * t, abs(z) / 0.62 * 0.9, 1.0 if z >= 0 else -1.0, 0.02) for t, z in zip(np.linspace(0, 1, 8), np.linspace(-0.04, 0.30, 8))]
    add(sc, "Detail.wipers", M["trim"], tube(pts, 0.007))
    add(sc, "Detail.wipers", M["trim"], ellipsoid(pts[0], (0.035, 0.022, 0.03)))
    # znaczki Forda
    for name, front, lift in (("badge_front", True, 0.0), ("badge_rear", False, 0.0)):
        p = lm[name]
        x, v = skin.locate_yz(p[1], 0.0, front)
        base = surf(x, v)
        nrm = body.normal(A_(x), A_(v))
        upv = np.cross([0, 0, 1.0], nrm); upv /= np.linalg.norm(upv)
        if upv[1] < 0:
            upv = -upv
        add(sc, "Detail.badges", M["chrome"], extrude(oval(0.125, 0.052), base - nrm * 0.004, (0, 0, 1), upv, nrm, 0.010))
        add(sc, "Detail.badges", M["capblue"], extrude(oval(0.112, 0.041), base - nrm * 0.004, (0, 0, 1), upv, nrm, 0.012))
    # napis FOCUS na klapie (lewa strona)
    if "focus_script" in lm:
        p = lm["focus_script"]
        x, v = skin.locate_yz(p[1], abs(p[2]), False)
        base = surf(x, v, -1.0); nrm = body.normal(A_(x), A_(v), -1.0)
        upv = np.cross(nrm, [0, 0, 1.0]); upv /= np.linalg.norm(upv)
        if upv[1] < 0:
            upv = -upv
        right = np.cross(upv, nrm)
        txt, tw = text_polygons("FOCUS", 0.022)
        add(sc, "Detail.badges", M["chrome"], extrude(shapely.affinity.translate(txt, -tw / 2, -0.011), base, right, upv, nrm, 0.003))
    # żebra wlotów: wstęgi w głębi wnęk
    from shapely.geometry import LineString

    def bars(region, ys, zs, depth, width, node, front=True):
        gp = yz_polygon(skin, region).buffer(-0.004)
        if gp.is_empty:
            return
        zmax = gp.bounds[2]
        lines = [LineString([(-zmax - 0.02, y), (zmax + 0.02, y)]) for y in ys] + [LineString([(z, gp.bounds[1] - 0.02), (z, gp.bounds[3] + 0.02)]) for z in zs]
        for ln0 in lines:
            seg = ln0.intersection(gp)
            for ln in (seg.geoms if hasattr(seg, "geoms") else [seg]):
                if ln.is_empty or ln.geom_type != "LineString" or ln.length < 0.012:
                    continue
                c = np.asarray(shapely.segmentize(ln, 0.02).coords)
                pts = [surf(*skin.locate_yz(y, z, front), 1.0 if z >= 0 else -1.0, -depth) for z, y in c]
                d = c[-1] - c[0]; d /= np.linalg.norm(d)
                add(sc, node, M["trim"], ribbon(pts, (0, 1, 0) if abs(d[0]) > abs(d[1]) else (0, 0, 1), width))

    g = yz_polygon(skin, R["grille"]).bounds
    bars(R["grille"], np.linspace(g[1] + 0.018, g[3] - 0.012, 3), np.arange(-0.30, 0.31, 0.10), 0.022, 0.010, "Trim.grille_bars")
    g = yz_polygon(skin, R["lower_grille"]).bounds
    bars(R["lower_grille"], np.linspace(g[1] + 0.03, g[3] - 0.03, 5), np.arange(-0.36, 0.37, 0.12), 0.028, 0.012, "Trim.lower_grille_bars")
    fb = R["fog_bezel"].difference(R["fog_lamp"].buffer(0.01))
    g = yz_polygon(skin, R["fog_bezel"]).bounds
    fz = yz_polygon(skin, R["fog_lamp"]).bounds[2]
    gp = yz_polygon(skin, R["fog_bezel"]).buffer(-0.006)
    for sgn in (1, -1):
        for y in np.linspace(g[1] + 0.03, g[3] - 0.03, 3):
            seg = LineString([(sgn * (fz + 0.015), y), (sgn * (g[2] + 0.02), y)]).intersection(gp)
            for ln in (seg.geoms if hasattr(seg, "geoms") else [seg]):
                if ln.is_empty or ln.geom_type != "LineString" or ln.length < 0.012:
                    continue
                c = np.asarray(shapely.segmentize(ln, 0.02).coords)
                pts = [surf(*skin.locate_yz(yy, z, True), 1.0 if z >= 0 else -1.0, -0.006) for z, yy in c]
                add(sc, "Trim.fog_slats", M["trim"], ribbon(pts, (0, 1, 0), 0.012))


# ---------- tablice rejestracyjne: znaki jako bryły
def spoiler(sc, M, skin):
    """Spojler dachowy: klin nad szybą z krawędzią spływu wygiętą w planie i trzecim światłem stopu w ściance."""
    body = skin.body; sp = body.shape["spoiler"]; half = sp["half_span"]

    def top_y(x, z):
        v = np.linspace(0, 1.0, 81); s = body.section(np.full_like(v, x), v)
        return float(np.interp(z, s[:, 0], s[:, 1]))
    lip0 = sp["y_tip"] - top_y(sp["x_tip"] + 0.02, 0.0)                 # wysokość krawędzi nad szybą w osi auta
    secs = []
    for z in np.linspace(0, half, 17):
        xt = sp["x_tip"] + sp["sweep"] * z * z
        fade = max(1.0 - (z / half) ** 4, 0.0)
        yt = top_y(xt + 0.02, z) + 0.003 + lip0 * fade                   # ku bokom krawędź schodzi na poszycie
        x0 = xt + 0.17
        secs.append([[x0, top_y(x0, z) + 0.001, z], [xt, yt, z], [xt + 0.008, yt - 0.002 - 0.028 * fade, z],
                     [xt + 0.10, top_y(xt + 0.10, z) + 0.001, z]])
    S = np.array(secs); n = len(S)
    for k, mat in ((0, "paint"), (1, "paint"), (2, "dark")):
        P = np.concatenate([S[:, k], S[:, k + 1]]); T = []
        for i in range(n - 1):
            T += [[i, n + i, i + 1], [i + 1, n + i, n + i + 1]]
        for mirror in (False, True):
            add(sc, "Spoiler", M[mat], flat(P, T), mirror=mirror)
    m = S[:, 1, 2] <= 0.155; A = S[m, 1] + [-0.0012, -0.007, 0]; B = S[m, 2] + [-0.0012, 0.006, 0]; k = len(A)
    P = np.concatenate([A, B]); T = []
    for i in range(k - 1):
        T += [[i, k + i, i + 1], [i + 1, k + i, k + i + 1]]
    add(sc, "Lamp.Chmsl.R", M["red"], flat(P, T)); add(sc, "Lamp.Chmsl.L", M["red"], flat(P, T), mirror=True)


def text_polygons(text, height):
    from matplotlib.font_manager import FontProperties
    from matplotlib.textpath import TextPath
    tp = TextPath((0, 0), text, size=1, prop=FontProperties(family="DejaVu Sans", weight="bold"))
    polys = [Polygon(p) for p in tp.to_polygons() if len(p) >= 4]
    polys = [p if p.is_valid else p.buffer(0) for p in polys]
    polys.sort(key=lambda p: -p.area)
    shape = Polygon()
    for p in polys:
        shape = shape.symmetric_difference(p)
    minx, miny, maxx, maxy = shape.bounds
    k = height / (maxy - miny)
    shape = shapely.affinity.translate(shape, -minx, -miny)
    return shapely.affinity.scale(shape, k, k, origin=(0, 0)), (maxx - minx) * k


def plate(sc, M, node, center, u, vdir, n):
    """Polska biała tablica 520 × 114 mm z pasem UE. center: środek, u: kierunek pisma, n: na zewnątrz."""
    W, H = 0.520, 0.114
    center, u, vdir, n = (np.asarray(a, float) for a in (center, u, vdir, n))
    o = center - u * W / 2 - vdir * H / 2
    rect = lambda x0, y0, x1, y1: Polygon([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    add(sc, node, M["plate"], extrude(rect(0, 0, W, H).buffer(-0.006).buffer(0.006), o, u, vdir, n, 0.002))
    add(sc, node, M["ink"], extrude(rect(0, 0, W, H).buffer(-0.006).buffer(0.006).difference(rect(0.003, 0.003, W - 0.003, H - 0.003).buffer(-0.005).buffer(0.005)),
                                    o + n * 0.002, u, vdir, n, 0.0012))
    add(sc, node, M["plateblue"], extrude(rect(0.004, 0.004, 0.044, H - 0.004), o + n * 0.002, u, vdir, n, 0.0008))
    pl, pw = text_polygons("PL", 0.016)
    add(sc, node, M["plate"], extrude(shapely.affinity.translate(pl, 0.024 - pw / 2, 0.014), o + n * 0.0028, u, vdir, n, 0.0006))
    txt, tw = text_polygons(PLATE_TEXT, 0.080)
    avail = W - 0.044 - 0.024
    if tw > avail:
        txt = shapely.affinity.scale(txt, avail / tw, 1, origin=(0, 0)); tw = avail
    add(sc, node, M["ink"], extrude(shapely.affinity.translate(txt, 0.044 + (W - 0.044 - tw) / 2, (H - 0.080) / 2), o + n * 0.002, u, vdir, n, 0.0015))


def plates(sc, M, skin, lm, R):
    body = skin.body
    # przód: na dolnym wlocie, wysokość środka z punktów zaznaczonych na zdjęciach BF i AF
    t, b = lm["plate_f_top_R"], lm["plate_f_bot_R"]
    yc = (t[1] + b[1]) / 2
    x, v = skin.locate_yz(yc, 0.0, True)
    base = body.point(np.array(x), np.array(v))
    n = np.array([1.0, 0.10, 0.0]); n /= np.linalg.norm(n)
    vd = np.cross(n, [0, 0, -1.0]); vd /= np.linalg.norm(vd)
    if vd[1] < 0:
        vd = -vd
    plate(sc, M, "Plate.Front", [base[0] + 0.008, yc, 0.0], (0, 0, -1.0), vd, n)
    add(sc, "Plate.Front", M["trim"], cuboid([base[0] - 0.006, yc, 0.0], (0.024, 0.125, 0.53)))
    # tył: we wnęce klapy, w miejscu zmierzonym na zdjęciach (narożniki tablicy na autach A i E)
    t, b = np.array(lm["plate_r_top_R"], float), np.array(lm["plate_r_bot_R"], float)
    vd = np.array([t[0] - b[0], t[1] - b[1], 0.0]); vd /= np.linalg.norm(vd)
    n = np.array([-vd[1], vd[0], 0.0])
    if n[0] > 0:
        n = -n
    plate(sc, M, "Plate.Rear", np.array([(t[0] + b[0]) / 2, (t[1] + b[1]) / 2, 0.0]) - n * 0.003, (0, 0, 1.0), vd, n)
    add(sc, "Plate.Rear", M["trim"], cuboid([(t[0] + b[0]) / 2 + 0.007, (t[1] + b[1]) / 2, 0.0], (0.006, 0.118, 0.524)))


# ---------- wnętrze
def interior(sc, M, skin, lm, R):
    from shapely.geometry import box
    for s in (1.0, -1.0):
        P, Nn, T = skin.mesh(box(-1.62, 0.0, 0.36, 1.0), s, -0.03); sc.add("Interior.headliner", M["cabin"], P, Nn, T[:, ::-1])
        P, Nn, T = skin.mesh(box(-0.92, 2.03, 0.88, 3.8), s, -0.07); sc.add("Interior.door_cards", M["cabin"], P, Nn, T[:, ::-1])
        P, Nn, T = skin.mesh(box(-1.75, 1.0, 1.0, 2.03), s, -0.035)
    A = lambda node, mat, mesh, mirror=False: add(sc, node, mat, mesh, mirror)
    A("Interior.floor", M["cabin"], cuboid((-0.29, 0.30, 0), (2.63, 0.03, 1.40)))            # kończy się przed tylnym zderzakiem
    A("Interior.floor", M["cabin"], cuboid((1.02, 0.62, 0), (0.04, 0.68, 1.44)))            # ściana grodziowa
    A("Interior.floor", M["cabin"], cuboid((-1.62, 0.70, 0), (0.50, 0.03, 1.20)))           # podłoga bagażnika
    A("Interior.shelf", M["cabin"], cuboid((-1.66, 1.03, 0), (0.42, 0.02, 1.16), rot_z(-4)))
    # deska rozdzielcza (kierownica po lewej: z < 0)
    A("Interior.dashboard", M["dash"], cuboid((0.86, 0.86, 0), (0.44, 0.24, 1.42), rot_z(-8)))
    A("Interior.dashboard", M["dash"], cuboid((0.70, 0.74, 0), (0.22, 0.30, 0.26)))          # konsola środkowa
    A("Interior.dashboard", M["dash"], ellipsoid((0.72, 0.975, -0.37), (0.11, 0.06, 0.17)))  # daszek zegarów
    A("Interior.dashboard", M["dark"], cuboid((0.655, 0.955, -0.37), (0.01, 0.07, 0.26), rot_z(-20)))
    A("Interior.console", M["dash"], cuboid((0.20, 0.44, 0), (0.80, 0.22, 0.17)))
    A("Interior.console", M["dark"], tube([(0.33, 0.55, 0.0), (0.31, 0.68, 0.0)], 0.009))
    A("Interior.console", M["dark"], ellipsoid((0.31, 0.70, 0.0), (0.025, 0.03, 0.025)))
    A("Interior.console", M["dark"], cuboid((-0.02, 0.57, 0), (0.24, 0.04, 0.05), rot_z(12)))  # hamulec ręczny
    # kierownica
    c = np.array([0.50, 0.955, -0.37]); Rw = rot_z(-25)
    ang = np.linspace(0, 2 * np.pi, 36, endpoint=False)
    rim = c + (np.stack([0 * ang, 0.185 * np.cos(ang), 0.185 * np.sin(ang)], 1)) @ Rw.T
    A("Interior.steering", M["dark"], tube(rim, 0.016, 10, closed=True))
    A("Interior.steering", M["dash"], ellipsoid(c, (0.03, 0.06, 0.075), R=Rw))
    for a in (0, 110, 250):
        e = c + np.array([0, 0.175 * np.cos(np.radians(a + 90)), 0.175 * np.sin(np.radians(a + 90))]) @ Rw.T
        A("Interior.steering", M["dash"], tube([c, e], 0.014))
    A("Interior.steering", M["dash"], tube([c, c + np.array([0.32, 0.0, 0]) @ Rw.T], 0.03))
    # fotele przednie
    for z in (-0.37, 0.37):
        A("Interior.seats", M["seat"], cuboid((0.13, 0.50, z), (0.50, 0.13, 0.50), rot_z(6)))
        A("Interior.seats", M["seat"], cuboid((-0.21, 0.83, z), (0.12, 0.62, 0.48), rot_z(-18)))
        A("Interior.seats", M["seat"], ellipsoid((-0.33, 1.215, z), (0.055, 0.095, 0.13), R=rot_z(-12)))
        A("Interior.seats", M["dark"], tube([(-0.30, 1.10, z - 0.06), (-0.32, 1.17, z - 0.06)], 0.006))
        A("Interior.seats", M["dark"], tube([(-0.30, 1.10, z + 0.06), (-0.32, 1.17, z + 0.06)], 0.006))
        A("Interior.seats", M["cabin"], cuboid((0.10, 0.38, z), (0.46, 0.12, 0.44)))
    # kanapa tylna
    A("Interior.seats", M["seat"], cuboid((-0.98, 0.50, 0), (0.50, 0.14, 1.28), rot_z(6)))
    A("Interior.seats", M["seat"], cuboid((-1.31, 0.83, 0), (0.12, 0.60, 1.28), rot_z(-22)))
    for z in (-0.40, 0.40):
        A("Interior.seats", M["seat"], ellipsoid((-1.44, 1.16, z), (0.05, 0.08, 0.12), R=rot_z(-15)))
    A("Interior.seats", M["cabin"], cuboid((-0.98, 0.38, 0), (0.52, 0.14, 1.30)))
    # lusterko wsteczne
    wb = R["windshield"].bounds
    wt = skin.body.point(np.array(wb[0] + 0.03), np.array(0.0))
    A("Interior.mirror", M["dark"], cuboid((wt[0] + 0.08, wt[1] - 0.075, 0.0), (0.02, 0.06, 0.24)))
