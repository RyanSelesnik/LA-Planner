#!/usr/bin/env bash
set +u
cd /Users/ryanselesnik/LA-Planner
source devel/setup.bash
roslaunch exploration_manager run_map2.launch rviz:=false auto_trigger:=true >/tmp/la_map2.log 2>&1 &
LAUNCH_PID=$!
echo "launch pid=$LAUNCH_PID"
for i in $(seq 1 30); do
  if rostopic list 2>/dev/null | grep -q '^/state_ukf/odom$'; then
    echo "odom up at $i s"; break
  fi
  sleep 1
done
echo "recording 30s..."
rosbag record -O /tmp/la_map2.bag --duration=30 --min-space=10M /state_ukf/odom
echo "killing launch"
kill -INT $LAUNCH_PID 2>/dev/null
wait $LAUNCH_PID 2>/dev/null
ls -la /tmp/la_map2.bag
rosbag info /tmp/la_map2.bag 2>&1 | tail -10
