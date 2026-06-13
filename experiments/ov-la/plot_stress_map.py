#!/usr/bin/env python3
"""Top-down + side views of stress_cluster map: features (cluster + sparse),
path start→goal, scene obstacles."""
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

FEAT = "/Users/ryanselesnik/LA-Planner/open_vins/ov_data/sim/stress_cluster_featmap.txt"
SCENE_PLY = "/Users/ryanselesnik/LA-Planner/src/uav_simulator/map_publisher/data/stress_cluster/scene.ply"

def read_feat(p):
    pts = []
    with open(p) as f:
        for line in f:
            if line.startswith("#") or not line.strip(): continue
            parts = line.split()
            pts.append([float(parts[1]), float(parts[2]), float(parts[3])])
    return np.array(pts)

def read_ply(p):
    pts = []
    with open(p) as f:
        in_data = False
        for line in f:
            if "end_header" in line:
                in_data = True; continue
            if not in_data: continue
            parts = line.split()
            if len(parts) >= 3:
                pts.append([float(parts[0]), float(parts[1]), float(parts[2])])
    return np.array(pts)

def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/ov_trials/stress_map.png"
    feats = read_feat(FEAT)
    scene = read_ply(SCENE_PLY)
    # heuristic split: cluster = within 0.5m of (3,-3,1.5)
    cc = np.array([3, -3, 1.5])
    d = np.linalg.norm(feats - cc, axis=1)
    cluster_mask = d < 0.6
    sparse_mask = ~cluster_mask

    start = np.array([-13, 13, 1])
    goal = np.array([10, -10, 2])

    fig, axes = plt.subplots(1, 2, figsize=(15, 7))

    # top-down xy
    ax = axes[0]
    ax.scatter(scene[::10, 0], scene[::10, 1], s=1, c="#cccccc", alpha=0.4, label="scene")
    ax.scatter(feats[sparse_mask, 0], feats[sparse_mask, 1], s=8, c="#27AE60",
               alpha=0.7, label=f"sparse (n={sparse_mask.sum()})")
    ax.scatter(feats[cluster_mask, 0], feats[cluster_mask, 1], s=12, c="#C0392B",
               alpha=0.8, label=f"cluster trap (n={cluster_mask.sum()})")
    ax.plot([start[0], goal[0]], [start[1], goal[1]], "k--", lw=1.5, label="start→goal")
    ax.scatter(*start[:2], s=160, c="blue", marker="^", label="start", zorder=5, edgecolor="k")
    ax.scatter(*goal[:2], s=160, c="orange", marker="*", label="goal", zorder=5, edgecolor="k")
    ax.set_aspect("equal"); ax.grid(True, alpha=0.3)
    ax.set_xlabel("x [m]"); ax.set_ylabel("y [m]"); ax.set_title("Top-down (xy)")
    ax.legend(fontsize=9, loc="upper right")

    # side xz
    ax = axes[1]
    ax.scatter(scene[::10, 0], scene[::10, 2], s=1, c="#cccccc", alpha=0.4)
    ax.scatter(feats[sparse_mask, 0], feats[sparse_mask, 2], s=8, c="#27AE60", alpha=0.7)
    ax.scatter(feats[cluster_mask, 0], feats[cluster_mask, 2], s=12, c="#C0392B", alpha=0.8)
    ax.plot([start[0], goal[0]], [start[2], goal[2]], "k--", lw=1.5)
    ax.scatter(start[0], start[2], s=160, c="blue", marker="^", zorder=5, edgecolor="k")
    ax.scatter(goal[0], goal[2], s=160, c="orange", marker="*", zorder=5, edgecolor="k")
    ax.grid(True, alpha=0.3)
    ax.set_xlabel("x [m]"); ax.set_ylabel("z [m]"); ax.set_title("Side (xz)")

    fig.suptitle(f"stress_cluster map — total {len(feats)} features  "
                 f"({cluster_mask.sum()} in 0.5m trap @ (3,-3,1.5), "
                 f"{sparse_mask.sum()} sparse in corridor)",
                 fontsize=13, fontweight="bold")
    fig.tight_layout()
    fig.savefig(out, dpi=130, bbox_inches="tight")
    plt.close(fig)
    print(f"wrote {out}")

if __name__ == "__main__":
    main()
