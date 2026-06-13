#!/usr/bin/env python3
"""Comprehensive estimator-quality diagnostic for a single trial bag.

For a closed-loop bag containing /visual_slam/odom (GT), /ov_msckf/odom_world
(estimate), /ov_la/err_norm, and /ov_la/sigma3, produces a 3x3 grid:

  pos x / y / z      GT vs est, faint shaded 3-sigma band
  vel x / y / z      GT vs est
  yaw + err + sigma  attitude diagnostic + |err| over time + 3-sigma bound

Usage:
    plot_estimator_state.py <bag> <out.png>
"""
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import rosbag

GT = "/visual_slam/odom"
EST = "/ov_msckf/odom_world"
ERR = "/ov_la/err_norm"
SIG = "/ov_la/sigma3"


def read_odom(bag, topic):
    t, p, v, q, cov = [], [], [], [], []
    with rosbag.Bag(bag) as b:
        for _, m, _ in b.read_messages(topics=[topic]):
            t.append(m.header.stamp.to_sec())
            pp = m.pose.pose.position
            vv = m.twist.twist.linear
            qq = m.pose.pose.orientation
            p.append([pp.x, pp.y, pp.z])
            v.append([vv.x, vv.y, vv.z])
            q.append([qq.w, qq.x, qq.y, qq.z])
            cov.append(list(m.pose.covariance[:21]))
    return (np.array(t), np.array(p), np.array(v),
            np.array(q), np.array(cov))


def read_scalar(bag, topic):
    t, x = [], []
    with rosbag.Bag(bag) as b:
        for _, m, _t in b.read_messages(topics=[topic]):
            t.append(_t.to_sec())
            x.append(m.data)
    return np.array(t), np.array(x)


def yaw_from_quat(q):
    w, x, y, z = q[..., 0], q[..., 1], q[..., 2], q[..., 3]
    return np.arctan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


def main():
    bag = sys.argv[1]
    out = sys.argv[2]

    t_g, p_g, v_g, q_g, _ = read_odom(bag, GT)
    t_e, p_e, v_e, q_e, cov_e = read_odom(bag, EST)
    t_err, err = read_scalar(bag, ERR)
    t_sig, sig = read_scalar(bag, SIG)

    if len(t_e) == 0 or len(t_g) == 0:
        print("Missing topic data."); return

    # Normalize time to first GT stamp so plots start at 0
    t0 = t_g[0]
    t_g -= t0; t_e -= t0
    if len(t_err): t_err -= t_err[0]
    if len(t_sig): t_sig -= t_sig[0]

    yaw_g = yaw_from_quat(q_g)
    yaw_e = yaw_from_quat(q_e)
    yaw_diff = (yaw_e - np.interp(t_e, t_g, yaw_g) + np.pi) % (2 * np.pi) - np.pi

    sig_pos = np.sqrt(np.maximum(cov_e[:, [0, 7, 14]], 0))  # diag(P_pp)

    fig = plt.figure(figsize=(16, 11))
    gs = fig.add_gridspec(3, 3, hspace=0.42, wspace=0.32)

    labels = ["x", "y", "z"]
    for i, ax_xy in enumerate(labels):
        # Position
        ax = fig.add_subplot(gs[0, i])
        ax.plot(t_g, p_g[:, i], color="#27AE60", lw=1.6, label="GT")
        ax.plot(t_e, p_e[:, i], color="#C0392B", lw=1.2, ls="--", label="OV est")
        gt_at_est = np.interp(t_e, t_g, p_g[:, i])
        ax.fill_between(t_e, gt_at_est - 3 * sig_pos[:, i],
                            gt_at_est + 3 * sig_pos[:, i],
                            color="#C0392B", alpha=0.15, label="GT ± 3σ_est")
        ax.set_title(f"pos {ax_xy} [m]")
        ax.grid(True, alpha=0.3)
        ax.set_xlabel("t [s]")
        if i == 0: ax.legend(fontsize=8, loc="best")

        # Velocity
        ax = fig.add_subplot(gs[1, i])
        ax.plot(t_g, v_g[:, i], color="#27AE60", lw=1.6, label="GT")
        ax.plot(t_e, v_e[:, i], color="#C0392B", lw=1.2, ls="--", label="OV est")
        ax.set_title(f"vel {ax_xy} [m/s]")
        ax.grid(True, alpha=0.3)
        ax.set_xlabel("t [s]")

    # Yaw
    ax = fig.add_subplot(gs[2, 0])
    ax.plot(t_g, np.rad2deg(yaw_g), color="#27AE60", lw=1.6, label="GT yaw")
    ax.plot(t_e, np.rad2deg(yaw_e), color="#C0392B", lw=1.2, ls="--", label="OV yaw")
    ax.set_title("yaw [deg]")
    ax.set_xlabel("t [s]")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8)

    # err_norm
    ax = fig.add_subplot(gs[2, 1])
    if len(t_err):
        ax.plot(t_err, np.array(err) * 100, color="#C0392B", lw=1.4)
    ax.set_title("|est − gt| [cm]")
    ax.set_xlabel("t [s]")
    ax.set_yscale("log")
    ax.grid(True, alpha=0.3, which="both")

    # 3σ
    ax = fig.add_subplot(gs[2, 2])
    if len(t_sig):
        ax.plot(t_sig, np.array(sig) * 100, color="#8E44AD", lw=1.4, label="3σ_est (cm)")
    if len(t_err):
        ax.plot(t_err, np.array(err) * 100, color="#C0392B", lw=1.0, ls="--",
                alpha=0.8, label="|est − gt|")
    ax.set_title("3σ bound vs realised err")
    ax.set_xlabel("t [s]")
    ax.set_yscale("log")
    ax.grid(True, alpha=0.3, which="both")
    ax.legend(fontsize=8)

    name = bag.split("/")[-1]
    fig.suptitle(f"Estimator state — {name}", fontsize=15, fontweight="bold")
    fig.savefig(out, dpi=140, bbox_inches="tight")
    plt.close(fig)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
