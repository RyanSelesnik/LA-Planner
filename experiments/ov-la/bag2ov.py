#!/usr/bin/env python3
"""Convert a ROS bag containing nav_msgs/Odometry to OpenVINS sim trajectory format.

OV format (TUM-like):
  # timestamp(s) tx ty tz qx qy qz qw

Usage:
  bag2ov.py <input.bag> <topic> <output.txt>

Example:
  bag2ov.py /tmp/la_traj.bag /state_ukf/odom /tmp/la_traj.txt
"""
import sys

import rosbag


def main():
    if len(sys.argv) != 4:
        print(__doc__)
        sys.exit(1)
    bag_path, topic, out_path = sys.argv[1:]

    with rosbag.Bag(bag_path) as bag, open(out_path, "w") as f:
        f.write("# timestamp(s) tx ty tz qx qy qz qw\n")
        n = 0
        for _, msg, _ in bag.read_messages(topics=[topic]):
            t = msg.header.stamp.to_sec()
            p = msg.pose.pose.position
            q = msg.pose.pose.orientation
            f.write(
                f"{t:.9f} {p.x:.6f} {p.y:.6f} {p.z:.6f} "
                f"{q.x:.6f} {q.y:.6f} {q.z:.6f} {q.w:.6f}\n"
            )
            n += 1
        print(f"wrote {n} poses -> {out_path}")


if __name__ == "__main__":
    main()
