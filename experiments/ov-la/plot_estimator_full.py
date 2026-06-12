#!/usr/bin/env python3
"""Comprehensive estimator diagnostics: full state + std + biases.

Reads:
  bag: /ov_msckf/odom_world (pose+twist + 6x6 covariance), /visual_slam/odom (GT)
  log: parses "q_GtoI = ..." and "bg = ... | ba = ..." lines for IMU biases

Produces a single multi-panel figure:
  row 1: pos x/y/z vs GT
  row 2: vel x/y/z vs GT
  row 3: pos std σx/σy/σz (3σ) and yaw σ
  row 4: vel std σvx/σvy/σvz
  row 5: bias gyro bgx/bgy/bgz
  row 6: bias accel bax/bay/baz

Usage:
    plot_estimator_full.py <bag> <log> <out.png>
"""
import re, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import rosbag

GT = "/visual_slam/odom"
EST = "/ov_msckf/odom_world"


def read_odom_full(bag, topic):
    t, p, v, q, pcov, vcov = [], [], [], [], [], []
    with rosbag.Bag(bag) as b:
        for _, m, _ in b.read_messages(topics=[topic]):
            t.append(m.header.stamp.to_sec())
            pp = m.pose.pose.position; vv = m.twist.twist.linear
            qq = m.pose.pose.orientation
            p.append([pp.x, pp.y, pp.z])
            v.append([vv.x, vv.y, vv.z])
            q.append([qq.w, qq.x, qq.y, qq.z])
            P = np.array(m.pose.covariance).reshape(6, 6)
            V = np.array(m.twist.covariance).reshape(6, 6)
            pcov.append([P[0, 0], P[1, 1], P[2, 2], P[3, 3], P[4, 4], P[5, 5]])
            vcov.append([V[0, 0], V[1, 1], V[2, 2]])
    return (np.array(t), np.array(p), np.array(v), np.array(q),
            np.sqrt(np.maximum(np.array(pcov), 0)),
            np.sqrt(np.maximum(np.array(vcov), 0)))


def parse_biases_from_log(log_path):
    t0_imu = None
    times, bg, ba = [], [], []
    re_imu = re.compile(r"\[SUB-SIM\]: imu n=(\d+) t=([\d.]+)")
    re_bg = re.compile(r"bg\s*=\s*([-\d.,e\s]+)\s*\|\s*ba\s*=\s*([-\d.,e\s]+)")
    last_t = None
    with open(log_path) as f:
        for line in f:
            line = re.sub(r"\x1b\[[0-9;]*m", "", line)
            m = re_imu.search(line)
            if m:
                last_t = float(m.group(2))
                if t0_imu is None: t0_imu = last_t
                continue
            m = re_bg.search(line)
            if m and last_t is not None:
                try:
                    bg_vals = [float(x.strip()) for x in m.group(1).split(",") if x.strip()]
                    ba_vals = [float(x.strip()) for x in m.group(2).split(",") if x.strip()]
                except ValueError:
                    continue
                if len(bg_vals) == 3 and len(ba_vals) == 3:
                    times.append(last_t)
                    bg.append(bg_vals)
                    ba.append(ba_vals)
    if not times:
        return None, None, None, None
    return np.array(times) - t0_imu, np.array(bg), np.array(ba), t0_imu


def yaw_from_quat(q):
    w, x, y, z = q[..., 0], q[..., 1], q[..., 2], q[..., 3]
    return np.arctan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


def main():
    bag = sys.argv[1]
    log = sys.argv[2]
    out = sys.argv[3]

    t_g, p_g, v_g, _, _, _ = read_odom_full(bag, GT)
    t_e, p_e, v_e, q_e, pstd, vstd = read_odom_full(bag, EST)
    if len(t_e) == 0 or len(t_g) == 0:
        print("missing topic data"); return

    t0 = t_g[0]
    t_g = t_g - t0; t_e = t_e - t0
    yaw_e = yaw_from_quat(q_e)

    t_b, bg, ba, _ = parse_biases_from_log(log)

    fig = plt.figure(figsize=(16, 19))
    gs = fig.add_gridspec(6, 3, hspace=0.42, wspace=0.30)
    axs = [["", "", ""] for _ in range(6)]
    labels = ["x", "y", "z"]

    # --- row 0: position ---
    for i, lbl in enumerate(labels):
        ax = fig.add_subplot(gs[0, i])
        ax.plot(t_g, p_g[:, i], color="#27AE60", lw=1.4, label="GT")
        ax.plot(t_e, p_e[:, i], color="#C0392B", lw=1.0, ls="--", label="est")
        gt_at_e = np.interp(t_e, t_g, p_g[:, i])
        ax.fill_between(t_e, gt_at_e - 3 * pstd[:, i], gt_at_e + 3 * pstd[:, i],
                        color="#C0392B", alpha=0.18)
        ax.set_title(f"position {lbl} [m]"); ax.grid(True, alpha=0.3)
        if i == 0: ax.legend(fontsize=8)

    # --- row 1: velocity ---
    for i, lbl in enumerate(labels):
        ax = fig.add_subplot(gs[1, i])
        ax.plot(t_g, v_g[:, i], color="#27AE60", lw=1.4, label="GT")
        ax.plot(t_e, v_e[:, i], color="#C0392B", lw=1.0, ls="--", label="est")
        ax.set_title(f"velocity {lbl} [m/s]"); ax.grid(True, alpha=0.3)

    # --- row 2: pos std ---
    for i, lbl in enumerate(labels):
        ax = fig.add_subplot(gs[2, i])
        ax.plot(t_e, pstd[:, i] * 100, color="#8E44AD", lw=1.4)
        ax.set_title(f"σ_p{lbl} [cm]"); ax.grid(True, alpha=0.3, which="both")
        ax.set_yscale("symlog", linthresh=0.5)

    # --- row 3: vel std (and orientation stds) ---
    for i, lbl in enumerate(labels):
        ax = fig.add_subplot(gs[3, i])
        ax.plot(t_e, vstd[:, i] * 100, color="#8E44AD", lw=1.4)
        ax.set_title(f"σ_v{lbl} [cm/s]"); ax.grid(True, alpha=0.3, which="both")
        ax.set_yscale("symlog", linthresh=0.5)

    # --- row 4: bias gyro ---
    for i, lbl in enumerate(labels):
        ax = fig.add_subplot(gs[4, i])
        if t_b is not None:
            ax.plot(t_b, bg[:, i] * 1000, color="#E67E22", lw=1.5)
        ax.set_title(f"b_g{lbl} [mrad/s]"); ax.grid(True, alpha=0.3)
        ax.axhline(0, color="k", lw=0.4, ls=":")

    # --- row 5: bias accel ---
    for i, lbl in enumerate(labels):
        ax = fig.add_subplot(gs[5, i])
        if t_b is not None:
            ax.plot(t_b, ba[:, i] * 1000, color="#2E86AB", lw=1.5)
        ax.set_title(f"b_a{lbl} [mm/s²]"); ax.grid(True, alpha=0.3)
        ax.axhline(0, color="k", lw=0.4, ls=":")
        ax.set_xlabel("t [s]")

    name = bag.split("/")[-1]
    fig.suptitle(f"Estimator full state — {name}", fontsize=14, fontweight="bold", y=0.995)
    fig.savefig(out, dpi=130, bbox_inches="tight")
    plt.close(fig)
    print(f"wrote {out}; biases: n={len(t_b) if t_b is not None else 0}")


if __name__ == "__main__":
    main()
