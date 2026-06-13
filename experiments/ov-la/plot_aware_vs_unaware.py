#!/usr/bin/env python3
"""Overlay aware vs unaware estimator covariance + error over time.

Usage:
    plot_aware_vs_unaware.py <aware.bag> <unaware.bag> <out.png>
"""
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import rosbag


def read_full(bag, topic):
    t, p, v, pcov, vcov = [], [], [], [], []
    with rosbag.Bag(bag) as b:
        for _, m, _ in b.read_messages(topics=[topic]):
            t.append(m.header.stamp.to_sec())
            pp = m.pose.pose.position; vv = m.twist.twist.linear
            p.append([pp.x, pp.y, pp.z]); v.append([vv.x, vv.y, vv.z])
            P = np.array(m.pose.covariance).reshape(6, 6)
            V = np.array(m.twist.covariance).reshape(6, 6)
            pcov.append([P[0,0], P[1,1], P[2,2]])
            vcov.append([V[0,0], V[1,1], V[2,2]])
    return (np.array(t), np.array(p), np.array(v),
            np.sqrt(np.maximum(np.array(pcov), 0)),
            np.sqrt(np.maximum(np.array(vcov), 0)))


def read_scalar(bag, topic):
    t, x = [], []
    with rosbag.Bag(bag) as b:
        for _, m, _t in b.read_messages(topics=[topic]):
            t.append(_t.to_sec()); x.append(m.data)
    return np.array(t), np.array(x)


def load(bag):
    t_g, p_g, _, _, _ = read_full(bag, "/visual_slam/odom")
    t_e, p_e, _, pstd, vstd = read_full(bag, "/ov_msckf/odom_world")
    t_err, err = read_scalar(bag, "/ov_la/err_norm")
    t0 = t_g[0] if len(t_g) else 0
    return (t_g - t0, t_e - t0, p_g, p_e, pstd, vstd,
            (t_err - t_err[0] if len(t_err) else t_err), err)


def main():
    bag_a = sys.argv[1]; bag_u = sys.argv[2]; out = sys.argv[3]
    A = load(bag_a); U = load(bag_u)

    fig, axes = plt.subplots(3, 2, figsize=(15, 12))
    labels = [("AWARE", A, "#27AE60"), ("UNAWARE", U, "#C0392B")]

    for col, (lbl, D, color) in enumerate(labels):
        t_g, t_e, p_g, p_e, pstd, vstd, t_err, err = D
        end_t = t_g[-1] if len(t_g) else 60

        # row 0: |err|(t) + 3σ_p_norm(t)
        ax = axes[0, col]
        sigma_pos = np.linalg.norm(pstd, axis=1)  # sqrt(σx²+σy²+σz²)
        if len(t_err):
            ax.plot(t_err, err * 100, color=color, lw=1.4, label="|est − gt| [cm]")
        ax.plot(t_e, sigma_pos * 100 * 3, color="purple", lw=1.4, ls="--",
                label="3σ_pos_norm [cm]")
        ax.set_yscale("log"); ax.grid(True, alpha=0.3, which="both")
        ax.set_title(f"{lbl}: position error vs filter 3σ")
        ax.set_xlabel("t [s]"); ax.set_ylabel("cm")
        ax.legend(fontsize=9, loc="best")
        ax.set_xlim(0, 20)

        # row 1: σ_p per axis
        ax = axes[1, col]
        ax.plot(t_e, pstd[:, 0] * 100, color="#2E86AB", lw=1.4, label="σx")
        ax.plot(t_e, pstd[:, 1] * 100, color="#27AE60", lw=1.4, label="σy")
        ax.plot(t_e, pstd[:, 2] * 100, color="#C0392B", lw=1.4, label="σz")
        ax.set_yscale("symlog", linthresh=0.5); ax.grid(True, alpha=0.3, which="both")
        ax.set_title(f"{lbl}: σ_position per axis")
        ax.set_xlabel("t [s]"); ax.set_ylabel("σ_p [cm]")
        ax.legend(fontsize=9)
        ax.set_xlim(0, 20)

        # row 2: σ_v per axis
        ax = axes[2, col]
        ax.plot(t_e, vstd[:, 0] * 100, color="#2E86AB", lw=1.4, label="σvx")
        ax.plot(t_e, vstd[:, 1] * 100, color="#27AE60", lw=1.4, label="σvy")
        ax.plot(t_e, vstd[:, 2] * 100, color="#C0392B", lw=1.4, label="σvz")
        ax.set_yscale("symlog", linthresh=0.5); ax.grid(True, alpha=0.3, which="both")
        ax.set_title(f"{lbl}: σ_velocity per axis")
        ax.set_xlabel("t [s]"); ax.set_ylabel("σ_v [cm/s]")
        ax.legend(fontsize=9)
        ax.set_xlim(0, 20)

    fig.suptitle("Aware vs Unaware — estimator covariance & error",
                 fontsize=15, fontweight="bold")
    fig.tight_layout()
    fig.savefig(out, dpi=140); plt.close(fig)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
