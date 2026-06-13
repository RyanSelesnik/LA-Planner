# Determinism — outstanding race sources

## Status (2026-06-12)

Pursued bit-determinism via sim-time IMU stamps (commit `7ab361a`,
**kept**) and then via `/clock` + `use_sim_time` + WallRate sim
(**reverted**, did not help). Bit-instrumented two same-seed runs and
compared aligned-by-sim-time stamps. Result: **raw IMU diverges by sim
time 1.29 s** — sim physics itself is racy because so3_control delivers
`/so3_cmd` via ROS topics with wall-clock jitter. Same architectural
race exists in RotorS (`gazebo_controller_interface` is not lockstep).

**Conclusion**: bit-determinism is not achievable without architectural
change (collapse controller into sim process, or use lockstep stepping).
We accept the ~30% within-condition CV and switch to a distributional
A/B protocol: N≥10 seeds × condition × map, Mann-Whitney or t-test for
claims. This matches Shi et al. 2026's published protocol.

See `experiments/ov-la/diff_two_runs_aligned.py` for the bit-compare
tool, and `/Users/ryanselesnik/dev/msc-project/LA-Planner/figures/architecture_dataflow.txt`
for the full data-flow + race-source diagram.

## Original notes (kept for reference)

The sim-time IMU stamp fix (commit `7ab361a`) made the **aware** path
3/3 same-outcome (all goal) on `map1 seed=0`, and shrank mission-duration
spread from chaotic to CV 4.2%. Trajectories now overlay tightly.

But residual non-determinism remains:

| metric | aware | unaware |
|---|---|---|
| outcome same 3/3 | yes | yes (by label) |
| mission_s CV | 4.2% | 18% |
| RMSE CV | 30% | **140%** (1 of 3 diverged to ~10 m) |
| max-err CV | 20% | **140%** |

The unaware-path divergence on run 1 reproduces a pattern we still don't
fully explain.

## Suspected race sources (ranked)

### 1. Wiring-check retry mid-campaign

`run_trials.sh:check_wiring` aborts and retries the trial when the
initial err_norm is implausibly high (the OV state hasn't settled). A
retry gives a different startup state from a clean first attempt, so
metrics from a retry are not directly comparable to a clean run.

**Fix path**: either (a) tighten the wiring check so retries are rare,
or (b) annotate every results.csv row with the attempt number and treat
attempt > 1 as a separate sample.

### 2. Failure detector watchdog on wall-clock

`/exploration_node/failure_detect/min_check_freq=5.0` is checked against
`ros::Time::now()` — under CPU contention the bridge can produce odom
gaps that trip the watchdog non-deterministically.

**Fix path**: either (a) switch the watchdog to `use_sim_time` once we
publish `/clock`, or (b) widen the gate (already at 5 Hz; can't go much
lower without losing the safety net).

### 3. Planner FSM + replan timing wall-clock

The FSM and traj_server loop on wall-clock timers (`ros::Rate`). Replan
decisions depend on when the timer fires relative to incoming odom, so
the exact viewpoint sequence can differ run-to-run even with identical
inputs.

**Fix path**: same as #2 — `/clock` + `use_sim_time` everywhere.

### 4. pcl_render_node depth at wall-clock

The depth sensor renders at a wall-clock rate. Depth frames arriving at
slightly different sim-times means the map grows at slightly different
rates between runs, perturbing frontier selection.

**Fix path**: same again — sim-time driven `/clock`.

### 5. Random seeds tied to wall-clock?

Speculation. Worth checking each node's seed initialization:

```bash
/usr/bin/grep -rn "srand\|default_random\|std::mt19937\|RandomEngine" \
  src/perception_aware_planner \
  src/uav_simulator | /usr/bin/grep -v test
```

If any seed via `std::time(0)` or `ros::Time::now()`, that breaks
determinism regardless of `/clock`.

## Recommended next sprint

1. Hunt random-seed wall-clock dependencies (1 hour, easy win)
2. Publish `/clock` from `quadrotor_simulator_so3` + set `use_sim_time`
   on all planner nodes (~1 day)
3. Re-run determinism smoke 3-5x. Pass criterion: CV(RMSE) < 5%.
4. Only then start the full A/B campaign for thesis numbers.

## Pass criteria (defendable harness)

- aware 5/5 same outcome
- unaware 5/5 same outcome
- CV(RMSE) < 5% on both
- CV(mission_s) < 2% on both
- No retry attempts in any of the 5

Until these pass, A/B comparisons are dominated by harness noise rather
than planner choice, and any "metric X beats Y" claim is undefendable.
