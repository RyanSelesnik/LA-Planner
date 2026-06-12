#!/usr/bin/env python3
"""Prove that the controller is consuming the VIO estimate (Option B), not GT.

Plots overlay of /visual_slam/odom (GT), /ov_msckf/odom_world (OV est),
and /ov_la/control_odom (what the controller actually receives). Adds a
vertical line at the handover time so it is visible that control_odom
switches from GT to OV.

Usage:
    plot_controller_proof.py <bag> <out.png>
"""
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import rosbag


def read_odom(bag, topic):
    t, p, v = [], [], []
    with rosbag.Bag(bag) as b:
        for _, m, _ in b.read_messages(topics=[topic]):
            t.append(m.header.stamp.to_sec())
            pp = m.pose.pose.position
            vv = m.twist.twist.linear
            p.append([pp.x, pp.y, pp.z])
            v.append([vv.x, vv.y, vv.z])
    return np.array(t), np.array(p), np.array(v)


def main():
    bag = sys.argv[1]
    out = sys.argv[2]

    t_g, p_g, _ = read_odom(bag, "/visual_slam/odom")
    t_e, p_e, _ = read_odom(bag, "/ov_msckf/odom_world")
    t_c, p_c, _ = read_odom(bag, "/ov_la/control_odom")

    t0 = t_g[0]
    t_g -= t0; t_e -= t0; t_c -= t0

    # Detect handover: control_odom stamp transition (uses sim time of OV est).
    # Heuristic: handover is when |control - GT| starts to grow above ~1 mm.
    # Up to that point ctrl == GT exactly; after handover ctrl follows OV est.
    p_g_at_c = np.column_stack([np.interp(t_c, t_g, p_g[:, i]) for i in range(3)])
    diff_c_g = np.linalg.norm(p_c - p_g_at_c, axis=1)
    handover_idx = np.argmax(diff_c_g > 1e-3) if np.any(diff_c_g > 1e-3) else -1
    handover_t = t_c[handover_idx] if handover_idx > 0 else None

    p_e_at_c = np.column_stack([np.interp(t_c, t_e, p_e[:, i]) for i in range(3)])
    diff_c_e = np.linalg.norm(p_c - p_e_at_c, axis=1)

    fig, axes = plt.subplots(2, 3, figsize=(16, 8.5), sharex=True)
    axes_pos = axes[0]
    axes_err = axes[1]
    labels = ["x", "y", "z"]

    for i, lbl in enumerate(labels):
        ax = axes_pos[i]
        ax.plot(t_g, p_g[:, i], color="#27AE60", lw=1.5, label="/visual_slam/odom (GT)")
        ax.plot(t_e, p_e[:, i], color="#C0392B", lw=1.3, ls="--",
                label="/ov_msckf/odom_world (OV est)")
        ax.plot(t_c, p_c[:, i], color="black", lw=1.0, alpha=0.7,
                label="/ov_la/control_odom (→ so3_control)")
        if handover_t is not None:
            ax.axvline(handover_t, color="purple", lw=1.5, ls=":",
                       label=f"handover GT→OV @ {handover_t:.2f} s")
        ax.set_ylabel(f"pos {lbl} [m]")
        ax.grid(True, alpha=0.3)
        if i == 0: ax.legend(fontsize=8, loc="best")
        ax.set_title(f"pos {lbl}")

    for i, (vec, name, color) in enumerate([
        (diff_c_g, "|control_odom − GT|", "#27AE60"),
        (diff_c_e, "|control_odom − OV|", "#C0392B"),
    ]):
        ax = axes_err[i]
        ax.plot(t_c, vec * 100, color=color, lw=1.4)
        if handover_t is not None:
            ax.axvline(handover_t, color="purple", lw=1.5, ls=":")
        ax.set_ylabel(f"{name} [cm]")
        ax.set_xlabel("t [s]")
        ax.grid(True, alpha=0.3, which="both")
        ax.set_yscale("symlog", linthresh=0.1)

    axes_err[2].plot(t_c, diff_c_g * 100, color="#27AE60", lw=1.4, label="|ctrl − GT|")
    axes_err[2].plot(t_c, diff_c_e * 100, color="#C0392B", lw=1.4, ls="--", label="|ctrl − OV|")
    if handover_t is not None:
        axes_err[2].axvline(handover_t, color="purple", lw=1.5, ls=":")
    axes_err[2].set_ylabel("error [cm]")
    axes_err[2].set_xlabel("t [s]")
    axes_err[2].set_yscale("symlog", linthresh=0.1)
    axes_err[2].legend(fontsize=8)
    axes_err[2].grid(True, alpha=0.3, which="both")
    axes_err[2].set_title("Combined")

    name = bag.split("/")[-1]
    fig.suptitle(f"Controller-input proof: {name}\n"
                 f"Top: position overlay  ·  Bottom: control_odom distance to GT / OV",
                 fontsize=13, fontweight="bold")
    fig.tight_layout()
    fig.savefig(out, dpi=140)
    plt.close(fig)
    print(f"wrote {out}, handover_t={handover_t}")


if __name__ == "__main__":
    main()
