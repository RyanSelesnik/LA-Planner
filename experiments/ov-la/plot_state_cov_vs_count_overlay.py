#!/usr/bin/env python3
"""Cov vs count: N-seed overlay with bold median + IQR band per state.

Usage:
    plot_state_cov_vs_count_overlay.py <out.png>
        <count_dir> <count_results.csv>
        <cov_dir>   <cov_results.csv>
        [t_max=60]
"""
import csv, os, sys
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


def load_one(bag):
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


def load_aware(bag_dir, csv_path):
    runs = []
    with open(csv_path) as f:
        for r in csv.DictReader(f):
            if r["aware"] != "true": continue
            seed = int(r["seed"])
            bag = f"{bag_dir}/map1_s{seed}_aware-true.bag"
            if not os.path.exists(bag): continue
            d = load_one(bag)
            if d is not None: runs.append(d)
    return runs


def interp_grid(runs, t_key, y_key, ax_idx, t_grid, value_fn=None):
    out = []
    for r in runs:
        t = r[t_key]
        y = r[y_key]
        if len(t) == 0: continue
        if value_fn is not None:
            yv = value_fn(y, ax_idx)
        elif y.ndim == 2:
            yv = y[:, ax_idx]
        else:
            yv = y
        yg = np.interp(t_grid, t, yv, left=np.nan, right=np.nan)
        out.append(yg)
    return np.array(out) if out else None


def overlay(ax, runs_a, runs_b, t_key, y_key, t_grid, title, ylabel,
            ax_idx=0, value_fn=None, ylog=False):
    for runs, color_light, color_bold, alpha, lbl in [
        (runs_a, "#aed6f1", "#1f618d", 0.55, "count"),
        (runs_b, "#a9dfbf", "#196f3d", 0.55, "cov"),
    ]:
        for r in runs:
            t = r[t_key]
            y = r[y_key]
            if len(t) == 0: continue
            if value_fn is not None:
                yv = value_fn(y, ax_idx)
            elif y.ndim == 2:
                yv = y[:, ax_idx]
            else:
                yv = y
            ax.plot(t, yv, color=color_light, lw=0.7, alpha=alpha)
    for runs, color_bold, lbl in [
        (runs_a, "#1f618d", "count median"),
        (runs_b, "#196f3d", "cov median"),
    ]:
        ys = interp_grid(runs, t_key, y_key, ax_idx, t_grid, value_fn)
        if ys is None or ys.size == 0: continue
        med = np.nanmedian(ys, axis=0)
        q1 = np.nanpercentile(ys, 25, axis=0)
        q3 = np.nanpercentile(ys, 75, axis=0)
        ax.fill_between(t_grid, q1, q3, color=color_bold, alpha=0.18, linewidth=0)
        ax.plot(t_grid, med, color=color_bold, lw=2.4, label=lbl)
    ax.set_title(title); ax.set_ylabel(ylabel)
    ax.grid(True, alpha=0.3, which="both")
    if ylog: ax.set_yscale("symlog", linthresh=0.5)


def main():
    out_path = sys.argv[1]
    count_dir = sys.argv[2]; count_csv = sys.argv[3]
    cov_dir   = sys.argv[4]; cov_csv   = sys.argv[5]
    t_max = float(sys.argv[6]) if len(sys.argv) > 6 else 60.0

    count_runs = load_aware(count_dir, count_csv)
    cov_runs   = load_aware(cov_dir,   cov_csv)
    print(f"count aware n={len(count_runs)}, cov aware n={len(cov_runs)}")

    t_grid = np.linspace(0, t_max, 600)

    fig, axes = plt.subplots(5, 3, figsize=(17, 18), sharex=True)

    # row 0: GT position
    for i, lbl in enumerate(["x", "y", "z"]):
        overlay(axes[0, i], count_runs, cov_runs, "t_g", "p_g", t_grid,
                f"GT position {lbl} [m]", f"p_{lbl}", ax_idx=i)

    # row 1: GT velocity
    for i, lbl in enumerate(["x", "y", "z"]):
        overlay(axes[1, i], count_runs, cov_runs, "t_g", "v_g", t_grid,
                f"GT velocity {lbl} [m/s]", f"v_{lbl}", ax_idx=i)

    # row 2: σ_p per axis (log)
    for i, lbl in enumerate(["x", "y", "z"]):
        overlay(axes[2, i], count_runs, cov_runs, "t_e", "pstd", t_grid,
                f"σ_position {lbl} [cm]  (log)", f"σ_p{lbl}", ax_idx=i,
                value_fn=lambda y, ax_idx: y[:, ax_idx] * 100, ylog=True)

    # row 3: σ_v per axis (log)
    for i, lbl in enumerate(["x", "y", "z"]):
        overlay(axes[3, i], count_runs, cov_runs, "t_e", "vstd", t_grid,
                f"σ_velocity {lbl} [cm/s]  (log)", f"σ_v{lbl}", ax_idx=i,
                value_fn=lambda y, ax_idx: y[:, ax_idx] * 100, ylog=True)

    # row 4: yaw + err + |σ_p|
    overlay(axes[4, 0], count_runs, cov_runs, "t_e", "yaw_e", t_grid,
            "OV yaw [deg]", "yaw [deg]",
            value_fn=lambda y, _: np.rad2deg(y))
    overlay(axes[4, 1], count_runs, cov_runs, "t_err", "err", t_grid,
            "|est − gt| [cm]  (log)", "err [cm]",
            value_fn=lambda y, _: y * 100, ylog=True)
    overlay(axes[4, 2], count_runs, cov_runs, "t_e", "pstd", t_grid,
            "|σ_p| [cm]  (log)", "|σ_p|",
            value_fn=lambda y, _: np.linalg.norm(y, axis=1) * 100, ylog=True)

    for ax in axes[-1]:
        ax.set_xlabel("t [s]")
        ax.set_xlim(0, t_max)

    # Single shared legend
    handles, labels = axes[0, 0].get_legend_handles_labels()
    if handles:
        fig.legend(handles, labels, loc="upper center", ncol=2, fontsize=12,
                   frameon=False, bbox_to_anchor=(0.5, 0.985))

    fig.suptitle(
        f"State + σ — count baseline (n={len(count_runs)}) vs cov-A (n={len(cov_runs)}) — map1 aware\n"
        "light = per-run trace · bold = median · band = IQR",
        fontsize=14, fontweight="bold", y=0.997)
    fig.tight_layout(rect=(0, 0, 1, 0.964))
    fig.savefig(out_path, dpi=130, bbox_inches="tight")
    plt.close(fig)
    print(f"wrote {out_path}")


if __name__ == "__main__":
    main()
