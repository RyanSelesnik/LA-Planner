#!/usr/bin/env bash
# Closed-loop A/B trial harness.
#
#   run_trials.sh <map> <n_seeds> [timeout_s]
#
# Runs n_seeds trials per condition (aware=true, aware=false) headless,
# classifies each run (goal / task_fail / divergence / timeout), and appends
# metrics rows to /tmp/ov_trials/results.csv via trial_metrics.py.
#
# Must run inside the pixi noetic env with devel/setup.bash sourced
# (the Makefile target ov-trials does this).
set -u

MAP=${1:?usage: run_trials.sh <map> <n_seeds> [timeout_s]}
NSEEDS=${2:?usage: run_trials.sh <map> <n_seeds> [timeout_s]}
TIMEOUT=${3:-300}

OUT=/tmp/ov_trials
CSV=$OUT/results.csv
HERE=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$OUT"

kill_ros() {
  pkill -f "roslaunch|rosmaster|rosout|exploration_node|run_subscribe_simulation|pcl_render|quadrotor_simulator|so3_control|so3_disturbance|ov_odom_relay|record|map_publisher|odom_visualization|traj_server" 2>/dev/null
  sleep 5
}

topic_has_sub() {
  # rostopic occasionally crashes on macOS/pixi; retry before declaring failure
  local topic=$1 pat=$2 i
  for i in 1 2 3; do
    rostopic info "$topic" 2>/dev/null | grep -q "$pat" && return 0
    sleep 2
  done
  return 1
}

check_wiring() {
  # Hard assertions that the closed loop is actually closed: the planner must
  # consume the VIO estimate and the bridge/sensors must consume ground truth.
  local ok=1
  topic_has_sub /ov_msckf/odom_world exploration_node || { echo "WIRING FAIL: exploration_node not on /ov_msckf/odom_world"; ok=0; }
  topic_has_sub /visual_slam/odom ov_msckf            || { echo "WIRING FAIL: ov_msckf bridge not on /visual_slam/odom"; ok=0; }
  topic_has_sub /visual_slam/odom pcl_render          || { echo "WIRING FAIL: pcl_render not on /visual_slam/odom"; ok=0; }
  local err
  # timeout: rostopic echo blocks forever if the topic is silent
  err=$(timeout 15 rostopic echo -n 1 /ov_la/err_norm 2>/dev/null | head -1 | awk '{print $2}')
  if [ -n "${err:-}" ]; then
    awk -v e="$err" 'BEGIN{exit !(e>=0 && e<0.5)}' || { echo "WIRING FAIL: initial err_norm $err m implausible"; ok=0; }
    awk -v e="$err" 'BEGIN{exit !(e>1e-9)}'        || { echo "WIRING FAIL: err_norm exactly 0 — planner may be on GT"; ok=0; }
  else
    # silent err_norm means the relay is getting no estimate odometry at all
    echo "WIRING FAIL: no message on /ov_la/err_norm within 15s"; ok=0
  fi
  return $((1 - ok))
}

# Runs one launch attempt; sets $outcome. Startup flakes (node segfault at
# launch, wiring-check failure) are retried by the caller, real experiment
# outcomes (goal / task_fail / divergence / timeout) are not.
attempt_trial() {
  local seed=$1 aware=$2 log=$3 bag=$4
  rm -f "$bag" "$bag.active"

  kill_ros
  # COV=true switches the localizability gate from count to A-opt Fisher
  # info (per-viewpoint sqrt-trace of Sigma_pp). MAX_SIGMA_SCORE_PLAN is the
  # threshold in metres. Leave COV unset for the count baseline.
  local cov_arg=""
  if [ "${COV:-false}" = "true" ]; then
    cov_arg="cov:=true max_sigma_score_plan:=${MAX_SIGMA_SCORE_PLAN:-0.25} max_cov_sigma_score_plan:=${MAX_COV_SIGMA_SCORE_PLAN:-0.40} pixel_noise_sigma:=${PIXEL_NOISE_SIGMA:-1.0}"
  fi
  roslaunch "$HERE/run_ov_closed.launch" map:="$MAP" seed:="$seed" \
            aware:="$aware" rviz:=false bag:="$bag" $cov_arg > "$log" 2>&1 &
  local lpid=$!

  # Wait for the filter to come up, then assert the topic graph once.
  # roslaunch keeps its own buffered offset into $log, so wiring output goes
  # to a separate file (appending to $log gets clobbered).
  local t=0 wired=0
  while [ $t -lt 90 ]; do
    if grep -q "process has died" "$log"; then break; fi
    if grep -q "filter initialized" "$log"; then
      sleep 3
      if check_wiring > "$log.wiring" 2>&1; then wired=1; else
        echo "wiring check FAILED:"; cat "$log.wiring"; fi
      break
    fi
    if ! kill -0 $lpid 2>/dev/null; then break; fi
    sleep 2; t=$((t + 2))
  done

  outcome=timeout
  if grep -q "process has died" "$log"; then
    outcome=crashed
  elif [ $wired -eq 0 ]; then
    outcome=wiring_fail
  else
    t=0
    while [ $t -lt "$TIMEOUT" ]; do
      if grep -q "process has died" "$log"; then outcome=crashed; break; fi
      if grep -q "Task Success" "$log"; then outcome=goal; break; fi
      if grep -q "Task failed" "$log"; then outcome=task_fail; break; fi
      if grep -q "VIO divergence" "$log"; then outcome=divergence; break; fi
      if ! kill -0 $lpid 2>/dev/null; then outcome=crashed; break; fi
      sleep 2; t=$((t + 2))
    done
    sleep 5  # let the bag capture the aftermath
  fi

  kill -INT $lpid 2>/dev/null
  for _ in $(seq 1 10); do kill -0 $lpid 2>/dev/null || break; sleep 2; done
  kill_ros
}

run_trial() {
  local seed=$1 aware=$2
  local tag="${MAP}_s${seed}_aware-${aware}"
  local log bag=$OUT/$tag.bag
  local attempt outcome=crashed

  for attempt in 1 2 3; do
    # Per-attempt log name: a retry must not truncate the evidence of the
    # attempt it is retrying.
    log=$OUT/$tag.a$attempt.log
    attempt_trial "$seed" "$aware" "$log" "$bag"
    case $outcome in
      crashed|wiring_fail)
        echo "$tag: $outcome (attempt $attempt) — retrying" ;;
      *) break ;;
    esac
  done

  [ -f "$bag.active" ] && mv "$bag.active" "$bag" && rosbag reindex "$bag" >/dev/null 2>&1
  if [ -f "$bag" ] && [ "$outcome" != crashed ] && [ "$outcome" != wiring_fail ]; then
    python3 "$HERE/trial_metrics.py" "$bag" "$MAP" "$seed" "$aware" "$outcome" "$CSV"
  else
    echo "$MAP,$seed,$aware,$outcome,0,,,,,,gave up after $attempt attempts" >> "$CSV"
    echo "$tag: $outcome (gave up after $attempt attempts)"
  fi
}

echo "== trials: map=$MAP seeds=0..$((NSEEDS - 1)) conditions=aware,unaware timeout=${TIMEOUT}s"
echo "== results -> $CSV"
for seed in $(seq 0 $((NSEEDS - 1))); do
  for aware in true false; do
    echo "-- trial map=$MAP seed=$seed aware=$aware"
    run_trial "$seed" "$aware"
  done
done
kill_ros
echo "== done"
column -s, -t "$CSV"
