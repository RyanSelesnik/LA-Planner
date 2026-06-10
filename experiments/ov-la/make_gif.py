#!/usr/bin/env python3
"""Animated top-down GIF of a closed-loop run: GT vs OV estimate.

Usage:
  make_gif.py <bag> <out.gif> [featmap.txt] [fps]

With a featmap (open_vins ov_data/sim format: "id x y z" per line) the GIF
also shows the features and the camera FOV wedge at the TRUE pose, with
in-FOV features highlighted -- the same camera the estimator measures with
(640x480, f=387.23 -> ~79 deg HFOV, 8 m range).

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
FOV_HALF = np.arctan(320.0 / 387.229)  # ~39.6 deg, horizontal half-angle
FOV_RANGE = 8.0                        # sim_max_feature_gen_dist / visual_max


def read_odom(bag, topic):
    t, p, v, yaw = [], [], [], []
    for _, msg, _ in bag.read_messages(topics=[topic]):
        t.append(msg.header.stamp.to_sec())
        pp = msg.pose.pose.position
        tw = msg.twist.twist.linear
        q = msg.pose.pose.orientation
        p.append([pp.x, pp.y, pp.z])
        v.append([tw.x, tw.y, tw.z])
        yaw.append(np.arctan2(2.0 * (q.w * q.z + q.x * q.y),
                              1.0 - 2.0 * (q.y * q.y + q.z * q.z)))
    return np.array(t), np.array(p), np.array(v), np.array(yaw)


def main():
    bag_path = sys.argv[1]
    out_path = sys.argv[2]
    args = sys.argv[3:]
    feat_path = next((a for a in args if a.endswith(".txt")), None)
    fps = next((int(a) for a in args if a.isdigit()), 15)
    n_frames = 12 * fps

    feats = None
    if feat_path:
        feats = np.loadtxt(feat_path, comments="#")[:, 1:4]

    with rosbag.Bag(bag_path) as bag:
        t_e, p_e, _, _ = read_odom(bag, EST_TOPIC)
        t_g, p_g, v_g, yaw_g = read_odom(bag, GT_TOPIC)

    moving = np.linalg.norm(v_g, axis=1) > 0.05
    if moving.any():
        t_a, t_b = t_g[moving][0] - 1.0, t_g[moving][-1] + 1.0
        keep_e = (t_e >= t_a) & (t_e <= t_b)
        keep_g = (t_g >= t_a) & (t_g <= t_b)
        if keep_e.sum() > 10:
            t_e, p_e = t_e[keep_e], p_e[keep_e]
            t_g, p_g, yaw_g = t_g[keep_g], p_g[keep_g], yaw_g[keep_g]

    p_gi = np.column_stack([np.interp(t_e, t_g, p_g[:, i]) for i in range(3)])
    err = np.linalg.norm(p_e - p_gi, axis=1)
    idx = np.linspace(0, len(t_e) - 1, min(n_frames, len(t_e))).astype(int)

    fig, ax = plt.subplots(figsize=(7, 7))
    pad = 1.0
    lo = np.minimum(p_g[:, :2].min(0), feats[:, :2].min(0) if feats is not None else np.inf)
    hi = np.maximum(p_g[:, :2].max(0), feats[:, :2].max(0) if feats is not None else -np.inf)
    ax.set_xlim(lo[0] - pad, hi[0] + pad)
    ax.set_ylim(lo[1] - pad, hi[1] + pad)
    ax.set_aspect("equal")
    ax.grid(True, alpha=0.3)
    ax.set_xlabel("x [m]")
    ax.set_ylabel("y [m]")
    if feats is not None:
        ax.scatter(feats[:, 0], feats[:, 1], s=3, color="0.75", zorder=1,
                   label="feature map")
        fov_poly = plt.Polygon(np.zeros((3, 2)), closed=True, color="orange",
                               alpha=0.25, zorder=2)
        ax.add_patch(fov_poly)
        vis_sc = ax.scatter([], [], s=10, color="darkorange", zorder=3,
                            label="in FOV")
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
        label = f"t = {t_e[i] - t_e[0]:5.1f} s\n|err| = {err[i] * 100:5.1f} cm"
        artists = [gt_line, est_line, dot, txt]
        if feats is not None:
            j = min(np.searchsorted(t_g, t_e[i]), len(t_g) - 1)
            pos, yaw = p_g[j, :2], yaw_g[j]
            wedge = np.array([pos,
                              pos + FOV_RANGE * np.array([np.cos(yaw - FOV_HALF),
                                                          np.sin(yaw - FOV_HALF)]),
                              pos + FOV_RANGE * np.array([np.cos(yaw + FOV_HALF),
                                                          np.sin(yaw + FOV_HALF)])])
            fov_poly.set_xy(wedge)
            d = feats[:, :2] - pos
            ang = np.abs((np.arctan2(d[:, 1], d[:, 0]) - yaw + np.pi) % (2 * np.pi) - np.pi)
            vis = (np.linalg.norm(feats - p_g[j], axis=1) < FOV_RANGE) & (ang < FOV_HALF)
            vis_sc.set_offsets(feats[vis][:, :2] if vis.any() else np.empty((0, 2)))
            label += f"\nfeats in FOV = {int(vis.sum())}"
            artists += [fov_poly, vis_sc]
        txt.set_text(label)
        return artists

    anim = FuncAnimation(fig, update, frames=len(idx), blit=True)
    anim.save(out_path, writer=PillowWriter(fps=fps), dpi=90)
    print(f"saved {out_path} ({len(idx)} frames)")


if __name__ == "__main__":
    main()
