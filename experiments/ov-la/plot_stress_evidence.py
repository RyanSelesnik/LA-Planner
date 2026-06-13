#!/usr/bin/env python3
"""Multi-panel evidence dashboard: count vs cov on stress_cluster.

Generates:
  evidence_summary.png   - boxplots + outcome bars + RMSE/max scatter
  evidence_per_seed.png  - 5x2 grid of err vs time per seed, count vs cov
  evidence_traj_grid.png - 5x2 grid of top-down trajectories per seed
  evidence_sigma_seed.png - 5x1 grid of |sigma_p| per seed overlay
"""
import csv, os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import rosbag

DIR = "/tmp/ov_trials/stress_v3"
COUNT_CSV = f"{DIR}/results_count.csv"
COV_CSV   = f"{DIR}/results_cov.csv"


def read_odom(bag, topic):
    t, p, v, q, pc = [], [], [], [], []
    with rosbag.Bag(bag) as b:
        for _, m, _ in b.read_messages(topics=[topic]):
            t.append(m.header.stamp.to_sec())
            pp = m.pose.pose.position; vv = m.twist.twist.linear
            qq = m.pose.pose.orientation
            p.append([pp.x, pp.y, pp.z]); v.append([vv.x, vv.y, vv.z])
            q.append([qq.w, qq.x, qq.y, qq.z])
            P = np.array(m.pose.covariance).reshape(6, 6)
            pc.append([P[0,0], P[1,1], P[2,2]])
    return (np.array(t), np.array(p), np.array(v), np.array(q),
            np.sqrt(np.maximum(np.array(pc), 0)))


def read_err(bag):
    t, x = [], []
    with rosbag.Bag(bag) as b:
        for _, m, _t in b.read_messages(topics=["/ov_la/err_norm"]):
            t.append(_t.to_sec()); x.append(m.data)
    return np.array(t), np.array(x)


def load_one(bag):
    if not os.path.exists(bag): return None
    t_g, p_g, v_g, q_g, _ = read_odom(bag, "/visual_slam/odom")
    t_e, p_e, v_e, q_e, pstd = read_odom(bag, "/ov_msckf/odom_world")
    t_err, err = read_err(bag)
    if not len(t_g) or not len(t_e): return None
    t0 = t_g[0]
    return dict(
        t_g=t_g - t0, p_g=p_g,
        t_e=t_e - t0, p_e=p_e, pstd=pstd,
        t_err=(t_err - t_err[0]) if len(t_err) else t_err, err=err,
    )


def load_set(suffix):
    runs = {}
    for seed in range(5):
        bag = f"{DIR}/stress_cluster_s{seed}_aware-true_{suffix}.bag"
        d = load_one(bag)
        if d is not None: runs[seed] = d
    return runs


def parse_csv(path):
    out = {}
    with open(path) as f:
        for r in csv.DictReader(f):
            if r["aware"] != "true": continue
            out[int(r["seed"])] = dict(
                outcome=r["outcome"],
                rmse=float(r["rmse_cm"]) if r["rmse_cm"] else float("nan"),
                max_err=float(r["max_err_cm"]) if r["max_err_cm"] else float("nan"),
                mission=float(r["mission_s"]) if r["mission_s"] else float("nan"),
            )
    return out


def fig_summary(count_runs, cov_runs, count_meta, cov_meta, out):
    fig, axes = plt.subplots(1, 3, figsize=(18, 6))

    # 1. RMSE + max boxplots
    ax = axes[0]
    count_rmse = [count_meta[s]["rmse"] for s in count_meta]
    cov_rmse   = [cov_meta[s]["rmse"]   for s in cov_meta]
    count_max  = [count_meta[s]["max_err"] for s in count_meta]
    cov_max    = [cov_meta[s]["max_err"]   for s in cov_meta]
    pos = [1, 2, 4, 5]
    bp = ax.boxplot([count_rmse, cov_rmse, count_max, cov_max],
                    positions=pos, widths=0.65, patch_artist=True,
                    medianprops=dict(color="k", lw=2))
    for patch, color in zip(bp["boxes"], ["#1f618d", "#196f3d", "#1f618d", "#196f3d"]):
        patch.set_facecolor(color); patch.set_alpha(0.65)
    for i, vals in enumerate([count_rmse, cov_rmse, count_max, cov_max]):
        for v in vals:
            ax.plot(pos[i] + np.random.uniform(-0.12, 0.12), v, "o",
                    color="black", ms=5, alpha=0.55)
    ax.set_xticks([1.5, 4.5]); ax.set_xticklabels(["RMSE", "max err"])
    ax.set_ylabel("error [cm]"); ax.grid(True, alpha=0.3)
    ax.set_title("Error distribution (N=5 each)")
    ax.axhline(100, ls=":", color="red", lw=1, label="em-stop threshold")
    from matplotlib.patches import Patch
    leg = [Patch(facecolor="#1f618d", alpha=0.65, label="count"),
           Patch(facecolor="#196f3d", alpha=0.65, label="cov-A")]
    ax.legend(handles=leg + [plt.Line2D([0],[0], ls=":", color="red", label="em-stop")],
              fontsize=10)

    # 2. outcome breakdown
    ax = axes[1]
    out_labels = ["goal", "task_fail", "divergence", "timeout", "crashed"]
    count_out = {o: 0 for o in out_labels}
    cov_out   = {o: 0 for o in out_labels}
    for s, r in count_meta.items(): count_out[r["outcome"]] = count_out.get(r["outcome"], 0) + 1
    for s, r in cov_meta.items():   cov_out[r["outcome"]]   = cov_out.get(r["outcome"], 0) + 1
    x = np.arange(len(out_labels))
    w = 0.38
    ax.bar(x - w/2, [count_out[o] for o in out_labels], w, color="#1f618d", label="count")
    ax.bar(x + w/2, [cov_out[o]   for o in out_labels], w, color="#196f3d", label="cov-A")
    ax.set_xticks(x); ax.set_xticklabels(out_labels, rotation=20)
    ax.set_ylabel("# seeds (of 5)"); ax.grid(True, alpha=0.3, axis="y")
    ax.set_title("Outcomes — aware=true")
    ax.legend(fontsize=10)

    # 3. RMSE vs mission_s scatter
    ax = axes[2]
    cm = [count_meta[s]["mission"] for s in count_meta]
    co = [cov_meta[s]["mission"]   for s in cov_meta]
    ax.scatter(cm, count_rmse, s=110, c="#1f618d", label="count", alpha=0.85, edgecolor="k")
    ax.scatter(co, cov_rmse,   s=110, c="#196f3d", label="cov-A", alpha=0.85, edgecolor="k")
    ax.set_xlabel("mission duration [s]"); ax.set_ylabel("RMSE [cm]")
    ax.grid(True, alpha=0.3); ax.set_title("RMSE vs mission length")
    ax.legend(fontsize=10)

    fig.suptitle("stress_cluster — aware-true summary (N=5)",
                 fontsize=14, fontweight="bold")
    fig.tight_layout(rect=(0,0,1,0.95))
    fig.savefig(out, dpi=130, bbox_inches="tight")
    plt.close(fig)
    print(f"wrote {out}")


def fig_per_seed_err(count_runs, cov_runs, out):
    fig, axes = plt.subplots(5, 1, figsize=(13, 14), sharex=True)
    for seed in range(5):
        ax = axes[seed]
        if seed in count_runs:
            r = count_runs[seed]
            if len(r["t_err"]):
                ax.plot(r["t_err"], r["err"]*100, color="#1f618d", lw=1.8, label=f"count")
        if seed in cov_runs:
            r = cov_runs[seed]
            if len(r["t_err"]):
                ax.plot(r["t_err"], r["err"]*100, color="#196f3d", lw=1.8, label=f"cov-A")
        ax.axhline(100, ls=":", color="red", alpha=0.6, lw=1)
        ax.set_yscale("symlog", linthresh=1)
        ax.set_ylabel("|est-gt| [cm]"); ax.grid(True, alpha=0.3, which="both")
        ax.set_title(f"seed {seed}")
        if seed == 0: ax.legend(fontsize=10)
    axes[-1].set_xlabel("t [s]")
    fig.suptitle("Per-seed |est − gt| over time — stress_cluster aware",
                 fontsize=14, fontweight="bold")
    fig.tight_layout(rect=(0,0,1,0.97))
    fig.savefig(out, dpi=130, bbox_inches="tight")
    plt.close(fig)
    print(f"wrote {out}")


def fig_traj_grid(count_runs, cov_runs, out):
    fig, axes = plt.subplots(2, 5, figsize=(20, 9))
    cluster_xy = (3, -3)
    start, goal = (-13, 13), (10, -10)
    for row, (runs, color_gt, color_est, name) in enumerate([
        (count_runs, "#3498db", "#1f618d", "count"),
        (cov_runs,   "#27AE60", "#196f3d", "cov-A"),
    ]):
        for seed in range(5):
            ax = axes[row, seed]
            ax.add_patch(plt.Circle(cluster_xy, 0.6, color="red", alpha=0.25,
                                    label="cluster" if seed == 0 else None))
            ax.plot([start[0], goal[0]], [start[1], goal[1]], "k:", lw=1, alpha=0.5)
            ax.scatter(*start, marker="^", c="blue", s=100, zorder=5, edgecolor="k")
            ax.scatter(*goal,  marker="*", c="orange", s=130, zorder=5, edgecolor="k")
            if seed in runs:
                r = runs[seed]
                ax.plot(r["p_g"][:,0], r["p_g"][:,1], color=color_gt, lw=2, label="GT")
                ax.plot(r["p_e"][:,0], r["p_e"][:,1], color=color_est, lw=1.2, ls="--", label="OV est")
            ax.set_xlim(-15, 15); ax.set_ylim(-15, 15)
            ax.set_aspect("equal"); ax.grid(True, alpha=0.3)
            ax.set_title(f"{name} seed {seed}", fontsize=10)
            if seed == 0 and row == 0: ax.legend(fontsize=7, loc="lower left")
    fig.suptitle("Top-down trajectory grid — stress_cluster aware",
                 fontsize=14, fontweight="bold")
    fig.tight_layout(rect=(0,0,1,0.97))
    fig.savefig(out, dpi=130, bbox_inches="tight")
    plt.close(fig)
    print(f"wrote {out}")


def fig_sigma_per_seed(count_runs, cov_runs, out):
    fig, axes = plt.subplots(5, 1, figsize=(13, 14), sharex=True)
    for seed in range(5):
        ax = axes[seed]
        if seed in count_runs:
            r = count_runs[seed]
            sp = np.linalg.norm(r["pstd"], axis=1) * 100
            ax.plot(r["t_e"], sp, color="#1f618d", lw=1.8, label="count")
        if seed in cov_runs:
            r = cov_runs[seed]
            sp = np.linalg.norm(r["pstd"], axis=1) * 100
            ax.plot(r["t_e"], sp, color="#196f3d", lw=1.8, label="cov-A")
        ax.set_yscale("symlog", linthresh=0.5)
        ax.set_ylabel("|σ_p| [cm]"); ax.grid(True, alpha=0.3, which="both")
        ax.set_title(f"seed {seed}")
        if seed == 0: ax.legend(fontsize=10)
    axes[-1].set_xlabel("t [s]")
    fig.suptitle("Per-seed filter |σ_p| over time — stress_cluster aware",
                 fontsize=14, fontweight="bold")
    fig.tight_layout(rect=(0,0,1,0.97))
    fig.savefig(out, dpi=130, bbox_inches="tight")
    plt.close(fig)
    print(f"wrote {out}")


def main():
    print("loading...")
    count_runs = load_set("count")
    cov_runs   = load_set("cov")
    count_meta = parse_csv(COUNT_CSV)
    cov_meta   = parse_csv(COV_CSV)
    print(f"count loaded {len(count_runs)}/5, cov loaded {len(cov_runs)}/5")
    fig_summary(count_runs, cov_runs, count_meta, cov_meta,
                f"{DIR}/evidence_summary.png")
    fig_per_seed_err(count_runs, cov_runs, f"{DIR}/evidence_per_seed_err.png")
    fig_traj_grid(count_runs, cov_runs, f"{DIR}/evidence_traj_grid.png")
    fig_sigma_per_seed(count_runs, cov_runs, f"{DIR}/evidence_sigma_per_seed.png")


if __name__ == "__main__":
    main()
