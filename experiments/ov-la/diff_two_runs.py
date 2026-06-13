#!/usr/bin/env python3
"""Bit-compare two closed-loop bags from same-seed runs.

For each instrumented topic, computes:
  - n msgs in each
  - first sim-time where the two streams diverge by > epsilon
  - max abs diff over the overlap window
  - plot of both runs overlaid + diff

Usage:
    diff_two_runs.py <out_dir> <bag1> <bag2>
"""
import os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import rosbag

TOPICS_VEC = {
    "/quadrotor_simulator_so3/imu": ("am", "wm"),
    "/state_ukf/odom": ("p", "v"),
    "/visual_slam/odom": ("p", "v"),
    "/position_cmd": ("p", "v"),
    "/ov_msckf/odom_world": ("p", "v"),
}
TOPICS_SCALAR = {
    "/ov_la/err_norm": "err",
    "/ov_la/sigma3": "sigma",
}


def read_topic(bag_path, topic):
    times = []
    data = []
    with rosbag.Bag(bag_path) as bag:
        for _, msg, _t in bag.read_messages(topics=[topic]):
            if topic == "/clock":
                t = msg.clock.to_sec()
                times.append(t); data.append([t])
            elif topic == "/quadrotor_simulator_so3/imu":
                t = msg.header.stamp.to_sec()
                a = msg.linear_acceleration
                w = msg.angular_velocity
                times.append(t); data.append([a.x, a.y, a.z, w.x, w.y, w.z])
            elif "odom" in topic or topic == "/position_cmd":
                # PositionCommand has different layout but Odom + PositionCommand both have position/velocity
                t = msg.header.stamp.to_sec()
                if hasattr(msg, "pose"):
                    p = msg.pose.pose.position
                    v = msg.twist.twist.linear
                    times.append(t); data.append([p.x, p.y, p.z, v.x, v.y, v.z])
                elif hasattr(msg, "position"):
                    p = msg.position
                    v = msg.velocity
                    times.append(t); data.append([p.x, p.y, p.z, v.x, v.y, v.z])
                else:
                    pass
            elif "err_norm" in topic or "sigma3" in topic:
                # no header, use bag time placeholder = None
                times.append(_t.to_sec()); data.append([msg.data])
    return np.array(times), np.array(data) if data else np.zeros((0, 0))


def first_divergence(t1, x1, t2, x2, eps=1e-6):
    # find common indices by exact stamp match
    n = min(len(t1), len(t2))
    for i in range(n):
        if abs(t1[i] - t2[i]) > 1e-9:
            return t1[i], "stamp"
        if np.any(np.abs(x1[i] - x2[i]) > eps):
            return t1[i], "value"
    return None, "identical"


def main():
    out = sys.argv[1]
    b1 = sys.argv[2]
    b2 = sys.argv[3]
    os.makedirs(out, exist_ok=True)

    report = []
    plot_topics = ["/clock",
                   "/quadrotor_simulator_so3/imu",
                   "/state_ukf/odom",
                   "/visual_slam/odom",
                   "/position_cmd",
                   "/ov_msckf/odom_world",
                   "/ov_la/err_norm"]

    for topic in plot_topics:
        try:
            t1, x1 = read_topic(b1, topic) if topic != "/clock" else (None, None)
            t2, x2 = read_topic(b2, topic) if topic != "/clock" else (None, None)
        except Exception as e:
            report.append(f"{topic}: ERROR {e}")
            continue
        if topic == "/clock":
            # read clock stamps from bag time too
            t1c, x1c = [], []
            t2c, x2c = [], []
            for path, ta, xa in [(b1, t1c, x1c), (b2, t2c, x2c)]:
                with rosbag.Bag(path) as bag:
                    for _, msg, _bt in bag.read_messages(topics=["/clock"]):
                        ta.append(msg.clock.to_sec()); xa.append(msg.clock.to_sec())
            t1 = np.array(t1c); x1 = np.array(x1c).reshape(-1, 1)
            t2 = np.array(t2c); x2 = np.array(x2c).reshape(-1, 1)
        if len(t1) == 0 or len(t2) == 0:
            report.append(f"{topic:40s} n1={len(t1)} n2={len(t2)}  -- skipped")
            continue
        td, kind = first_divergence(t1, x1, t2, x2)
        n_common = min(len(t1), len(t2))
        max_abs_dt = np.max(np.abs(t1[:n_common] - t2[:n_common])) if n_common else 0
        max_abs_dx = np.max(np.abs(x1[:n_common] - x2[:n_common])) if n_common else 0
        report.append(f"{topic:40s} n1={len(t1):6d} n2={len(t2):6d}  first_div={td}  ({kind})  max|Δt|={max_abs_dt*1000:.3f} ms  max|Δx|={max_abs_dx:.4e}")

        # plot: first scalar component vs sim-time
        fig, axes = plt.subplots(2, 1, figsize=(12, 6), sharex=True)
        col = 0
        axes[0].plot(t1, x1[:, col], label="run1", lw=1)
        axes[0].plot(t2, x2[:, col], label="run2", lw=1, ls="--")
        axes[0].set_ylabel(topic + f"[{col}]")
        axes[0].grid(True, alpha=0.3)
        axes[0].legend()
        n = min(len(t1), len(t2))
        if n > 1:
            diff = x1[:n, col] - x2[:n, col]
            axes[1].plot(t1[:n], diff, lw=1, color="red")
            axes[1].set_ylabel("run1 - run2")
            axes[1].set_xlabel("sim time [s]")
            axes[1].grid(True, alpha=0.3)
            if td is not None:
                axes[1].axvline(td, ls=":", color="k", label=f"first div @ {td:.3f}s")
                axes[1].legend()
        fig.suptitle(topic)
        fig.tight_layout()
        name = topic.replace("/", "_").strip("_") + ".png"
        fig.savefig(os.path.join(out, name), dpi=110)
        plt.close(fig)

    with open(os.path.join(out, "first_divergence.txt"), "w") as f:
        f.write("\n".join(report))
    print("\n".join(report))


if __name__ == "__main__":
    main()
