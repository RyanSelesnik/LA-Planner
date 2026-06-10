# Closed-loop OpenVINS + LA-Planner: status and thesis plan

*Last updated: 2026-06-10*

## The gap in the original LA-Planner evaluation

LA-Planner ("localizability-aware" exploration planner) claims its planning
improves localization. But as shipped, the planner **flies on pure ground
truth**:

- The simulator's GT odometry (`/visual_slam/odom`) passes through
  `so3_disturbance_generator` and comes out as `/state_ukf/odom`, which the
  planner and controller consume.
- That node *can* inject Gaussian noise and random-walk drift, but every
  default is off/zero (`enable_noisy_odom: False`, all drift magnitudes 0.0);
  the knobs are manual dynamic-reconfigure sliders only.
- No estimator runs anywhere in their pipeline. Their "localizability" metric
  is a heuristic: count features inside the camera frustum at planning time.

Consequence: estimator quality could not affect their flights or their
results. The core claim — planning for localizability helps localization —
was assumed, never demonstrated.

## What we built (this repo, branch feat/ov-closed-loop)

The first closed-loop version: a real monocular MSCKF (OpenVINS) flies the
planner.

- **Topology (Option A):** planner nodes (FSM, traj_server, feature_map)
  consume `/ov_msckf/odom_world` (relay of the OV estimate with body-frame
  twist rotated to world). The simulated depth sensor and the OV feature
  bridge run at the TRUE pose (a real camera sits at the true pose — no
  circular estimate->measurement path). `so3_control` stays on GT.
- **Matched cameras:** the OV virtual camera is configured identical to the
  planner's localizability camera (640x480, f=387.23, body mount, 8 m range),
  so the planner's feature-count metric and the estimator's measurements come
  from the same camera.
- **A/B harness:** `make ov-trials MAP=mapN N=seeds` runs both conditions
  headless, asserts the loop is actually closed, retries startup flakes,
  classifies outcomes, writes mission-cropped RMSE to
  `/tmp/ov_trials/results.csv`.
  - aware = stock plan-time feature thresholds
  - unaware = plan-time thresholds dropped to 1 (runtime failure detector
    keeps stock thresholds in BOTH conditions, so task_fail is comparable)
- **Estimator error is real, structured VIO error** (1 px pixel noise, IMU
  noise; error grows in feature-poor views, shrinks with good geometry) —
  exactly the signal a localizability-aware planner should respond to, unlike
  the disturbance node's unstructured random walk.

### First closed-loop data point (map1, seed 0, 2026-06-10)

| condition | outcome   | mission | RMSE   | max err |
|-----------|-----------|---------|--------|---------|
| aware     | goal      | 50.6 s  | 8.9 cm | 16.2 cm |
| unaware   | task_fail | 24.7 s  | 4.9 cm | 9.0 cm  |

Same planner, map, seed — only plan-time awareness toggled. The unaware
planner trips the runtime failure detector mid-mission; the aware planner
reaches the goal. This asymmetry is invisible when flying on GT.

## Thesis structure (agreed roadmap)

1. **Experimental setup + baseline (this work):** closed-loop pipeline + A/B
   campaign (N seeds x {aware, unaware} x maps). Establishes the evaluation
   instrument and that the effect exists in closed loop at all.
2. **Contribution — replace the heuristic:** LA-Planner's localizability
   metric is feature *counting* (a proxy). Replace it with an
   estimator-derived metric: predicted covariance / information from the
   OpenVINS filter along candidate trajectories. Question: *does planning on
   what the estimator actually knows beat planning on a feature-count proxy?*
   Evaluated with the same harness; final table is three-way:

   | condition                  | role            |
   |----------------------------|-----------------|
   | unaware                    | baseline        |
   | aware, feature-count       | their method    |
   | aware, covariance-based    | **contribution**|

3. **MPC / belief-space planning:** future-work paragraph only. Covariance
   propagation inside an optimizer is nonconvex and expensive; published
   perception-aware MPC restricts itself to toy costs (e.g. "keep N features
   in FOV") precisely because real belief dynamics are intractable.

## Hard-won estimator facts (do not relearn these)

Pre-mission zero-parallax hover is lethal to a monocular MSCKF: no baseline,
no triangulation, filter dead-reckons on IMU. Four stacked fixes (in the
open_vins fork + `run_ov_closed.launch`):

1. `sim_do_perturbation=false` — perturbed calib is unobservable at zero
   parallax; ~0.5 deg extrinsic error leaks ~0.09 m/s^2 of gravity.
2. ZUPT chi2 path unusable: steps ~9 -> ~900 deterministically once clones
   accumulate. Use EuRoC-style disparity gating (`zupt_chi2_multipler=0`,
   `zupt_max_disparity=3.0`, noise multiplier 10).
3. Starvation bug: `VioManager::initialized()` requires a real feature
   update; a filter that ZUPTs from frame 1 publishes **no odometry at all**.
   Fixed: ZUPT accept sets `timelastupdate`.
4. Disparity gate bypassed the velocity gate: ZUPT accepted at |v|=0.165 m/s
   during mission-start acceleration (slow translation toward 8 m features is
   ~1 px/frame), corrupting biases -> divergence ~20 s later. Velocity gate
   now always enforced + `zupt_only_at_beginning=true`.

Misc: `dist = X (meters)` in OV state prints is cumulative path length, not
error. Goal log string is `Task Success!!!`; fail is
`Task failed!!!Error type:`. `--` inside an XML comment breaks roslaunch.
