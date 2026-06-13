#!/usr/bin/env python3
"""Sim-time-aligned bit-compare of two closed-loop bags.

For each topic, align messages by header.stamp (sim time) and report:
  - n msgs in each, overlap window
  - first sim-time where values diverge by > eps
  - max abs diff over the overlap

Plots: overlay each topic vs sim-time + diff(run1, run2).

Usage:
    diff_two_runs_aligned.py <out_dir> <bag1> <bag2>
"""
import os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import rosbag


def read_imu(bag):
    t, v = [], []
    with rosbag.Bag(bag) as b:
        for _, m, _ in b.read_messages(topics=["/quadrotor_simulator_so3/imu"]):
            t.append(m.header.stamp.to_sec())
            a, g = m.linear_acceleration, m.angular_velocity
            v.append([a.x, a.y, a.z, g.x, g.y, g.z])
    return np.array(t), np.array(v)


def read_odom(bag, topic):
    t, v = [], []
    with rosbag.Bag(bag) as b:
        for _, m, _ in b.read_messages(topics=[topic]):
            t.append(m.header.stamp.to_sec())
            p = m.pose.pose.position
            l = m.twist.twist.linear
            q = m.pose.pose.orientation
            v.append([p.x, p.y, p.z, l.x, l.y, l.z, q.w, q.x, q.y, q.z])
    return np.array(t), np.array(v)


def read_clock(bag):
    t = []
    with rosbag.Bag(bag) as b:
        for _, m, _ in b.read_messages(topics=["/clock"]):
            t.append(m.clock.to_sec())
    return np.array(t)


def align_by_stamp(t1, v1, t2, v2, atol=1e-9):
    """For each stamp in t1 found in t2 (within atol), return aligned arrays."""
    s1 = (np.round(t1 / 1e-4) * 1e-4).astype(np.float64)
    s2 = (np.round(t2 / 1e-4) * 1e-4).astype(np.float64)
    common = np.intersect1d(s1, s2)
    if len(common) == 0:
        return common, None, None
    i1 = {s: k for k, s in enumerate(s1)}
    i2 = {s: k for k, s in enumerate(s2)}
    a1 = np.array([v1[i1[s]] for s in common])
    a2 = np.array([v2[i2[s]] for s in common])
    return common, a1, a2


def report_diff(name, t, a1, a2, out_dir, eps=1e-9):
    if a1 is None or len(t) == 0:
        return f"{name:30s} NO OVERLAP"
    diff = a1 - a2
    max_abs = np.max(np.abs(diff))
    # first divergence stamp
    bad = np.where(np.any(np.abs(diff) > eps, axis=1) if diff.ndim == 2 else np.abs(diff) > eps)[0]
    first = t[bad[0]] if len(bad) else None

    # plot first scalar component + diff
    fig, axes = plt.subplots(2, 1, figsize=(12, 6), sharex=True)
    if a1.ndim == 1:
        col = 0
        axes[0].plot(t, a1, label="run1", lw=1)
        axes[0].plot(t, a2, label="run2", lw=1, ls="--")
        axes[1].plot(t, a1 - a2, color="red", lw=1)
    else:
        col = 0
        axes[0].plot(t, a1[:, col], label="run1", lw=1)
        axes[0].plot(t, a2[:, col], label="run2", lw=1, ls="--")
        axes[1].plot(t, a1[:, col] - a2[:, col], color="red", lw=1)
    axes[0].set_ylabel(name)
    axes[0].grid(True, alpha=0.3)
    axes[0].legend()
    axes[1].set_ylabel("run1 - run2")
    axes[1].set_xlabel("sim time [s]")
    axes[1].grid(True, alpha=0.3)
    if first is not None:
        axes[1].axvline(first, ls=":", color="k", label=f"first div @ {first:.3f}s")
        axes[1].legend()
    fig.suptitle(f"{name}  (max|Δ|={max_abs:.3e}, first div={first})")
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, name.replace("/", "_") + ".png"), dpi=110)
    plt.close(fig)
    return f"{name:30s} overlap={len(t):6d}  first_div={first}  max|Δ|={max_abs:.4e}"


def main():
    out = sys.argv[1]
    b1, b2 = sys.argv[2], sys.argv[3]
    os.makedirs(out, exist_ok=True)
    rep = []

    # /clock
    c1 = read_clock(b1); c2 = read_clock(b2)
    overlap = np.intersect1d(c1, c2)
    rep.append(f"/clock                          run1_n={len(c1)} run2_n={len(c2)} overlap={len(overlap)} "
               f"run1_first={c1[0] if len(c1) else None:.3f}s run2_first={c2[0] if len(c2) else None:.3f}s "
               f"run1_last={c1[-1] if len(c1) else None:.3f}s run2_last={c2[-1] if len(c2) else None:.3f}s")

    # IMU
    t1, v1 = read_imu(b1); t2, v2 = read_imu(b2)
    tc, a1, a2 = align_by_stamp(t1, v1, t2, v2)
    rep.append(report_diff("imu_am_wm", tc, a1, a2, out))

    # GT odom
    for topic, lbl in [("/visual_slam/odom", "vs_odom"),
                       ("/state_ukf/odom", "state_ukf_odom"),
                       ("/ov_msckf/odom_world", "ov_odom_world")]:
        t1, v1 = read_odom(b1, topic); t2, v2 = read_odom(b2, topic)
        tc, a1, a2 = align_by_stamp(t1, v1, t2, v2)
        rep.append(report_diff(lbl, tc, a1, a2, out))

    with open(os.path.join(out, "first_divergence.txt"), "w") as f:
        f.write("\n".join(rep))
    for r in rep: print(r)


if __name__ == "__main__":
    main()
