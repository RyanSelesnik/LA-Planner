#!/usr/bin/env bash
# Generic recorder: fly an LA-Planner map headless for a fixed duration
# and capture /state_ukf/odom into /tmp/la_<map>.bag. The bag is then
# converted (by the make target that calls this script) into the OV
# TUM-format traj txt that simulation.launch consumes.
#
# Usage:
#   record_map.sh <map>            # 30 s default
#   record_map.sh <map> <duration>
#
# <map> = map1 | map2 | map3 (whatever run_<map>.launch exists in
#         exploration_manager/launch).
set +u
MAP="${1:-map2}"
DUR="${2:-30}"
BAG="/tmp/la_${MAP}.bag"
LOG="/tmp/la_${MAP}.log"

cd /Users/ryanselesnik/LA-Planner
source devel/setup.bash

roslaunch exploration_manager "run_${MAP}.launch" rviz:=false auto_trigger:=true >"$LOG" 2>&1 &
LAUNCH_PID=$!
echo "[$MAP] launch pid=$LAUNCH_PID"

for i in $(seq 1 30); do
  if rostopic list 2>/dev/null | grep -q '^/state_ukf/odom$'; then
    echo "[$MAP] odom up at ${i}s"; break
  fi
  sleep 1
done

echo "[$MAP] recording ${DUR}s..."
rosbag record -O "$BAG" --duration="$DUR" --min-space=10M /state_ukf/odom

echo "[$MAP] killing launch"
kill -INT $LAUNCH_PID 2>/dev/null
wait $LAUNCH_PID 2>/dev/null

ls -la "$BAG"
rosbag info "$BAG" 2>&1 | tail -10
