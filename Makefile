# LA-Planner build targets (macOS arm64 + RoboStack pixi).
# Usage:
#   make           # incremental catkin_make
#   make clean     # wipe build/ + devel/
#   make rebuild   # clean + build
#   make run       # source devel and roslaunch run_map1
#   make shell     # drop into pixi shell with workspace sourced

WS := $(CURDIR)
PIXI := pixi run -e noetic --manifest-path $(WS)/pixi.toml
CATKIN_FLAGS := \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_POLICY_VERSION_MINIMUM=3.5 \
  -DQT_HOST_PATH=$$CONDA_PREFIX \
  -DCMAKE_CXX_STANDARD=17 \
  -DCMAKE_CXX_STANDARD_REQUIRED=ON \
  -DCMAKE_CXX_FLAGS=-Wno-missing-template-arg-list-after-template-kw \
  -j1

.PHONY: build clean rebuild run shell ov-map2 record-map2 ov-live-map2

build:
	$(PIXI) bash -c 'export CPATH=$$CONDA_PREFIX/include; \
	                  export LIBRARY_PATH=$$CONDA_PREFIX/lib; \
	                  export CMAKE_PREFIX_PATH=$$CONDA_PREFIX:$${CMAKE_PREFIX_PATH:-}; \
	                  cd $(WS) && catkin_make $(CATKIN_FLAGS) \
	                  -DCMAKE_IGNORE_PATH="/opt/homebrew;/usr/local"'

clean:
	rm -rf $(WS)/build $(WS)/devel

rebuild: clean build

run:
	$(PIXI) bash -c 'source $(WS)/devel/setup.bash && \
	                  roslaunch exploration_manager run_map1.launch rviz:=true auto_trigger:=true'

shell:
	$(PIXI) bash -c 'source $(WS)/devel/setup.bash && exec $$SHELL'

# Fly LA-Planner map2 headless for 30s, recording /state_ukf/odom into
# /tmp/la_map2.bag, then convert to OV's traj txt format.
record-map2:
	$(PIXI) bash $(WS)/experiments/ov-la/record_map2.sh
	$(PIXI) python3 $(WS)/experiments/ov-la/bag2ov.py \
	        /tmp/la_map2.bag /state_ukf/odom \
	        $(WS)/open_vins/ov_data/sim/la_map2_traj.txt
	$(PIXI) python3 $(WS)/experiments/ov-la/ply2featmap.py \
	        $(WS)/src/uav_simulator/map_publisher/data/map2/feature.ply \
	        $(WS)/open_vins/ov_data/sim/map2_featmap.txt

# Run OV simulator against the recorded map2 trajectory + featmap,
# with rviz showing GT path / estimate path / featmap / tracked features.
ov-map2:
	$(PIXI) bash -c 'source $(WS)/devel/setup.bash && \
	                  roslaunch $(WS)/experiments/ov-la/run_ov_map2.launch'

# LIVE: LA-Planner map2 mission + live OV estimator subscribing to its
# IMU / odom streams, both visible in the LA-Planner rviz. Add
# /ov_msckf/pathimu (red) and /ov_msckf/pathgt (green) once it opens.
ov-live-map2:
	$(PIXI) bash -c 'source $(WS)/devel/setup.bash && \
	                  roslaunch $(WS)/experiments/ov-la/run_ov_live_map2.launch'
