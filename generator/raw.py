"""Surowa bryła do pierwszych pomiarów: poszycie jako jedna siatka i cztery koła."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from glb import Scene, revolve, vertex_normals, orient_outward
from surface import Body, stations

AXLE_X = 1.320
TRACK_F, TRACK_R = 1.535, 1.531
TYRE_OD, TYRE_W, RIM_D = 0.632, 0.205, 0.4064   # 205/55 R16
AXLE_Y = 0.299                                   # wysokość osi z pomiaru na zdjęciach


def tyre_profile():
    r, w, rr = TYRE_OD / 2, TYRE_W / 2, RIM_D / 2
    return [(rr, -w * 0.80), (r - 0.045, -w), (r - 0.012, -w * 0.93), (r, -w * 0.72), (r, w * 0.72),
            (r - 0.012, w * 0.93), (r - 0.045, w), (rr, w * 0.80)]


def wheels(scene, mat_tyre, mat_rim):
    for name, x, z in (("Wheel.Front.R", AXLE_X, TRACK_F / 2), ("Wheel.Front.L", AXLE_X, -TRACK_F / 2),
                       ("Wheel.Rear.R", -AXLE_X, TRACK_R / 2), ("Wheel.Rear.L", -AXLE_X, -TRACK_R / 2)):
        c = np.array([x, AXLE_Y, z])
        P, tri = revolve(tyre_profile(), 64, c, flatten_y=0.0)
        tri = orient_outward(P, tri, c)
        scene.add(name, mat_tyre, P, vertex_normals(P, tri), tri)
        s = 1 if z > 0 else -1
        disc = [(0.0, s * 0.070), (RIM_D / 2 + 0.012, s * 0.085), (RIM_D / 2 + 0.012, s * 0.06), (0.0, s * 0.05)]
        P, tri = revolve(disc, 48, c)
        tri = orient_outward(P, tri, c + np.array([0, 0, s * 0.07]))
        scene.add(name, mat_rim, P, vertex_normals(P, tri), tri)


def shell(body, nx=260, nv=12):
    xs = body.stations(nx); nx = len(xs)
    vs = np.concatenate([np.linspace(k, k + 1, nv, endpoint=False) for k in range(5)] + [[5.0]])
    X, V = np.meshgrid(xs, vs, indexing="ij")
    out = []
    for side in (1.0, -1.0):
        P = body.point(X, V, side).reshape(-1, 3)
        N = body.normal(X, V, side).reshape(-1, 3)
        nvv = len(vs)
        i, j = np.meshgrid(np.arange(nx - 1), np.arange(nvv - 1), indexing="ij")
        a = (i * nvv + j).ravel(); b = a + 1; c = a + nvv; d = c + 1
        tri = np.concatenate([np.stack([a, b, c], 1), np.stack([b, d, c], 1)])
        if side < 0:
            tri = tri[:, ::-1]
        out.append((P, N, tri))
    return out


def build(path, shape=None):
    body = Body(shape)
    sc = Scene()
    paint = sc.material("paint", (0.05, 0.33, 0.72), 0.5, 0.35, clearcoat=1.0)
    tyre = sc.material("tyre", (0.03, 0.03, 0.03), 0.0, 0.9)
    rim = sc.material("cover", (0.75, 0.76, 0.78), 0.8, 0.35)
    for P, N, tri in shell(body):
        sc.add("Body", paint, P, N, tri)
    wheels(sc, tyre, rim)
    sc.save(path)


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "out/focus_raw.glb")
