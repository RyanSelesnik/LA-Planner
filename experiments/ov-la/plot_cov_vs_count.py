#!/usr/bin/env python3
"""Compare cov-metric vs count-metric Sprint 1 pilots.

Usage:
    plot_cov_vs_count.py <out_dir> <cov_csv> <count_csv>
        <cov_bag_dir> <count_bag_dir>

Produces:
    rmse_box.png       RMSE box (goal-only) for each (metric x aware)
    success_rates.png  Success rate bars with Wilson 95% CI
    outcomes.png       Stacked outcome breakdown
    traj_aware.png     GT trajectory overlay, aware: cov (green) vs count (blue)
    summary.txt        stats + Mann-Whitney p-value
"""
import csv, glob, os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import rosbag


def wilson(p, n, z=1.96):
    if n == 0: return (0, 0)
    d = 1 + z*z/n
    c = (p + z*z/(2*n)) / d
    h = (z * np.sqrt(p*(1-p)/n + z*z/(4*n*n))) / d
    return (max(0, c-h), min(1, c+h))


def read_csv(p, label):
    rows = []
    with open(p) as f:
        for r in csv.DictReader(f):
            rows.append(dict(
                metric=label, seed=int(r["seed"]),
                aware=r["aware"] == "true",
                outcome=r["outcome"],
                success=int(r["success"]),
                mission_s=float(r["mission_s"]),
                rmse_cm=float(r["rmse_cm"]),
                max_err_cm=float(r["max_err_cm"]),
            ))
    return rows


def read_gt(bag, t_max=70):
    t, p, v = [], [], []
    with rosbag.Bag(bag) as b:
        for _, m, _ in b.read_messages(topics=["/visual_slam/odom"]):
            t.append(m.header.stamp.to_sec())
            pp = m.pose.pose.position
            vv = m.twist.twist.linear
            p.append([pp.x, pp.y, pp.z])
            v.append([vv.x, vv.y, vv.z])
    t = np.array(t); p = np.array(p); v = np.array(v)
    if len(t) == 0: return None, None
    # mission crop
    speed = np.linalg.norm(v, axis=1)
    moving = speed > 0.05
    if moving.any():
        i0 = np.argmax(moving)
        i1 = len(moving) - 1 - np.argmax(moving[::-1])
        t = t[i0:i1+1] - t[i0]; p = p[i0:i1+1]
    return t, p


def main():
    out = sys.argv[1]
    cov_csv = sys.argv[2]; count_csv = sys.argv[3]
    cov_dir = sys.argv[4]; count_dir = sys.argv[5]
    os.makedirs(out, exist_ok=True)

    rows = read_csv(cov_csv, "cov") + read_csv(count_csv, "count")

    # ------------- success rate -------------
    fig, ax = plt.subplots(figsize=(8, 5))
    labels, sr, errs, colors = [], [], [], []
    for metric in ["count", "cov"]:
        for aware in [True, False]:
            sub = [r for r in rows if r["metric"] == metric and r["aware"] == aware]
            n = len(sub); s = sum(r["success"] for r in sub)
            p = s / max(n, 1)
            lo, hi = wilson(p, n)
            labels.append(f"{metric}\n{'aware' if aware else 'unaware'}\n(n={n})")
            sr.append(p); errs.append((p - lo, hi - p))
            colors.append({"count": "#3498db", "cov": "#27AE60"}[metric] if aware else
                          {"count": "#85c1e9", "cov": "#a9dfbf"}[metric])
    err = np.array(errs).T
    x = np.arange(len(labels))
    ax.bar(x, sr, yerr=err, capsize=8, color=colors, alpha=0.8)
    ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=10)
    ax.set_ylabel("success rate"); ax.set_ylim(0, 1.05)
    for i, p in enumerate(sr):
        ax.text(i, p + 0.04, f"{p:.0%}", ha="center", fontweight="bold")
    ax.set_title("Success rate (with Wilson 95% CI) — map1")
    ax.grid(True, axis="y", alpha=0.3)
    fig.tight_layout(); fig.savefig(f"{out}/success_rates.png", dpi=140); plt.close(fig)

    # ------------- RMSE box (goal-only) -------------
    fig, ax = plt.subplots(figsize=(8, 5))
    data, labels = [], []
    for metric in ["count", "cov"]:
        for aware in [True, False]:
            sub = [r["rmse_cm"] for r in rows
                   if r["metric"] == metric and r["aware"] == aware and r["outcome"] == "goal"]
            data.append(sub); labels.append(f"{metric}\n{'aware' if aware else 'unaware'}\nn={len(sub)}")
    bp = ax.boxplot(data, tick_labels=labels, patch_artist=True, widths=0.5)
    for patch, c in zip(bp["boxes"], ["#3498db", "#85c1e9", "#27AE60", "#a9dfbf"]):
        patch.set_facecolor(c); patch.set_alpha(0.6)
    ax.set_ylabel("RMSE [cm]"); ax.set_title("RMSE — goal runs only")
    ax.grid(True, axis="y", alpha=0.3)
    fig.tight_layout(); fig.savefig(f"{out}/rmse_box.png", dpi=140); plt.close(fig)

    # ------------- outcomes stacked -------------
    fig, ax = plt.subplots(figsize=(8, 5))
    outcomes = ["goal", "task_fail", "divergence", "wiring_fail", "timeout"]
    cols = {"goal": "#27AE60", "task_fail": "#E67E22",
            "divergence": "#C0392B", "wiring_fail": "#95A5A6", "timeout": "#7F8C8D"}
    keys, x_idx = [], []
    for metric in ["count", "cov"]:
        for aware in [True, False]:
            keys.append((metric, aware))
    bottoms = np.zeros(len(keys))
    for o in outcomes:
        vals = []
        for metric, aware in keys:
            vals.append(sum(1 for r in rows
                            if r["metric"] == metric and r["aware"] == aware and r["outcome"] == o))
        ax.bar(np.arange(len(keys)), vals, bottom=bottoms, label=o, color=cols[o])
        bottoms += vals
    ax.set_xticks(np.arange(len(keys)))
    ax.set_xticklabels([f"{m}\n{'aware' if a else 'unaware'}" for m, a in keys])
    ax.set_ylabel("trials"); ax.set_title("Outcome breakdown")
    ax.legend(fontsize=9); ax.grid(True, axis="y", alpha=0.3)
    fig.tight_layout(); fig.savefig(f"{out}/outcomes.png", dpi=140); plt.close(fig)

    # ------------- trajectory overlay (aware only) -------------
    fig, ax = plt.subplots(figsize=(8, 8))
    n_cov, n_count = 0, 0
    for r in rows:
        if not r["aware"]: continue
        d = cov_dir if r["metric"] == "cov" else count_dir
        bag = f"{d}/map1_s{r['seed']}_aware-true.bag"
        if not os.path.exists(bag): continue
        t, p = read_gt(bag)
        if t is None or len(p) < 10: continue
        if r["metric"] == "cov":
            ax.plot(p[:, 0], p[:, 1], "#27AE60", lw=1.4, alpha=0.55)
            n_cov += 1
        else:
            ax.plot(p[:, 0], p[:, 1], "#3498db", lw=1.4, alpha=0.45)
            n_count += 1
    ax.plot([], [], "#3498db", lw=2.5, label=f"count-aware (n={n_count})")
    ax.plot([], [], "#27AE60", lw=2.5, label=f"cov-aware (n={n_cov})")
    ax.set_aspect("equal"); ax.grid(True, alpha=0.3)
    ax.set_xlabel("x [m]"); ax.set_ylabel("y [m]")
    ax.set_title("GT trajectories — aware runs, count (blue) vs cov (green)")
    ax.legend(); fig.tight_layout(); fig.savefig(f"{out}/traj_aware.png", dpi=140); plt.close(fig)

    # ------------- summary text -------------
    lines = []
    lines.append("map1 sprint 1 pilot — cov vs count\n")
    for metric in ["count", "cov"]:
        for aware in [True, False]:
            sub = [r for r in rows if r["metric"] == metric and r["aware"] == aware]
            n = len(sub); s = sum(r["success"] for r in sub)
            p = s / max(n, 1); lo, hi = wilson(p, n)
            goals = [r["rmse_cm"] for r in sub if r["outcome"] == "goal"]
            lines.append(f"{metric:5s} {'aware' if aware else 'unaware':7s} n={n:3d}  "
                         f"success {s}/{n} = {p:.0%}  Wilson95 [{lo:.0%}, {hi:.0%}]  "
                         f"RMSE_goal n={len(goals)} median={np.median(goals) if goals else float('nan'):.2f} cm  "
                         f"mean={np.mean(goals) if goals else float('nan'):.2f}±{np.std(goals) if goals else float('nan'):.2f}")
    # Mann-Whitney on aware-goal RMSE
    try:
        from scipy.stats import mannwhitneyu
        a = [r["rmse_cm"] for r in rows if r["metric"]=="cov" and r["aware"] and r["outcome"]=="goal"]
        b = [r["rmse_cm"] for r in rows if r["metric"]=="count" and r["aware"] and r["outcome"]=="goal"]
        if len(a) >= 2 and len(b) >= 2:
            stat, pv = mannwhitneyu(a, b, alternative="two-sided")
            lines.append(f"\nMann-Whitney aware-goal RMSE cov vs count: U={stat:.1f}  p={pv:.4f}")
    except ImportError:
        lines.append("\n(scipy missing for Mann-Whitney)")

    with open(f"{out}/summary.txt", "w") as f:
        f.write("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
