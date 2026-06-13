#!/usr/bin/env python3
"""Overlay many same-map trajectories per condition; bold = median, faint = individual.

Usage:
    plot_traj_overlay.py <out.png> <results.csv> <bag_glob>
"""
import csv, glob, os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import rosbag

GT_TOPIC = "/visual_slam/odom"
EST_TOPIC = "/ov_msckf/odom_world"


def read_traj(path, topic):
    t, p = [], []
    with rosbag.Bag(path) as bag:
        for _, m, _ in bag.read_messages(topics=[topic]):
            t.append(m.header.stamp.to_sec())
            pp = m.pose.pose.position
            p.append([pp.x, pp.y, pp.z])
    return np.array(t), np.array(p)


def mission_crop(t, p, t_g, p_g):
    if len(t_g) == 0: return t, p
    v = np.linalg.norm(np.diff(p_g, axis=0), axis=1) / np.maximum(np.diff(t_g), 1e-6)
    if len(v) == 0: return t, p
    moving = v > 0.05
    if not moving.any(): return t, p
    i0 = np.argmax(moving)
    i1 = len(moving) - 1 - np.argmax(moving[::-1])
    t_a = t_g[i0] - 1.0
    t_b = t_g[i1] + 1.0
    keep = (t >= t_a) & (t <= t_b)
    return t[keep], p[keep]


def main():
    out_path = sys.argv[1]
    csv_path = sys.argv[2]
    bag_dir = sys.argv[3]

    rows = []
    with open(csv_path) as f:
        for row in csv.DictReader(f):
            rows.append(row)

    fig, axes = plt.subplots(1, 2, figsize=(14, 7), sharex=True, sharey=True)
    titles = ["Aware (plan-time localizability ON)",
              "Unaware (plan-time threshold = 1)"]
    colors = ["#27AE60", "#C0392B"]
    light  = ["#A9DFBF", "#F5B7B1"]

    for ax, (lbl, val), col, lc, title in zip(axes, [("aware", "true"), ("unaware", "false")],
                                              colors, light, titles):
        traj_list, gt_list = [], []
        for r in rows:
            if r["aware"] != val: continue
            seed = int(r["seed"])
            bag = f"{bag_dir}/map1_s{seed}_aware-{val}.bag"
            if not os.path.exists(bag): continue
            t_g, p_g = read_traj(bag, GT_TOPIC)
            t_g, p_g = mission_crop(t_g, p_g, t_g, p_g)
            if len(p_g) > 10:
                traj_list.append(p_g)
                gt_list.append((t_g, p_g, r["outcome"]))

        # Individual GT trajectories (light)
        for t, p, oc in gt_list:
            alpha = 0.55 if oc == "goal" else 0.35
            ax.plot(p[:, 0], p[:, 1], color=lc, lw=1.4, alpha=alpha)
            ax.plot(p[0, 0], p[0, 1], "o", color=col, ms=4, alpha=0.5)
            ax.plot(p[-1, 0], p[-1, 1], "x", color=col, ms=6, mew=2, alpha=0.7)

        # Median trajectory: interpolate to common N points
        if len(traj_list) >= 2:
            N = 200
            xs, ys = [], []
            for p in traj_list:
                s = np.linspace(0, 1, len(p))
                tt = np.linspace(0, 1, N)
                xs.append(np.interp(tt, s, p[:, 0]))
                ys.append(np.interp(tt, s, p[:, 1]))
            xs = np.array(xs); ys = np.array(ys)
            ax.plot(np.median(xs, 0), np.median(ys, 0), color=col, lw=3.5,
                    label=f"median (n={len(traj_list)})")

        n_goal  = sum(1 for _, _, o in gt_list if o == "goal")
        n_total = len(gt_list)
        ax.set_title(f"{title}\nN={n_total}, success {n_goal}/{n_total}")
        ax.set_xlabel("x [m]")
        ax.set_ylabel("y [m]")
        ax.set_aspect("equal")
        ax.grid(True, alpha=0.3)
        ax.legend(loc="lower right", fontsize=10)

    fig.suptitle(f"map1  N={len(rows)//2}  —  GT trajectories  (start ●  end ✕)",
                 fontsize=14, fontweight="bold")
    fig.tight_layout()
    fig.savefig(out_path, dpi=140)
    print(f"wrote {out_path}")


if __name__ == "__main__":
    main()
