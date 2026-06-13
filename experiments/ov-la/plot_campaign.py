#!/usr/bin/env python3
"""Per-map A/B campaign visualisation.

Usage:
    plot_campaign.py <results.csv> <out_dir>

Reads the trial_metrics CSV (header: map,seed,aware,outcome,success,
mission_s,rmse_cm,max_err_cm,err_end_cm,sigma_ratio,note) and writes:

  outcomes_stacked.png    stacked bar of outcome categories per condition
  success_rate.png        success rate + Wilson 95% CI per condition
  rmse_box.png            RMSE distribution (goal runs only)
  mission_s_box.png       mission duration distribution (goal runs only)
  summary.txt             stats + Mann-Whitney p-value for aware vs unaware RMSE
"""
import csv, os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

try:
    from scipy.stats import mannwhitneyu, beta
    HAVE_SCIPY = True
except ImportError:
    HAVE_SCIPY = False


def wilson_interval(p, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = (z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / denom
    return (max(0, center - half), min(1, center + half))


def main():
    csv_path = sys.argv[1]
    out_dir = sys.argv[2]
    os.makedirs(out_dir, exist_ok=True)

    rows = []
    with open(csv_path) as f:
        r = csv.DictReader(f)
        for row in r:
            try:
                row["seed"] = int(row["seed"])
                row["aware"] = row["aware"] == "true"
                row["success"] = int(row["success"])
                row["mission_s"] = float(row["mission_s"])
                row["rmse_cm"] = float(row["rmse_cm"])
                row["max_err_cm"] = float(row["max_err_cm"])
                rows.append(row)
            except Exception:
                continue

    if not rows:
        print("no rows"); return

    conds = [("aware", True), ("unaware", False)]
    outcomes = ["goal", "task_fail", "divergence", "wiring_fail", "timeout"]
    colors = {"goal": "#27AE60", "task_fail": "#E67E22",
              "divergence": "#C0392B", "wiring_fail": "#95A5A6",
              "timeout": "#7F8C8D"}

    # ---- outcomes stacked ----
    fig, ax = plt.subplots(figsize=(7, 5))
    counts = {c: {o: 0 for o in outcomes} for c, _ in conds}
    for row in rows:
        c = "aware" if row["aware"] else "unaware"
        o = row["outcome"]
        if o not in counts[c]:
            counts[c][o] = 0
        counts[c][o] += 1
    bottom = np.zeros(len(conds))
    x = np.arange(len(conds))
    for o in outcomes:
        vals = [counts[c][o] for c, _ in conds]
        ax.bar(x, vals, bottom=bottom, label=o, color=colors[o])
        bottom += vals
    ax.set_xticks(x); ax.set_xticklabels([c for c, _ in conds])
    ax.set_ylabel("trial count")
    ax.set_title(f"Outcome breakdown — {rows[0]['map']} (N={len(rows)//2})")
    ax.legend(loc="upper right", fontsize=9)
    ax.grid(True, axis="y", alpha=0.3)
    fig.tight_layout(); fig.savefig(f"{out_dir}/outcomes_stacked.png", dpi=140)
    plt.close(fig)

    # ---- success rate + Wilson CI ----
    fig, ax = plt.subplots(figsize=(7, 5))
    sr_means, sr_ci = [], []
    for c, _ in conds:
        sub = [r for r in rows if (r["aware"] == (c == "aware"))]
        n = len(sub)
        s = sum(r["success"] for r in sub)
        p = s / max(n, 1)
        lo, hi = wilson_interval(p, n)
        sr_means.append(p)
        sr_ci.append((p - lo, hi - p))
        print(f"{c}: {s}/{n} = {p:.2%}  Wilson 95% [{lo:.2%}, {hi:.2%}]")
    err = np.array(sr_ci).T
    bars = ax.bar(x, sr_means, yerr=err, capsize=8,
                  color=["#27AE60", "#C0392B"], alpha=0.75)
    ax.set_xticks(x); ax.set_xticklabels([c for c, _ in conds])
    ax.set_ylabel("success rate")
    ax.set_ylim(0, 1)
    ax.set_title(f"Success rate ± Wilson 95% CI — {rows[0]['map']}")
    for i, p in enumerate(sr_means):
        ax.text(i, p + 0.03, f"{p:.0%}", ha="center", fontsize=11, fontweight="bold")
    ax.grid(True, axis="y", alpha=0.3)
    fig.tight_layout(); fig.savefig(f"{out_dir}/success_rate.png", dpi=140)
    plt.close(fig)

    # ---- RMSE box (goal only) ----
    fig, ax = plt.subplots(figsize=(7, 5))
    data, labels = [], []
    for c, val in conds:
        sub = [r["rmse_cm"] for r in rows
               if r["aware"] == val and r["outcome"] == "goal"]
        data.append(sub); labels.append(f"{c}\n(n={len(sub)})")
    bp = ax.boxplot(data, labels=labels, patch_artist=True, widths=0.4)
    for patch, color in zip(bp["boxes"], ["#27AE60", "#C0392B"]):
        patch.set_facecolor(color); patch.set_alpha(0.5)
    ax.set_ylabel("RMSE [cm]")
    ax.set_title(f"RMSE (goal runs only) — {rows[0]['map']}")
    ax.grid(True, axis="y", alpha=0.3)
    fig.tight_layout(); fig.savefig(f"{out_dir}/rmse_box.png", dpi=140)
    plt.close(fig)

    # ---- mission_s box (goal only) ----
    fig, ax = plt.subplots(figsize=(7, 5))
    data, labels = [], []
    for c, val in conds:
        sub = [r["mission_s"] for r in rows
               if r["aware"] == val and r["outcome"] == "goal"]
        data.append(sub); labels.append(f"{c}\n(n={len(sub)})")
    bp = ax.boxplot(data, labels=labels, patch_artist=True, widths=0.4)
    for patch, color in zip(bp["boxes"], ["#27AE60", "#C0392B"]):
        patch.set_facecolor(color); patch.set_alpha(0.5)
    ax.set_ylabel("mission_s [s]")
    ax.set_title(f"Mission duration (goal runs only) — {rows[0]['map']}")
    ax.grid(True, axis="y", alpha=0.3)
    fig.tight_layout(); fig.savefig(f"{out_dir}/mission_s_box.png", dpi=140)
    plt.close(fig)

    # ---- summary text ----
    lines = []
    lines.append(f"Campaign: map={rows[0]['map']}, total trials={len(rows)}")
    for c, val in conds:
        sub = [r for r in rows if r["aware"] == val]
        n = len(sub)
        s = sum(r["success"] for r in sub)
        p = s / max(n, 1)
        lo, hi = wilson_interval(p, n)
        goals = [r["rmse_cm"] for r in sub if r["outcome"] == "goal"]
        miss = [r["mission_s"] for r in sub if r["outcome"] == "goal"]
        lines.append(f"\n{c.upper():9s} n={n}")
        lines.append(f"  success: {s}/{n} = {p:.1%}  Wilson95 [{lo:.1%}, {hi:.1%}]")
        if goals:
            lines.append(f"  RMSE (goal only): n={len(goals)}  median={np.median(goals):.2f} cm  mean={np.mean(goals):.2f}±{np.std(goals):.2f} cm")
            lines.append(f"  mission_s (goal): n={len(miss)} median={np.median(miss):.2f} s  mean={np.mean(miss):.2f}±{np.std(miss):.2f} s")
        outc = {}
        for r in sub:
            outc[r["outcome"]] = outc.get(r["outcome"], 0) + 1
        lines.append(f"  outcomes: " + ", ".join(f"{k}={v}" for k, v in outc.items()))

    if HAVE_SCIPY:
        a = [r["rmse_cm"] for r in rows if r["aware"] and r["outcome"] == "goal"]
        u = [r["rmse_cm"] for r in rows if not r["aware"] and r["outcome"] == "goal"]
        if len(a) >= 2 and len(u) >= 2:
            stat, p = mannwhitneyu(a, u, alternative="two-sided")
            lines.append(f"\nMann-Whitney aware vs unaware (RMSE, goal only): U={stat:.1f}  p={p:.4f}")
        else:
            lines.append("\nMann-Whitney: insufficient goal samples (need ≥2 per condition)")
    else:
        lines.append("\nMann-Whitney: scipy not installed")

    with open(f"{out_dir}/summary.txt", "w") as f:
        f.write("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
