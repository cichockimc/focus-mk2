"""Części dokładane do poszycia: koła, lusterka, klamki, wycieraczki, znaczki, tablice, wnętrze."""
import mapbox_earcut as earcut
import numpy as np
import shapely
from shapely.geometry import Polygon

from glb import revolve, vertex_normals, orient_outward

AXLE_X, AXLE_Y = 1.320, 0.299           # wysokość osi z pomiaru na zdjęciach
TRACK_F, TRACK_R = 1.535, 1.531
TYRE_OD, TYRE_W, RIM_D = 0.632, 0.205, 0.4064   # 205/55 R16 (średnica kołpaka 439 mm zmierzona na zdjęciach)
COVER_R = 0.2195
PLATE_TEXT = "WE 5082F"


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
    """Kołpak 16": tarcza z pięcioma dużymi oknami i pięcioma szczelinami, pośrodku zaślepka."""
    nr, nt = 16, 180
    r = np.linspace(0.036, COVER_R, nr); th = np.linspace(0, 2 * np.pi, nt + 1)
    RR, TT = np.meshgrid(r, th, indexing="ij")
    face = 0.1065 + 0.006 * (RR / COVER_R) ** 2 - 0.012 * np.exp(-((RR - 0.075) / 0.03) ** 2)
    big = np.radians(9 + (RR - 0.085) / 0.105 * 8)
    d_big = np.abs((np.degrees(TT) - 90) % 72 - 36)          # odległość kątowa od osi okna
    d_slit = np.abs((np.degrees(TT) - 90 + 36) % 72 - 36)
    win = ((d_big < np.degrees(big)) & (RR > 0.088) & (RR < 0.192)) | ((d_slit < 2.6) & (RR > 0.118) & (RR < 0.192))
    out = {"cover": [[], []], "dark": [[], []]}
    for i in range(nr - 1):
        for j in range(nt):
            cm = win[i, j] and win[i + 1, j] and win[i, j + 1] and win[i + 1, j + 1]
            key = "dark" if cm else "cover"
            q = []
            for (a, b) in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                z = face[a, b] - (0.016 if cm else 0.0)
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
        cap = [(0.0, s * 0.1085), (0.030, s * 0.1085), (0.030, s * 0.100), (0.0, s * 0.100)]
        P, T = revolve(cap, 32, c); T = orient_outward(P, T, c + [0, 0, s * 0.104])
        sc.add(name, M["capblue"], P, vertex_normals(P, T), T)
        ring = [(0.030, s * 0.1075), (0.038, s * 0.1065), (0.038, s * 0.095), (0.030, s * 0.095)]
        P, T = revolve(ring, 32, c); T = orient_outward(P, T, c + [0, 0, s * 0.10])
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


def exterior(sc, M, skin, lm, R):
    body = skin.body
    surf = lambda x, v, side=1.0, off=0.0: body.point(np.array(x, float), np.array(v, float), side) + off * body.normal(np.array(x, float), np.array(v, float), side)
    for s, tag in ((1.0, "R"), (-1.0, "L")):
        mir = s < 0
        # lusterko: szerokość z lusterkami 1991 mm wg dokumentacji, stąd skrajny punkt z = 0.9955
        c = np.array([lm["sail_tip"][0] - 0.185, lm["sail_tip"][1] + 0.10, 0.8955])
        add(sc, f"Mirror.{tag}", M["paint"], ellipsoid(c, (0.075, 0.06, 0.10)), mir)
        add(sc, f"Mirror.{tag}", M["trim"], cuboid(c + [0.0, -0.06, -0.075], (0.07, 0.035, 0.09)), mir)
        add(sc, f"Mirror.{tag}", M["mirror"], extrude(oval(0.17, 0.095), c + [-0.07, 0, 0.005], (0, 0, 1), (0, 1, 0), (-1, 0, 0), 0.004), mir)
        # klamki
        for n in ("handle_front", "handle_rear"):
            h = lm[n] * [1, 1, 1]
            add(sc, f"Detail.handle.{tag}", M["paint"], ellipsoid(h + [0, 0, -0.012], (0.068, 0.014, 0.012)), mir)
            for dx in (-0.05, 0.05):
                add(sc, f"Detail.handle.{tag}", M["paint"], cuboid(h + [dx, 0, -0.028], (0.022, 0.02, 0.03)), mir)
            add(sc, f"Detail.handle.{tag}", M["dark"], ellipsoid(h + [0, -0.012, -0.036], (0.06, 0.03, 0.008)), mir)
    # antena dachowa
    a0 = lm["antenna"]
    add(sc, "Detail.antenna", M["trim"], tube([a0, a0 + [-0.05, 0.085, 0]], 0.004))
    add(sc, "Detail.antenna", M["trim"], ellipsoid(a0 + [0, 0.004, 0], (0.03, 0.01, 0.018)))
    # wycieraczki przednie: ramię i pióro tuż nad szybą przy podszybiu
    hr = skin.locate(lm["hood_rear_R"])
    for z0, z1, tag in ((-0.60, -0.02, "1"), (0.02, 0.60, "2")):
        pts = []
        for z in np.linspace(z0, z1, 14):
            x, v = skin.locate_yz(0.985 + 0.02 * (1 - abs(z) / 0.7), z, front=True) if False else (hr[0] + 0.075 - 0.14 * (abs(z) / 0.75) ** 2, min(abs(z) / 0.75, 1.0) * 0.82)
            pts.append(surf(x, v, 1.0 if z >= 0 else -1.0, 0.018))
        add(sc, "Detail.wipers", M["trim"], tube(pts, 0.0065))
        add(sc, "Detail.wipers", M["trim"], tube([pts[0] + [0.06, -0.01, 0], pts[5] + [0.012, 0.006, 0]], 0.008))
    # wycieraczka tylna
    tl = skin.locate(lm["taillamp_low_inner_R"])
    pts = [surf(tl[0] - 0.012 + 0.02 * t, abs(z) / 0.62 * 0.8, 1.0 if z >= 0 else -1.0, 0.02) for t, z in zip(np.linspace(0, 1, 8), np.linspace(-0.10, 0.25, 8))]
    add(sc, "Detail.wipers", M["trim"], tube(pts, 0.007))
    add(sc, "Detail.wipers", M["trim"], ellipsoid(pts[0], (0.03, 0.022, 0.03)))
    # znaczki
    for name, front in (("badge_front", True), ("badge_rear", False)):
        p = lm[name]
        x, v = skin.locate_yz(p[1], 0.0, front)
        base = surf(x, v)
        nrm = body.normal(np.array(x), np.array(v))
        upv = np.cross([0, 0, 1.0], nrm); upv /= np.linalg.norm(upv)
        if upv[1] < 0:
            upv = -upv
        add(sc, "Detail.badges", M["chrome"], extrude(oval(0.118, 0.048), base, (0, 0, 1), upv, nrm, 0.006))
        add(sc, "Detail.badges", M["capblue"], extrude(oval(0.106, 0.038), base, (0, 0, 1), upv, nrm, 0.008))
    p = lm["tdci_badge"]; x, v = skin.locate(p)
    add(sc, "Detail.badges", M["chrome"], extrude(Polygon([(-0.035, -0.009), (0.035, -0.009), (0.035, 0.009), (-0.035, 0.009)]),
                                                 surf(x, v), (0, 0, 1), (0, 1, 0), body.normal(np.array(x), np.array(v)), 0.004))
    # żebra wlotów i kratka: wstęgi 20 mm w głąb wnęki
    g, gl = lm["grille_top_R"], lm["grille_low_R"]
    gpoly = Polygon([(0, 0.705), (0.2, 0.70), (g[2], g[1]), (g[2] - 0.02, (g[1] + gl[1]) / 2), (gl[2], gl[1]), (0.15, 0.588), (0, 0.585)])
    gpoly = shapely.unary_union([gpoly, shapely.affinity.scale(gpoly, -1, 1, origin=(0, 0))]).buffer(-0.004)

    def bar(line, depth, width, node, mat):
        seg = line.intersection(gp)
        for ln in (seg.geoms if hasattr(seg, "geoms") else [seg]):
            if ln.is_empty or ln.geom_type != "LineString" or ln.length < 0.01:
                continue
            c = np.asarray(shapely.segmentize(ln, 0.02).coords)
            pts = [surf(*skin.locate_yz(y, z, front), 1.0 if z >= 0 else -1.0, -depth) for z, y in c]
            d = c[-1] - c[0]; d /= np.linalg.norm(d)
            add(sc, node, mat, ribbon(pts, (0, -d[0], d[1]) if abs(d[0]) > 1e-6 else (0, 0, 1), width))

    from shapely.geometry import LineString
    gp, front = gpoly, True
    for k in np.arange(-0.6, 0.6, 0.03):
        bar(LineString([(k, 0.55), (k + 0.11, 0.75)]), 0.018, 0.005, "Trim.grille_mesh", M["trim"])
        bar(LineString([(k, 0.55), (k - 0.11, 0.75)]), 0.018, 0.005, "Trim.grille_mesh", M["trim"])
    lg = Polygon([(0, 0.40), (0.30, 0.40), (0.39, 0.39), (0.37, 0.315), (0.2, 0.30), (0, 0.295)])
    gp = shapely.unary_union([lg, shapely.affinity.scale(lg, -1, 1, origin=(0, 0))]).buffer(-0.004)
    for y in (0.325, 0.35, 0.375):
        bar(LineString([(-0.5, y), (0.5, y)]), 0.02, 0.012, "Trim.lower_grille_bars", M["trim"])
    fb = Polygon([(lm[n][2], lm[n][1]) for n in ("fogbezel_TL", "fogbezel_TR", "fogbezel_BR", "fogbezel_BL")]).buffer(-0.006)
    fx = lm["fog_R"][2]
    for sgn in (1, -1):
        gp = shapely.affinity.scale(fb, sgn, 1, origin=(0, 0))
        for y in (lm["fog_R"][1] - 0.03, lm["fog_R"][1], lm["fog_R"][1] + 0.03):
            bar(LineString([(sgn * 0.3, y), (sgn * (fx - 0.06), y)]), 0.006, 0.012, "Trim.fog_slats", M["trim"])


# ---------- tablice rejestracyjne: znaki jako bryły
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


def plates(sc, M, skin, lm):
    body = skin.body
    # przód: środek z punktów zaznaczonych na zdjęciach (tabliczka dealera w tym samym miejscu)
    t, b = lm["plate_front_top_R"], lm["plate_front_bot_R"]
    yc = (t[1] + b[1]) / 2
    x, v = skin.locate_yz(yc, 0.0, True)
    base = body.point(np.array(x), np.array(v))
    n = np.array([1.0, 0.12, 0.0]); n /= np.linalg.norm(n)
    vd = np.cross(n, [0, 0, -1.0]); vd /= np.linalg.norm(vd)
    if vd[1] < 0:
        vd = -vd
    plate(sc, M, "Plate.Front", [base[0] + 0.006, yc, 0.0], (0, 0, -1.0), vd, n)
    add(sc, "Plate.Front", M["trim"], cuboid([base[0] - 0.004, yc, 0.0], (0.02, 0.125, 0.53)))
    # tył: we wnęce klapy
    t, b = lm["plate_rear_top_R"], lm["plate_rear_bot_R"]
    yc = (t[1] + b[1]) / 2
    xt, vt = skin.locate_yz(t[1], 0.0, False); xb, vb = skin.locate_yz(b[1], 0.0, False)
    pt_, pb_ = body.point(np.array(xt), np.array(vt)), body.point(np.array(xb), np.array(vb))
    vd = pt_ - pb_; vd[2] = 0; vd /= np.linalg.norm(vd)
    n = np.array([-vd[1], vd[0], 0.0])
    if n[0] > 0:
        n = -n
    c = (pt_ + pb_) / 2
    plate(sc, M, "Plate.Rear", np.array([c[0], yc, 0.0]) + n * 0.003, (0, 0, 1.0), vd, n)


# ---------- wnętrze
def interior(sc, M, skin, lm):
    from shapely.geometry import box
    for s in (1.0, -1.0):
        P, Nn, T = skin.mesh(box(-1.62, 0.0, 0.36, 1.0), s, -0.03); sc.add("Interior.headliner", M["cabin"], P, Nn, T[:, ::-1])
        P, Nn, T = skin.mesh(box(-1.30, 2.03, 1.02, 3.8), s, -0.07); sc.add("Interior.door_cards", M["cabin"], P, Nn, T[:, ::-1])
        P, Nn, T = skin.mesh(box(-1.75, 1.0, 1.0, 2.03), s, -0.035)
    A = lambda node, mat, mesh, mirror=False: add(sc, node, mat, mesh, mirror)
    A("Interior.floor", M["cabin"], cuboid((-0.45, 0.30, 0), (2.95, 0.03, 1.46)))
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
    wt = lm["windshield_top_R"]
    A("Interior.mirror", M["dark"], cuboid((wt[0] + 0.10, wt[1] - 0.035, 0.0), (0.02, 0.06, 0.24)))
