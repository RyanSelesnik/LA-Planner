#!/usr/bin/env python3
"""Side-by-side state + σ overlay for cov vs count aware runs.

Two bags, same map, same seed, same aware setting. One processed under
LA-Planner's stock feature-count threshold, the other under our A-opt
covariance gate. Plot pos, vel, σ_p, σ_v all on shared axes so the
trajectory shape and the filter's self-reported uncertainty can be read
off at a glance.

Usage:
    plot_state_cov_vs_count.py <out.png> <count_bag> <cov_bag>
"""
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import rosbag


def read(bag, topic):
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
            pcov.append([P[0,0], P[1,1], P[2,2]])
            vcov.append([V[0,0], V[1,1], V[2,2]])
    return (np.array(t), np.array(p), np.array(v), np.array(q),
            np.sqrt(np.maximum(np.array(pcov), 0)),
            np.sqrt(np.maximum(np.array(vcov), 0)))


def read_err(bag):
    t, x = [], []
    with rosbag.Bag(bag) as b:
        for _, m, _t in b.read_messages(topics=["/ov_la/err_norm"]):
            t.append(_t.to_sec()); x.append(m.data)
    return np.array(t), np.array(x)


def yaw_from_quat(q):
    w, x, y, z = q[..., 0], q[..., 1], q[..., 2], q[..., 3]
    return np.arctan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


def load(bag):
    t_g, p_g, v_g, q_g, _, _ = read(bag, "/visual_slam/odom")
    t_e, p_e, v_e, q_e, pstd, vstd = read(bag, "/ov_msckf/odom_world")
    t_err, err = read_err(bag)
    if not len(t_g) or not len(t_e):
        return None
    t0 = t_g[0]
    return dict(
        t_g=t_g - t0, p_g=p_g, v_g=v_g, yaw_g=yaw_from_quat(q_g),
        t_e=t_e - t0, p_e=p_e, v_e=v_e, yaw_e=yaw_from_quat(q_e),
        pstd=pstd, vstd=vstd,
        t_err=(t_err - t_err[0]) if len(t_err) else t_err,
        err=err,
    )


def main():
    out = sys.argv[1]
    A = load(sys.argv[2])  # count
    B = load(sys.argv[3])  # cov
    if A is None or B is None:
        print("missing bag data"); return

    t_max = max(A["t_g"][-1], B["t_g"][-1])
    t_max = min(t_max, 70)

    fig = plt.figure(figsize=(17, 17))
    gs = fig.add_gridspec(6, 3, hspace=0.40, wspace=0.30)
    labels = ["x", "y", "z"]
    COL_COUNT_GT = "#3498db"
    COL_COUNT_EST = "#1f618d"
    COL_COV_GT  = "#27AE60"
    COL_COV_EST = "#196f3d"

    # row 0 — position
    for i, lbl in enumerate(labels):
        ax = fig.add_subplot(gs[0, i])
        ax.plot(A["t_g"], A["p_g"][:, i], color=COL_COUNT_GT, lw=1.4, label="count GT")
        ax.plot(A["t_e"], A["p_e"][:, i], color=COL_COUNT_EST, lw=1.0, ls="--", label="count OV")
        ax.plot(B["t_g"], B["p_g"][:, i], color=COL_COV_GT, lw=1.4, label="cov GT")
        ax.plot(B["t_e"], B["p_e"][:, i], color=COL_COV_EST, lw=1.0, ls="--", label="cov OV")
        ax.set_title(f"pos {lbl} [m]")
        ax.grid(True, alpha=0.3)
        ax.set_xlim(0, t_max)
        if i == 0: ax.legend(fontsize=8, loc="best")

    # row 1 — velocity
    for i, lbl in enumerate(labels):
        ax = fig.add_subplot(gs[1, i])
        ax.plot(A["t_g"], A["v_g"][:, i], color=COL_COUNT_GT, lw=1.2, label="count GT")
        ax.plot(A["t_e"], A["v_e"][:, i], color=COL_COUNT_EST, lw=0.9, ls="--", label="count OV")
        ax.plot(B["t_g"], B["v_g"][:, i], color=COL_COV_GT, lw=1.2, label="cov GT")
        ax.plot(B["t_e"], B["v_e"][:, i], color=COL_COV_EST, lw=0.9, ls="--", label="cov OV")
        ax.set_title(f"vel {lbl} [m/s]"); ax.grid(True, alpha=0.3)
        ax.set_xlim(0, t_max)

    # row 2 — σ_p per axis (cov vs count overlaid)
    for i, lbl in enumerate(labels):
        ax = fig.add_subplot(gs[2, i])
        ax.plot(A["t_e"], A["pstd"][:, i] * 100, color=COL_COUNT_EST, lw=1.6, label="count")
        ax.plot(B["t_e"], B["pstd"][:, i] * 100, color=COL_COV_EST, lw=1.6, label="cov")
        ax.set_title(f"σ_p {lbl} [cm]  (log)")
        ax.set_yscale("symlog", linthresh=0.5)
        ax.grid(True, alpha=0.3, which="both")
        ax.set_xlim(0, t_max)
        if i == 0: ax.legend(fontsize=9)

    # row 3 — σ_v per axis
    for i, lbl in enumerate(labels):
        ax = fig.add_subplot(gs[3, i])
        ax.plot(A["t_e"], A["vstd"][:, i] * 100, color=COL_COUNT_EST, lw=1.6, label="count")
        ax.plot(B["t_e"], B["vstd"][:, i] * 100, color=COL_COV_EST, lw=1.6, label="cov")
        ax.set_title(f"σ_v {lbl} [cm/s]  (log)")
        ax.set_yscale("symlog", linthresh=0.5)
        ax.grid(True, alpha=0.3, which="both")
        ax.set_xlim(0, t_max)

    # row 4 — yaw + err + |σ_p|
    ax = fig.add_subplot(gs[4, 0])
    ax.plot(A["t_g"], np.rad2deg(A["yaw_g"]), color=COL_COUNT_GT, lw=1.2, label="count GT")
    ax.plot(B["t_g"], np.rad2deg(B["yaw_g"]), color=COL_COV_GT, lw=1.2, label="cov GT")
    ax.set_title("yaw [deg]")
    ax.grid(True, alpha=0.3); ax.set_xlim(0, t_max); ax.legend(fontsize=9)

    ax = fig.add_subplot(gs[4, 1])
    if len(A["t_err"]):
        ax.plot(A["t_err"], A["err"] * 100, color=COL_COUNT_EST, lw=1.4, label="count")
    if len(B["t_err"]):
        ax.plot(B["t_err"], B["err"] * 100, color=COL_COV_EST, lw=1.4, label="cov")
    ax.set_title("|est − gt| [cm]")
    ax.set_yscale("log"); ax.grid(True, alpha=0.3, which="both")
    ax.set_xlim(0, t_max); ax.legend(fontsize=9)

    ax = fig.add_subplot(gs[4, 2])
    ax.plot(A["t_e"], np.linalg.norm(A["pstd"], axis=1) * 100, color=COL_COUNT_EST, lw=1.6, label="count")
    ax.plot(B["t_e"], np.linalg.norm(B["pstd"], axis=1) * 100, color=COL_COV_EST, lw=1.6, label="cov")
    ax.set_title("|σ_p| [cm]  (log)")
    ax.set_yscale("symlog", linthresh=0.5)
    ax.grid(True, alpha=0.3, which="both")
    ax.set_xlim(0, t_max); ax.legend(fontsize=9)

    # row 5 — XY traj overlay (top-down)
    ax = fig.add_subplot(gs[5, :])
    ax.plot(A["p_g"][:, 0], A["p_g"][:, 1], color=COL_COUNT_GT, lw=2, label="count GT")
    ax.plot(A["p_e"][:, 0], A["p_e"][:, 1], color=COL_COUNT_EST, lw=1.4, ls="--", label="count OV")
    ax.plot(B["p_g"][:, 0], B["p_g"][:, 1], color=COL_COV_GT, lw=2, label="cov GT")
    ax.plot(B["p_e"][:, 0], B["p_e"][:, 1], color=COL_COV_EST, lw=1.4, ls="--", label="cov OV")
    ax.set_aspect("equal"); ax.grid(True, alpha=0.3)
    ax.set_xlabel("x [m]"); ax.set_ylabel("y [m]")
    ax.set_title("top-down trajectory")
    ax.legend(fontsize=9, loc="best")

    fig.suptitle(
        f"State + filter σ — count baseline vs cov-A (map1 seed 0 aware)",
        fontsize=15, fontweight="bold", y=0.995)
    fig.savefig(out, dpi=130, bbox_inches="tight")
    plt.close(fig)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
