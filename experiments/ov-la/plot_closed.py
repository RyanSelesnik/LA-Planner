#!/usr/bin/env python3
"""Plot closed-loop OpenVINS estimate vs ground truth from a recorded bag.

Reads /ov_msckf/odom_world (estimate, world-frame twist, 6x6 covariances)
and /visual_slam/odom (ground truth) and produces:

  * 3D + top-down trajectory, GT vs estimate
  * per-axis position: estimate vs GT with +/-3-sigma band
  * per-axis velocity: estimate vs GT with +/-3-sigma band
  * position error norm vs 3-sigma bound, position NEES

Usage:
  plot_closed.py [bag] [out.png]     defaults: /tmp/ov_closed_map2.bag,
                                               /tmp/ov_closed_plot.png
"""
import sys
from pathlib import Path

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D  # noqa: F401

import rosbag

EST_TOPIC = "/ov_msckf/odom_world"
GT_TOPIC = "/visual_slam/odom"


def read_odom(bag, topic, with_cov):
    t, p, v, Pp, Pv = [], [], [], [], []
    for _, msg, _ in bag.read_messages(topics=[topic]):
        t.append(msg.header.stamp.to_sec())
        pp = msg.pose.pose.position
        tw = msg.twist.twist.linear
        p.append([pp.x, pp.y, pp.z])
        v.append([tw.x, tw.y, tw.z])
        if with_cov:
            cp = np.array(msg.pose.covariance).reshape(6, 6)
            cv = np.array(msg.twist.covariance).reshape(6, 6)
            Pp.append(cp[:3, :3])
            Pv.append(cv[:3, :3])
    out = [np.array(t), np.array(p), np.array(v)]
    if with_cov:
        out += [np.array(Pp), np.array(Pv)]
    return out


def main():
    bag_path = sys.argv[1] if len(sys.argv) > 1 else "/tmp/ov_closed_map2.bag"
    out_path = Path(sys.argv[2] if len(sys.argv) > 2 else "/tmp/ov_closed_plot.png")

    with rosbag.Bag(bag_path) as bag:
        t_e, p_e, v_e, Pp, Pv = read_odom(bag, EST_TOPIC, with_cov=True)
        t_g, p_g, v_g = read_odom(bag, GT_TOPIC, with_cov=False)
    if len(t_e) == 0 or len(t_g) == 0:
        sys.exit(f"no messages: est={len(t_e)} gt={len(t_g)} in {bag_path}")

    # Crop to the mission window (same rule as trial_metrics.py): GT motion
    # |v| > 0.05 m/s from first to last movement, +/- 1 s pad. Post-goal hover
    # divergence otherwise dominates the RMSE.
    moving = np.linalg.norm(v_g, axis=1) > 0.05
    if moving.any():
        t_a = t_g[moving][0] - 1.0
        t_b = t_g[moving][-1] + 1.0
        keep = (t_e >= t_a) & (t_e <= t_b)
        if keep.sum() > 10:
            t_e, p_e, v_e, Pp, Pv = t_e[keep], p_e[keep], v_e[keep], Pp[keep], Pv[keep]
            keep_g = (t_g >= t_a) & (t_g <= t_b)
            t_g, p_g, v_g = t_g[keep_g], p_g[keep_g], v_g[keep_g]

    # Interp GT onto estimate timestamps
    p_gi = np.column_stack([np.interp(t_e, t_g, p_g[:, i]) for i in range(3)])
    v_gi = np.column_stack([np.interp(t_e, t_g, v_g[:, i]) for i in range(3)])

    err = p_e - p_gi
    err_norm = np.linalg.norm(err, axis=1)
    rmse = np.sqrt(np.mean(err_norm**2))

    sig_p = np.sqrt(Pp[:, [0, 1, 2], [0, 1, 2]])  # per-axis position sigma
    sig_v = np.sqrt(Pv[:, [0, 1, 2], [0, 1, 2]])
    sig3_norm = 3.0 * np.sqrt(Pp[:, 0, 0] + Pp[:, 1, 1] + Pp[:, 2, 2])

    nees = np.full(len(t_e), np.nan)
    for i in range(len(t_e)):
        try:
            nees[i] = err[i] @ np.linalg.inv(Pp[i]) @ err[i]
        except np.linalg.LinAlgError:
            pass
    mean_nees = float(np.nanmean(nees))

    tr = t_e - t_e[0]
    fig = plt.figure(figsize=(16, 14))

    ax = fig.add_subplot(4, 3, 1, projection="3d")
    ax.plot(*p_g.T, color="green", lw=2, label="GT")
    ax.plot(*p_e.T, color="red", ls="--", lw=1.5, label="OV est")
    ax.set_xlabel("x"); ax.set_ylabel("y"); ax.set_zlabel("z")
    ax.set_title("3D trajectory"); ax.legend(fontsize=8)

    ax = fig.add_subplot(4, 3, 2)
    ax.plot(p_g[:, 0], p_g[:, 1], color="green", lw=2, label="GT")
    ax.plot(p_e[:, 0], p_e[:, 1], color="red", ls="--", lw=1.5, label="OV est")
    ax.set_xlabel("x [m]"); ax.set_ylabel("y [m]"); ax.axis("equal")
    ax.set_title("Top-down (XY)"); ax.grid(True); ax.legend(fontsize=8)

    ax = fig.add_subplot(4, 3, 3)
    ax.plot(tr, err_norm, color="purple", lw=1.2, label="‖p err‖")
    ax.plot(tr, sig3_norm, color="k", ls=":", lw=1.0, label="3σ bound")
    ax.set_xlabel("t [s]"); ax.set_ylabel("[m]")
    ax.set_title(f"Position error vs 3σ  (RMSE = {rmse*100:.2f} cm)")
    ax.grid(True); ax.legend(fontsize=8)

    for k, lbl in enumerate("xyz"):
        ax = fig.add_subplot(4, 3, 4 + k)
        ax.plot(tr, p_gi[:, k], color="green", lw=1.5, label="GT")
        ax.plot(tr, p_e[:, k], color="red", ls="--", lw=1.0, label="est")
        ax.fill_between(tr, p_e[:, k] - 3 * sig_p[:, k], p_e[:, k] + 3 * sig_p[:, k],
                        color="red", alpha=0.15, label="±3σ")
        ax.set_xlabel("t [s]"); ax.set_ylabel(f"p{lbl} [m]")
        ax.set_title(f"position {lbl}"); ax.grid(True)
        if k == 0:
            ax.legend(fontsize=8)

    for k, lbl in enumerate("xyz"):
        ax = fig.add_subplot(4, 3, 7 + k)
        ax.plot(tr, v_gi[:, k], color="green", lw=1.5, label="GT")
        ax.plot(tr, v_e[:, k], color="red", ls="--", lw=1.0, label="est")
        ax.fill_between(tr, v_e[:, k] - 3 * sig_v[:, k], v_e[:, k] + 3 * sig_v[:, k],
                        color="red", alpha=0.15, label="±3σ")
        ax.set_xlabel("t [s]"); ax.set_ylabel(f"v{lbl} [m/s]")
        ax.set_title(f"velocity {lbl}"); ax.grid(True)
        if k == 0:
            ax.legend(fontsize=8)

    ax = fig.add_subplot(4, 3, 10)
    for k, lbl in enumerate("xyz"):
        ax.plot(tr, err[:, k], lw=0.8, label=lbl)
    ax.set_xlabel("t [s]"); ax.set_ylabel("[m]")
    ax.set_title("Position error per axis"); ax.grid(True); ax.legend(fontsize=8)

    ax = fig.add_subplot(4, 3, 11)
    for k, lbl in enumerate("xyz"):
        ax.plot(tr, 3 * sig_p[:, k], lw=0.8, label=f"3σ p{lbl}")
    ax.set_xlabel("t [s]"); ax.set_ylabel("[m]")
    ax.set_title("Position 3σ per axis (filter confidence)")
    ax.grid(True); ax.legend(fontsize=8)

    ax = fig.add_subplot(4, 3, 12)
    ax.plot(tr, nees, color="C3", lw=1.0)
    ax.axhline(3.0, color="k", ls=":", lw=0.8, label="3.0 (chi² 95%)")
    ax.axhline(1.0, color="gray", ls=":", lw=0.8, label="1.0 (consistent)")
    ax.set_xlabel("t [s]"); ax.set_ylabel("NEES")
    ax.set_title(f"Position NEES  (mean = {mean_nees:.2f})")
    ax.set_ylim(0, max(6.0, float(np.nanpercentile(nees, 99)) * 1.1))
    ax.grid(True); ax.legend(fontsize=8)

    fig.suptitle(
        f"Closed-loop OV vs GT — {Path(bag_path).name}  "
        f"({len(t_e)} est samples, {tr[-1]:.1f}s)\n"
        f"RMSE pos = {rmse*100:.2f} cm    mean NEES = {mean_nees:.2f} (target ≈ 1)",
        fontsize=13,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(out_path, dpi=130, bbox_inches="tight")

    print(f"saved {out_path}")
    print(f"RMSE pos   = {rmse*100:.3f} cm")
    print(f"mean NEES  = {mean_nees:.3f}")
    print(f"max |err|  = {err_norm.max()*100:.2f} cm   final |err| = {err_norm[-1]*100:.2f} cm")


if __name__ == "__main__":
    main()
