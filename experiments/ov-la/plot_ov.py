#!/usr/bin/env python3
"""Plot OpenVINS simulation estimate vs ground truth + NEES + RMSE."""
import sys
from pathlib import Path

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D  # noqa: F401

DATA = Path("/tmp/ov_sim")
EST_FILE = DATA / "traj_estimate.txt"
GT_FILE = DATA / "traj_groundtruth.txt"
STATE_EST = DATA / "state_estimate.txt"   # est state with covariance
STATE_DEV = DATA / "state_deviation.txt"  # est state minus gt (in tangent space)
OUT = Path("/tmp/ov_sim_plot.png")


def load(path):
    return np.loadtxt(path, comments="#")


def quat_to_rotmat(q):
    """q = [x,y,z,w] (Hamilton) -> 3x3 rotation matrix."""
    x, y, z, w = q
    return np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ]
    )


def rotmat_to_axisangle(R):
    """Returns rotation vector (axis * angle [rad])."""
    cos_th = (np.trace(R) - 1.0) / 2.0
    cos_th = np.clip(cos_th, -1.0, 1.0)
    th = np.arccos(cos_th)
    if th < 1e-9:
        return np.zeros(3)
    w_hat = (R - R.T) / (2 * np.sin(th))
    w = np.array([w_hat[2, 1], w_hat[0, 2], w_hat[1, 0]])
    return w * th


def main():
    est = load(EST_FILE)
    gt = load(GT_FILE)

    # Columns: t tx ty tz qx qy qz qw (+covariances on est)
    t_e = est[:, 0]
    p_e = est[:, 1:4]
    q_e = est[:, 4:8]  # qx qy qz qw
    t_g = gt[:, 0]
    p_g = gt[:, 1:4]
    q_g = gt[:, 4:8]

    # Interp GT to estimate timestamps
    p_gi = np.column_stack(
        [np.interp(t_e, t_g, p_g[:, i]) for i in range(3)]
    )
    q_gi = np.column_stack(
        [np.interp(t_e, t_g, q_g[:, i]) for i in range(4)]
    )
    # Renorm interpolated quat
    q_gi /= np.linalg.norm(q_gi, axis=1, keepdims=True)

    # Position error
    pos_err = p_e - p_gi
    pos_err_norm = np.linalg.norm(pos_err, axis=1)
    rmse_pos = np.sqrt(np.mean(pos_err_norm ** 2))

    # Orientation error (axis-angle of R_est * R_gt^T)
    ori_err_rad = np.zeros(len(t_e))
    for i in range(len(t_e)):
        Re = quat_to_rotmat(q_e[i])
        Rg = quat_to_rotmat(q_gi[i])
        w = rotmat_to_axisangle(Re @ Rg.T)
        ori_err_rad[i] = np.linalg.norm(w)
    ori_err_deg = np.degrees(ori_err_rad)
    rmse_ori_deg = np.sqrt(np.mean(ori_err_deg ** 2))

    # NEES: use covariance from estimate file (cols 8+ = Pr11..Pr33, Pt11..Pt33)
    # est layout per ov header: t tx ty tz qx qy qz qw Pr11 Pr12 Pr13 Pr22 Pr23 Pr33 Pt11 Pt12 Pt13 Pt22 Pt23 Pt33
    nees_pos = np.full(len(t_e), np.nan)
    nees_ori = np.full(len(t_e), np.nan)
    if est.shape[1] >= 20:
        for i in range(len(t_e)):
            Pr = np.array(
                [
                    [est[i, 8], est[i, 9], est[i, 10]],
                    [est[i, 9], est[i, 11], est[i, 12]],
                    [est[i, 10], est[i, 12], est[i, 13]],
                ]
            )
            Pt = np.array(
                [
                    [est[i, 14], est[i, 15], est[i, 16]],
                    [est[i, 15], est[i, 17], est[i, 18]],
                    [est[i, 16], est[i, 18], est[i, 19]],
                ]
            )
            try:
                nees_pos[i] = pos_err[i] @ np.linalg.inv(Pt) @ pos_err[i]
            except np.linalg.LinAlgError:
                pass
            try:
                Re = quat_to_rotmat(q_e[i])
                Rg = quat_to_rotmat(q_gi[i])
                w = rotmat_to_axisangle(Re @ Rg.T)
                nees_ori[i] = w @ np.linalg.inv(Pr) @ w
            except np.linalg.LinAlgError:
                pass
    mean_nees_pos = float(np.nanmean(nees_pos))
    mean_nees_ori = float(np.nanmean(nees_ori))

    fig = plt.figure(figsize=(15, 11))

    ax1 = fig.add_subplot(3, 2, 1, projection="3d")
    ax1.plot(p_g[:, 0], p_g[:, 1], p_g[:, 2], label="GT", color="green", lw=2)
    ax1.plot(p_e[:, 0], p_e[:, 1], p_e[:, 2], label="OV est", color="red", ls="--", lw=1.5)
    ax1.set_xlabel("x [m]"); ax1.set_ylabel("y [m]"); ax1.set_zlabel("z [m]")
    ax1.set_title("3D trajectory"); ax1.legend()

    ax2 = fig.add_subplot(3, 2, 2)
    ax2.plot(p_g[:, 0], p_g[:, 1], label="GT", color="green", lw=2)
    ax2.plot(p_e[:, 0], p_e[:, 1], label="OV est", color="red", ls="--", lw=1.5)
    ax2.set_xlabel("x [m]"); ax2.set_ylabel("y [m]")
    ax2.set_title("Top-down (XY)"); ax2.axis("equal"); ax2.grid(True); ax2.legend()

    t_rel = t_e - t_e[0]

    ax3 = fig.add_subplot(3, 2, 3)
    ax3.plot(t_rel, pos_err_norm, color="purple", lw=1.4, label="‖err‖")
    ax3.plot(t_rel, pos_err[:, 0], color="C0", lw=0.7, label="x")
    ax3.plot(t_rel, pos_err[:, 1], color="C1", lw=0.7, label="y")
    ax3.plot(t_rel, pos_err[:, 2], color="C2", lw=0.7, label="z")
    ax3.set_xlabel("t [s]"); ax3.set_ylabel("position error [m]")
    ax3.set_title(f"Position error  (RMSE = {rmse_pos*100:.2f} cm)")
    ax3.grid(True); ax3.legend(loc="upper right", fontsize=8)

    ax4 = fig.add_subplot(3, 2, 4)
    ax4.plot(t_rel, ori_err_deg, color="darkorange", lw=1.4)
    ax4.set_xlabel("t [s]"); ax4.set_ylabel("orientation error [deg]")
    ax4.set_title(f"Orientation error  (RMSE = {rmse_ori_deg:.3f} deg)")
    ax4.grid(True)

    ax5 = fig.add_subplot(3, 2, 5)
    ax5.plot(t_rel, nees_pos, color="C3", lw=1.2)
    ax5.axhline(3.0, color="k", ls=":", lw=0.8, label="3.0 (chi² 95%)")
    ax5.axhline(1.0, color="gray", ls=":", lw=0.8, label="1.0 (consistent)")
    ax5.set_xlabel("t [s]"); ax5.set_ylabel("NEES position")
    ax5.set_title(f"NEES position  (mean = {mean_nees_pos:.3f})")
    ax5.set_ylim(0, max(6.0, np.nanpercentile(nees_pos, 99) * 1.1))
    ax5.grid(True); ax5.legend(fontsize=8)

    ax6 = fig.add_subplot(3, 2, 6)
    ax6.plot(t_rel, nees_ori, color="C4", lw=1.2)
    ax6.axhline(3.0, color="k", ls=":", lw=0.8, label="3.0 (chi² 95%)")
    ax6.axhline(1.0, color="gray", ls=":", lw=0.8, label="1.0 (consistent)")
    ax6.set_xlabel("t [s]"); ax6.set_ylabel("NEES orientation")
    ax6.set_title(f"NEES orientation  (mean = {mean_nees_ori:.3f})")
    ax6.set_ylim(0, max(6.0, np.nanpercentile(nees_ori, 99) * 1.1))
    ax6.grid(True); ax6.legend(fontsize=8)

    fig.suptitle(
        f"OpenVINS sim — udel_gore  ({len(est)} samples, {t_rel[-1]:.1f}s)\n"
        f"RMSE: pos={rmse_pos*100:.2f} cm, ori={rmse_ori_deg:.3f}°    "
        f"NEES mean: pos={mean_nees_pos:.2f}, ori={mean_nees_ori:.2f}  "
        f"(target ≈ 1.0)",
        fontsize=12,
    )
    fig.tight_layout()
    fig.savefig(OUT, dpi=130, bbox_inches="tight")

    print(f"saved {OUT}")
    print(f"RMSE pos        = {rmse_pos*100:.3f} cm")
    print(f"RMSE ori        = {rmse_ori_deg:.4f} deg")
    print(f"NEES pos (mean) = {mean_nees_pos:.4f}")
    print(f"NEES ori (mean) = {mean_nees_ori:.4f}")


if __name__ == "__main__":
    sys.exit(main())
