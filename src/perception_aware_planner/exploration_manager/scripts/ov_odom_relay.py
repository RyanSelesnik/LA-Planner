#!/usr/bin/env python3
"""Relay /ov_msckf/odomimu -> /ov_msckf/odom_world for LA-Planner consumption.

OpenVINS publishes twist.linear in the IMU/body frame (ROS1Visualizer.cpp
"vel in local frame"), but LA-Planner's FSM, traj_server and so3_control all
read twist.linear as world-frame velocity. This node rotates the linear
velocity into the world frame and republishes.

Also logs a divergence warning when the estimate strays from ground truth.
"""
import numpy as np
import rospy
from nav_msgs.msg import Odometry
from std_msgs.msg import Float64


def quat_rotate(q, v):
    """Rotate vector v by quaternion q = (x, y, z, w)."""
    x, y, z, w = q
    u = np.array([x, y, z])
    return v + 2.0 * np.cross(u, np.cross(u, v) + w * v)


class OdomRelay:
    def __init__(self):
        self.thresh = rospy.get_param("~divergence_thresh", 1.0)
        self.gt_pos = None
        self.warned = False
        self.pub = rospy.Publisher("/ov_msckf/odom_world", Odometry, queue_size=10)
        self.pub_err = rospy.Publisher("/ov_la/err_norm", Float64, queue_size=10)
        self.pub_sigma = rospy.Publisher("/ov_la/sigma3", Float64, queue_size=10)
        rospy.Subscriber("/ov_msckf/odomimu", Odometry, self.est_cb, queue_size=50)
        rospy.Subscriber("/visual_slam/odom", Odometry, self.gt_cb, queue_size=10)

    def gt_cb(self, msg):
        p = msg.pose.pose.position
        self.gt_pos = np.array([p.x, p.y, p.z])

    def est_cb(self, msg):
        q = msg.pose.pose.orientation
        v = msg.twist.twist.linear
        v_world = quat_rotate((q.x, q.y, q.z, q.w), np.array([v.x, v.y, v.z]))

        out = msg
        out.twist.twist.linear.x = v_world[0]
        out.twist.twist.linear.y = v_world[1]
        out.twist.twist.linear.z = v_world[2]
        self.pub.publish(out)

        # 3-sigma position bound from the pose covariance diagonal (x, y, z)
        cov = msg.pose.covariance
        self.pub_sigma.publish(3.0 * np.sqrt(cov[0] + cov[7] + cov[14]))

        if self.gt_pos is not None:
            p = msg.pose.pose.position
            err = np.linalg.norm(np.array([p.x, p.y, p.z]) - self.gt_pos)
            self.pub_err.publish(err)
            if err > self.thresh and not self.warned:
                rospy.logerr("[ov_odom_relay] VIO divergence: |est-gt| = %.2f m > %.2f m",
                             err, self.thresh)
                self.warned = True
            elif err < 0.5 * self.thresh:
                self.warned = False


if __name__ == "__main__":
    rospy.init_node("ov_odom_relay")
    OdomRelay()
    rospy.spin()
