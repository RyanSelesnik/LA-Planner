#!/usr/bin/env python3
"""Animated top-down GIF of a closed-loop run: GT vs OV estimate.

Usage:
  make_gif.py <bag> <out.gif> [fps]

Crops to the mission window (GT |v| > 0.05 m/s, +/- 1 s) like
plot_closed.py / trial_metrics.py, downsamples to ~12 s of animation.
"""
import sys

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter

import rosbag

EST_TOPIC = "/ov_msckf/odom_world"
GT_TOPIC = "/visual_slam/odom"


def read_odom(bag, topic):
    t, p, v = [], [], []
    for _, msg, _ in bag.read_messages(topics=[topic]):
        t.append(msg.header.stamp.to_sec())
        pp = msg.pose.pose.position
        tw = msg.twist.twist.linear
        p.append([pp.x, pp.y, pp.z])
        v.append([tw.x, tw.y, tw.z])
    return np.array(t), np.array(p), np.array(v)


def main():
    bag_path = sys.argv[1]
    out_path = sys.argv[2]
    fps = int(sys.argv[3]) if len(sys.argv) > 3 else 15
    n_frames = 12 * fps

    with rosbag.Bag(bag_path) as bag:
        t_e, p_e, _ = read_odom(bag, EST_TOPIC)
        t_g, p_g, v_g = read_odom(bag, GT_TOPIC)

    moving = np.linalg.norm(v_g, axis=1) > 0.05
    if moving.any():
        t_a, t_b = t_g[moving][0] - 1.0, t_g[moving][-1] + 1.0
        keep_e = (t_e >= t_a) & (t_e <= t_b)
        keep_g = (t_g >= t_a) & (t_g <= t_b)
        if keep_e.sum() > 10:
            t_e, p_e = t_e[keep_e], p_e[keep_e]
            t_g, p_g = t_g[keep_g], p_g[keep_g]

    p_gi = np.column_stack([np.interp(t_e, t_g, p_g[:, i]) for i in range(3)])
    err = np.linalg.norm(p_e - p_gi, axis=1)
    idx = np.linspace(0, len(t_e) - 1, min(n_frames, len(t_e))).astype(int)

    fig, ax = plt.subplots(figsize=(6, 6))
    pad = 0.5
    ax.set_xlim(p_g[:, 0].min() - pad, p_g[:, 0].max() + pad)
    ax.set_ylim(p_g[:, 1].min() - pad, p_g[:, 1].max() + pad)
    ax.set_aspect("equal")
    ax.grid(True, alpha=0.3)
    ax.set_xlabel("x [m]")
    ax.set_ylabel("y [m]")
    (gt_line,) = ax.plot([], [], color="green", lw=2, label="ground truth")
    (est_line,) = ax.plot([], [], color="red", ls="--", lw=1.5, label="OV estimate")
    (dot,) = ax.plot([], [], "o", color="black", ms=6)
    txt = ax.text(0.02, 0.98, "", transform=ax.transAxes, va="top", fontsize=10,
                  bbox=dict(boxstyle="round", fc="white", alpha=0.8))
    ax.legend(loc="lower right", fontsize=9)
    ax.set_title(bag_path.split("/")[-1])

    def update(k):
        i = idx[k]
        gmask = t_g <= t_e[i]
        gt_line.set_data(p_g[gmask, 0], p_g[gmask, 1])
        est_line.set_data(p_e[: i + 1, 0], p_e[: i + 1, 1])
        dot.set_data([p_gi[i, 0]], [p_gi[i, 1]])
        txt.set_text(f"t = {t_e[i] - t_e[0]:5.1f} s\n|err| = {err[i] * 100:5.1f} cm")
        return gt_line, est_line, dot, txt

    anim = FuncAnimation(fig, update, frames=len(idx), blit=True)
    anim.save(out_path, writer=PillowWriter(fps=fps), dpi=90)
    print(f"saved {out_path} ({len(idx)} frames)")


if __name__ == "__main__":
    main()
