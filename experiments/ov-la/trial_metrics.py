#!/usr/bin/env python3
"""Extract one CSV row of closed-loop metrics from a trial bag.

Usage: trial_metrics.py <bag> <map> <seed> <aware> <outcome> <csv_path>

outcome comes from the harness (goal | task_fail | divergence | timeout).
Mission window = GT motion (|v| > 0.05 m/s) from first to last movement,
so post-goal / post-fail hover drift never pollutes the RMSE.
"""
import sys

import numpy as np
import rosbag


def main():
    bag_path, map_name, seed, aware, outcome, csv_path = sys.argv[1:7]

    ts, err = [], []
    sig_ts, sig = [], []
    gt_ts, gt_p = [], []
    with rosbag.Bag(bag_path) as bag:
        for topic, m, t in bag.read_messages(
                topics=["/ov_la/err_norm", "/ov_la/sigma3", "/visual_slam/odom"]):
            if topic == "/ov_la/err_norm":
                ts.append(t.to_sec()); err.append(m.data)
            elif topic == "/ov_la/sigma3":
                sig_ts.append(t.to_sec()); sig.append(m.data)
            else:
                p = m.pose.pose.position
                gt_ts.append(t.to_sec()); gt_p.append([p.x, p.y, p.z])

    if not ts or not gt_ts:
        row = dict(rmse_cm="", max_err_cm="", err_end_cm="", sigma_ratio="",
                   mission_s="", note="empty bag")
    else:
        ts = np.array(ts); err = np.array(err)
        gt_ts = np.array(gt_ts); gt_p = np.array(gt_p)
        v = np.linalg.norm(np.diff(gt_p, axis=0), axis=1) / \
            np.clip(np.diff(gt_ts), 1e-6, None)
        moving = np.where(v > 0.05)[0]
        if len(moving) == 0:
            t_a, t_b = ts[0], ts[-1]
            note = "never moved"
        else:
            t_a, t_b = gt_ts[moving[0]], gt_ts[moving[-1]]
            note = ""
        m = (ts >= t_a) & (ts <= t_b)
        if not m.any():
            m = np.ones_like(ts, dtype=bool)
        e = err[m]
        ratio = ""
        if sig_ts:
            sig_i = np.interp(ts[m], np.array(sig_ts), np.array(sig))
            ok = sig_i > 1e-9
            if ok.any():
                ratio = f"{np.mean(e[ok] / sig_i[ok]):.3f}"
        row = dict(rmse_cm=f"{100 * np.sqrt(np.mean(e**2)):.1f}",
                   max_err_cm=f"{100 * e.max():.1f}",
                   err_end_cm=f"{100 * e[-1]:.1f}",
                   sigma_ratio=ratio,
                   mission_s=f"{t_b - t_a:.1f}",
                   note=note)

    header = ("map,seed,aware,outcome,success,mission_s,"
              "rmse_cm,max_err_cm,err_end_cm,sigma_ratio,note\n")
    line = (f"{map_name},{seed},{aware},{outcome},"
            f"{int(outcome == 'goal')},{row['mission_s']},"
            f"{row['rmse_cm']},{row['max_err_cm']},{row['err_end_cm']},"
            f"{row['sigma_ratio']},{row['note']}\n")
    try:
        new = open(csv_path).read() == ""
    except FileNotFoundError:
        new = True
    with open(csv_path, "a") as f:
        if new:
            f.write(header)
        f.write(line)
    print(line.strip())


if __name__ == "__main__":
    main()
