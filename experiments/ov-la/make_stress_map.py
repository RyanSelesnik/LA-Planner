#!/usr/bin/env python3
"""Generate stress map: cluster trap pattern.

- N_cluster features in tight 3D box at cluster center (rank-deficient bearing geometry)
- N_sparse features sprayed along start→goal corridor (well-spread parallax)

Outputs:
  src/uav_simulator/map_publisher/data/<name>/feature.ply
  src/uav_simulator/map_publisher/data/<name>/scene.ply  (copied from map1)
  open_vins/ov_data/sim/<name>_featmap.txt

ID convention: features in featmap.txt and feature.ply line-aligned, id = line index.
"""
import os, sys, shutil
import numpy as np

REPO = "/Users/ryanselesnik/LA-Planner"
MAP1 = f"{REPO}/src/uav_simulator/map_publisher/data/map1"
DEST_BASE = f"{REPO}/src/uav_simulator/map_publisher/data"
OV_SIM = f"{REPO}/open_vins/ov_data/sim"


def write_ply(path, pts):
    n = len(pts)
    with open(path, "w") as f:
        f.write(f"ply\nformat ascii 1.0\ncomment stress map\n")
        f.write(f"element vertex {n}\n")
        f.write("property float x\nproperty float y\nproperty float z\n")
        f.write("property float nx\nproperty float ny\nproperty float nz\n")
        f.write("end_header\n")
        for x, y, z in pts:
            f.write(f"{x:.6f} {y:.6f} {z:.6f} -0.999999 0.000977516 0.000977516\n")


def write_featmap(path, pts):
    with open(path, "w") as f:
        f.write("# id x y z\n")
        for i, (x, y, z) in enumerate(pts):
            f.write(f"{i} {x:.6f} {y:.6f} {z:.6f}\n")


def gen_cluster_trap(
    name="stress_cluster",
    n_cluster=500, cluster_center=(3.0, -3.0, 1.5), cluster_half=0.25,
    n_sparse=200,
    corridor_start=(-13.0, 13.0, 1.0),
    corridor_goal=(10.0, -10.0, 2.0),
    corridor_lateral=4.0, corridor_z_range=(0.6, 3.5),
    seed=42,
):
    rng = np.random.default_rng(seed)
    cc = np.array(cluster_center)
    cluster = cc + rng.uniform(-cluster_half, cluster_half, size=(n_cluster, 3))

    s = np.array(corridor_start); g = np.array(corridor_goal)
    d = g - s
    L = np.linalg.norm(d[:2])
    fwd = d[:2] / L
    lat = np.array([-fwd[1], fwd[0]])

    ts = rng.uniform(0.05, 0.95, size=n_sparse)
    lats = rng.uniform(-corridor_lateral, corridor_lateral, size=n_sparse)
    zs = rng.uniform(*corridor_z_range, size=n_sparse)
    sparse = np.zeros((n_sparse, 3))
    for i in range(n_sparse):
        p = s + ts[i] * d
        p[0] += lats[i] * lat[0]
        p[1] += lats[i] * lat[1]
        p[2] = zs[i]
        sparse[i] = p

    pts = np.vstack([cluster, sparse])

    dest = f"{DEST_BASE}/{name}"
    os.makedirs(dest, exist_ok=True)
    shutil.copy(f"{MAP1}/scene.ply", f"{dest}/scene.ply")
    write_ply(f"{dest}/feature.ply", pts)
    write_featmap(f"{OV_SIM}/{name}_featmap.txt", pts)
    print(f"wrote {dest}/feature.ply ({len(pts)} pts)")
    print(f"wrote {OV_SIM}/{name}_featmap.txt")


if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else "stress_cluster"
    gen_cluster_trap(name=name)
