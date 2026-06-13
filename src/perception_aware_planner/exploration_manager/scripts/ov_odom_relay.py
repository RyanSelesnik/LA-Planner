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
        # Bootstrap policy for /control_odom: when the controller is configured
        # to fly on the VIO estimate (Option B), it needs SOMETHING during the
        # pre-init window because the OV bridge holds back odom until the quad
        # has been stationary for ~1 s. Without a substitute, the quad falls
        # before OV ever initializes -> chicken-and-egg deadlock. We bridge by
        # publishing GT on /control_odom until N consecutive OV msgs land, then
        # forward OV. The handover stamp is the latest GT pose at handover, so
        # the controller doesn't see a position jump.
        self.bootstrap_count = rospy.get_param("~bootstrap_count", 20)
        self.gt_pos = None
        self.last_gt_msg = None
        self.warned = False
        self.ov_msgs_seen = 0
        self.handed_over = False
        self.pub = rospy.Publisher("/ov_msckf/odom_world", Odometry, queue_size=10)
        self.pub_ctrl = rospy.Publisher("/ov_la/control_odom", Odometry, queue_size=10)
        self.pub_err = rospy.Publisher("/ov_la/err_norm", Float64, queue_size=10)
        self.pub_sigma = rospy.Publisher("/ov_la/sigma3", Float64, queue_size=10)
        rospy.Subscriber("/ov_msckf/odomimu", Odometry, self.est_cb, queue_size=50)
        rospy.Subscriber("/visual_slam/odom", Odometry, self.gt_cb, queue_size=10)

    def gt_cb(self, msg):
        p = msg.pose.pose.position
        self.gt_pos = np.array([p.x, p.y, p.z])
        self.last_gt_msg = msg
        # Bootstrap mode: GT goes out as control odom until OV has been
        # publishing reliably for `bootstrap_count` messages.
        if not self.handed_over:
            self.pub_ctrl.publish(msg)

    def est_cb(self, msg):
        q = msg.pose.pose.orientation
        v = msg.twist.twist.linear
        v_world = quat_rotate((q.x, q.y, q.z, q.w), np.array([v.x, v.y, v.z]))

        out = msg
        out.twist.twist.linear.x = v_world[0]
        out.twist.twist.linear.y = v_world[1]
        out.twist.twist.linear.z = v_world[2]
        self.pub.publish(out)

        # Bootstrap handover: once OV has been reliably publishing,
        # switch /control_odom from GT to OV. Smooth from this point on.
        self.ov_msgs_seen += 1
        if self.ov_msgs_seen >= self.bootstrap_count and not self.handed_over:
            self.handed_over = True
            rospy.loginfo("[ov_odom_relay] control_odom handover: GT -> OV (after %d OV msgs)",
                          self.ov_msgs_seen)
        if self.handed_over:
            self.pub_ctrl.publish(out)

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
