#include "exploration_manager/perception_aware_exploration_fsm.h"

#if !defined(__APPLE__)
#include "local_plan_manager/backward.hpp"
#endif

#include <ros/ros.h>

#if !defined(__APPLE__)
namespace backward {
backward::SignalHandling sh;
}
#endif

using namespace perception_aware_planner;

int main(int argc, char** argv) {
  ros::init(argc, argv, "exploration_node");
  ros::NodeHandle nh("~");

  auto expl_fsm = std::make_shared<PAExplorationFSM>();
  expl_fsm->init(nh);

  ros::Duration(1.0).sleep();
  ros::spin();

  return 0;
}
