#!/usr/bin/env python3
"""Overlay all per-run state + covariance time-series for a campaign.

Stacks every same-seed run's full state on common time axes, with light
individual traces and bold per-condition medians. Compares aware vs unaware
on the same axes.

Usage:
    plot_states_overlay.py <out.png> <results.csv> <bag_dir> [t_max]
"""
import csv, glob, os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import rosbag

GT = "/visual_slam/odom"
EST = "/ov_msckf/odom_world"
ERR = "/ov_la/err_norm"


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
            pcov.append([P[0,0], P[1,1], P[2,2]])
            vcov.append([V[0,0], V[1,1], V[2,2]])
    return (np.array(t), np.array(p), np.array(v), np.array(q),
            np.sqrt(np.maximum(np.array(pcov), 0)),
            np.sqrt(np.maximum(np.array(vcov), 0)))


def read_err(bag):
    t, x = [], []
    with rosbag.Bag(bag) as b:
        for _, m, _t in b.read_messages(topics=[ERR]):
            t.append(_t.to_sec()); x.append(m.data)
    return np.array(t), np.array(x)


def yaw_from_quat(q):
    w, x, y, z = q[..., 0], q[..., 1], q[..., 2], q[..., 3]
    return np.arctan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


def load_condition(rows, bag_dir, cond_val, t_max):
    """Return dict: {series_name: list of (t, y) per-run}"""
    runs = []
    for r in rows:
        if r["aware"] != cond_val: continue
        seed = int(r["seed"])
        bag = f"{bag_dir}/map1_s{seed}_aware-{cond_val}.bag"
        if not os.path.exists(bag): continue
        t_g, p_g, v_g, _, _, _ = read_odom_full(bag, GT)
        t_e, p_e, v_e, q_e, pstd, vstd = read_odom_full(bag, EST)
        t_err, err = read_err(bag)
        if not len(t_g) or not len(t_e): continue
        t0 = t_g[0]
        runs.append(dict(
            t_g=t_g - t0,  p_g=p_g,  v_g=v_g,
            t_e=t_e - t0,  p_e=p_e,  v_e=v_e,
            yaw_e=yaw_from_quat(q_e),
            pstd=pstd, vstd=vstd,
            t_err=(t_err - t_err[0]) if len(t_err) else t_err, err=err,
        ))
    return runs


def interp_to_grid(runs, t_key, y_key, t_grid):
    out = []
    for r in runs:
        t = r[t_key]; y = r[y_key]
        if len(t) == 0: continue
        # only interpolate within run's own t range; pad with NaN outside
        y_grid = np.interp(t_grid, t, y, left=np.nan, right=np.nan)
        out.append(y_grid)
    if not out: return None
    return np.array(out)


def plot_overlay(ax, aware_runs, unaware_runs, t_key, y_key, t_grid, title, ylabel,
                 ylog=False, ax_idx=None, value_fn=None):
    """Plot light individual traces + bold medians for both conditions."""
    for color, alpha, runs, lbl in [("#9be5b1", 0.7, aware_runs, "aware"),
                                    ("#f4b7af", 0.6, unaware_runs, "unaware")]:
        for r in runs:
            t = r[t_key]; y = r[y_key]
            if len(t) == 0: continue
            if value_fn is not None:
                yv = value_fn(y, ax_idx)
            elif y.ndim == 2:
                yv = y[:, ax_idx]
            else:
                yv = y
            ax.plot(t, yv, color=color, lw=0.9, alpha=alpha)
    for color, runs, lbl in [("#1e8449", aware_runs, "aware median"),
                             ("#922b21", unaware_runs, "unaware median")]:
        y_key2 = y_key
        ys = []
        for r in runs:
            t = r[t_key]; y = r[y_key]
            if len(t) == 0: continue
            if value_fn is not None:
                yv = value_fn(y, ax_idx)
            elif y.ndim == 2:
                yv = y[:, ax_idx]
            else:
                yv = y
            yg = np.interp(t_grid, t, yv, left=np.nan, right=np.nan)
            ys.append(yg)
        if ys:
            med = np.nanmedian(np.array(ys), axis=0)
            ax.plot(t_grid, med, color=color, lw=2.5, label=lbl)
    ax.set_title(title)
    ax.set_ylabel(ylabel)
    ax.grid(True, alpha=0.3, which="both")
    if ylog: ax.set_yscale("symlog", linthresh=0.5)


def main():
    out_path = sys.argv[1]
    csv_path = sys.argv[2]
    bag_dir = sys.argv[3]
    t_max = float(sys.argv[4]) if len(sys.argv) > 4 else 60.0

    rows = []
    with open(csv_path) as f:
        for row in csv.DictReader(f):
            rows.append(row)

    aware = load_condition(rows, bag_dir, "true", t_max)
    unaware = load_condition(rows, bag_dir, "false", t_max)
    print(f"aware runs loaded: {len(aware)}, unaware: {len(unaware)}")

    t_grid = np.linspace(0, t_max, 600)

    fig, axes = plt.subplots(5, 3, figsize=(17, 18), sharex=True)

    # Row 0: GT position xyz
    for i, lbl in enumerate(["x", "y", "z"]):
        plot_overlay(axes[0, i], aware, unaware, "t_g", "p_g", t_grid,
                     f"GT position {lbl} [m]", f"p_{lbl} [m]", ax_idx=i)

    # Row 1: GT velocity xyz
    for i, lbl in enumerate(["x", "y", "z"]):
        plot_overlay(axes[1, i], aware, unaware, "t_g", "v_g", t_grid,
                     f"GT velocity {lbl} [m/s]", f"v_{lbl} [m/s]", ax_idx=i)

    # Row 2: σ_p per axis
    for i, lbl in enumerate(["x", "y", "z"]):
        plot_overlay(axes[2, i], aware, unaware, "t_e", "pstd", t_grid,
                     f"σ_position {lbl} [cm]", f"σ_p{lbl} [cm]",
                     ax_idx=i, ylog=True,
                     value_fn=lambda y, ax_idx: y[:, ax_idx] * 100)

    # Row 3: σ_v per axis
    for i, lbl in enumerate(["x", "y", "z"]):
        plot_overlay(axes[3, i], aware, unaware, "t_e", "vstd", t_grid,
                     f"σ_velocity {lbl} [cm/s]", f"σ_v{lbl} [cm/s]",
                     ax_idx=i, ylog=True,
                     value_fn=lambda y, ax_idx: y[:, ax_idx] * 100)

    # Row 4: yaw, err, σ_p_norm
    plot_overlay(axes[4, 0], aware, unaware, "t_e", "yaw_e", t_grid,
                 "OV yaw [deg]", "yaw [deg]",
                 value_fn=lambda y, _: np.rad2deg(y))
    plot_overlay(axes[4, 1], aware, unaware, "t_err", "err", t_grid,
                 "|est − gt| [cm]", "err [cm]", ylog=True,
                 value_fn=lambda y, _: y * 100)
    plot_overlay(axes[4, 2], aware, unaware, "t_e", "pstd", t_grid,
                 "|σ_p_norm| [cm]", "|σ_p| [cm]", ylog=True,
                 value_fn=lambda y, _: np.linalg.norm(y, axis=1) * 100)

    for ax in axes[-1]:
        ax.set_xlabel("t [s]")
        ax.set_xlim(0, t_max)

    # Single shared legend
    handles, labels = axes[0, 0].get_legend_handles_labels()
    if handles:
        fig.legend(handles, labels, loc="upper center", ncol=2, fontsize=11,
                   frameon=False, bbox_to_anchor=(0.5, 0.985))

    fig.suptitle(f"map1 N={len(aware)} — all states + covariance "
                 f"(light = individual runs, bold = median)",
                 fontsize=14, fontweight="bold", y=0.995)
    fig.tight_layout(rect=(0, 0, 1, 0.965))
    fig.savefig(out_path, dpi=130, bbox_inches="tight")
    plt.close(fig)
    print(f"wrote {out_path}")


if __name__ == "__main__":
    main()
