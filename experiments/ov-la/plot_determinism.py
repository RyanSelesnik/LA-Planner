#!/usr/bin/env python3
"""Overlay N closed-loop runs (same seed) to inspect determinism.

Usage:
    plot_determinism.py <out_dir> <bag1> <bag2> ... <bagN>

Reads /ov_msckf/odom_world and /visual_slam/odom from each bag, applies
mission crop (GT |v|>0.05 +/- 1 s), saves two figures:

  <out_dir>/det_traj.png      XY trajectory overlay (GT + est, color per run)
  <out_dir>/det_err.png       |est-gt|(t) overlay

Plus a det_stats.txt summarising spread.
"""
import os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import rosbag

EST = "/ov_msckf/odom_world"
GT = "/visual_slam/odom"


def read_odom(bag, topic):
    t, p, v = [], [], []
    for _, msg, _ in bag.read_messages(topics=[topic]):
        t.append(msg.header.stamp.to_sec())
        pp = msg.pose.pose.position
        tw = msg.twist.twist.linear
        p.append([pp.x, pp.y, pp.z])
        v.append([tw.x, tw.y, tw.z])
    return np.array(t), np.array(p), np.array(v)


def mission_crop(t_e, p_e, t_g, p_g, v_g):
    moving = np.linalg.norm(v_g, axis=1) > 0.05
    if not moving.any():
        return t_e, p_e, t_g, p_g
    t_a, t_b = t_g[moving][0] - 1.0, t_g[moving][-1] + 1.0
    keep_e = (t_e >= t_a) & (t_e <= t_b)
    keep_g = (t_g >= t_a) & (t_g <= t_b)
    if keep_e.sum() > 10:
        return t_e[keep_e], p_e[keep_e], t_g[keep_g], p_g[keep_g]
    return t_e, p_e, t_g, p_g


def main():
    out_dir = sys.argv[1]
    bags = sys.argv[2:]
    os.makedirs(out_dir, exist_ok=True)

    colors = plt.cm.tab10(np.linspace(0, 1, max(10, len(bags))))
    runs = []
    for k, b in enumerate(bags):
        with rosbag.Bag(b) as bag:
            t_e, p_e, _ = read_odom(bag, EST)
            t_g, p_g, v_g = read_odom(bag, GT)
        if len(t_e) == 0 or len(t_g) == 0:
            print(f"  skip {b}: empty")
            continue
        t_e, p_e, t_g, p_g = mission_crop(t_e, p_e, t_g, p_g, v_g)
        p_gi = np.column_stack([np.interp(t_e, t_g, p_g[:, i]) for i in range(3)])
        err = np.linalg.norm(p_e - p_gi, axis=1)
        runs.append(dict(name=os.path.basename(b), t_e=t_e, p_e=p_e, t_g=t_g, p_g=p_g, err=err))

    # XY trajectory overlay
    fig, ax = plt.subplots(figsize=(8, 8))
    for i, r in enumerate(runs):
        ax.plot(r["p_g"][:, 0], r["p_g"][:, 1], color=colors[i], lw=2, alpha=0.6,
                label=f"GT {r['name']}")
        ax.plot(r["p_e"][:, 0], r["p_e"][:, 1], color=colors[i], lw=1.2, ls="--",
                label=f"OV {r['name']}")
    ax.set_aspect("equal")
    ax.grid(True, alpha=0.3)
    ax.set_xlabel("x [m]")
    ax.set_ylabel("y [m]")
    ax.set_title("Trajectory overlay (same seed)")
    ax.legend(fontsize=8, loc="best")
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "det_traj.png"), dpi=120)
    plt.close(fig)

    # |err|(t) overlay (t relative to first sample of each run)
    fig, ax = plt.subplots(figsize=(10, 5))
    rmse_list, max_list, dur_list = [], [], []
    for i, r in enumerate(runs):
        t0 = r["t_e"][0]
        ax.plot(r["t_e"] - t0, r["err"] * 100.0, color=colors[i], lw=1.3, label=r["name"])
        rmse_list.append(np.sqrt(np.mean(r["err"] ** 2)) * 100.0)
        max_list.append(np.max(r["err"]) * 100.0)
        dur_list.append(r["t_e"][-1] - r["t_e"][0])
    ax.set_xlabel("t [s, mission-relative]")
    ax.set_ylabel("|est - gt| [cm]")
    ax.set_yscale("log")
    ax.grid(True, alpha=0.3, which="both")
    ax.set_title("Estimator error (same seed, multiple runs)")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "det_err.png"), dpi=120)
    plt.close(fig)

    # stats
    with open(os.path.join(out_dir, "det_stats.txt"), "w") as f:
        f.write(f"runs analysed: {len(runs)}\n")
        f.write(f"name  rmse_cm  max_cm  mission_s\n")
        for r, rmse, mx, dur in zip(runs, rmse_list, max_list, dur_list):
            f.write(f"{r['name']:32s}  {rmse:7.2f}  {mx:7.2f}  {dur:7.2f}\n")
        f.write("\n")
        if len(runs) >= 2:
            f.write(f"mean(rmse)={np.mean(rmse_list):.2f} cm   std={np.std(rmse_list):.2f} cm   cv={np.std(rmse_list)/max(1e-6, np.mean(rmse_list))*100:.1f}%\n")
            f.write(f"mean(max) ={np.mean(max_list):.2f} cm    std={np.std(max_list):.2f} cm    cv={np.std(max_list)/max(1e-6, np.mean(max_list))*100:.1f}%\n")
            f.write(f"mean(dur) ={np.mean(dur_list):.2f} s     std={np.std(dur_list):.2f} s     cv={np.std(dur_list)/max(1e-6, np.mean(dur_list))*100:.1f}%\n")
    print("wrote", out_dir)


if __name__ == "__main__":
    main()
