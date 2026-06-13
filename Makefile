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

.PHONY: build clean rebuild run shell ov-map2 record-map2 ov-live-map2 \
        record-map1 record-map3 record-map ov-map3 ov-closed-map2 ov-plot \
        ov-closed-stress ov-closed-stress-cov \
        ov-closed-map1-cov ov-closed-map2-cov ov-closed-map3-cov \
        ov-trials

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

# Generic: fly LA-Planner <MAP> headless for <DUR>s, capture
# /state_ukf/odom + the scene's feature.ply, drop both into
# open_vins/ov_data/sim/ so simulation.launch finds them.
#
#   make record-map MAP=map3 DUR=60
MAP ?= map2
DUR ?= 30
record-map:
	$(PIXI) bash $(WS)/experiments/ov-la/record_map.sh $(MAP) $(DUR)
	$(PIXI) python3 $(WS)/experiments/ov-la/bag2ov.py \
	        /tmp/la_$(MAP).bag /state_ukf/odom \
	        $(WS)/open_vins/ov_data/sim/la_$(MAP)_traj.txt
	$(PIXI) python3 $(WS)/experiments/ov-la/ply2featmap.py \
	        $(WS)/src/uav_simulator/map_publisher/data/$(MAP)/feature.ply \
	        $(WS)/open_vins/ov_data/sim/$(MAP)_featmap.txt

record-map1:
	$(MAKE) record-map MAP=map1
record-map2:
	$(MAKE) record-map MAP=map2
record-map3:
	$(MAKE) record-map MAP=map3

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

# CLOSED LOOP: planner flies on the OpenVINS estimate (/ov_msckf/odom_world),
# depth sensor + featmap projection at the TRUE pose (/visual_slam/odom),
# so3_control stays on /state_ukf/odom (Option A closure).
#   make ov-closed MAP=map1   (needs `make record-map1` once for traj+featmap)
ov-closed:
	$(PIXI) bash -c 'source $(WS)/devel/setup.bash && \
	                  roslaunch $(WS)/experiments/ov-la/run_ov_closed.launch map:=$(MAP)'

ov-closed-map1:
	$(MAKE) ov-closed MAP=map1
ov-closed-map2:
	$(MAKE) ov-closed MAP=map2
ov-closed-map3:
	$(MAKE) ov-closed MAP=map3

# Stress map (cluster trap @ (3,-3,1.5)): 500 features piled in 0.5m cube +
# 200 sparse in start->goal corridor. Designed to differentiate cov-A from
# count: count-aware diverges (passes gate, bad geometry), cov-A safely
# refuses degenerate viewpoints. Regenerate map with:
#   python experiments/ov-la/make_stress_map.py stress_cluster
ov-closed-map1-cov:
	$(PIXI) bash -c 'source $(WS)/devel/setup.bash && \
	                  roslaunch $(WS)/experiments/ov-la/run_ov_closed.launch \
	                    map:=map1 rviz:=true aware:=true \
	                    cov:=true max_sigma_score_plan:=0.25 max_cov_sigma_score_plan:=0.40'

ov-closed-map2-cov:
	$(PIXI) bash -c 'source $(WS)/devel/setup.bash && \
	                  roslaunch $(WS)/experiments/ov-la/run_ov_closed.launch \
	                    map:=map2 rviz:=true aware:=true \
	                    cov:=true max_sigma_score_plan:=0.25 max_cov_sigma_score_plan:=0.40'

ov-closed-map3-cov:
	$(PIXI) bash -c 'source $(WS)/devel/setup.bash && \
	                  roslaunch $(WS)/experiments/ov-la/run_ov_closed.launch \
	                    map:=map3 rviz:=true aware:=true \
	                    cov:=true max_sigma_score_plan:=0.25 max_cov_sigma_score_plan:=0.40'

ov-closed-stress:
	$(PIXI) bash -c 'source $(WS)/devel/setup.bash && \
	                  roslaunch $(WS)/experiments/ov-la/run_ov_closed.launch \
	                    map:=stress_cluster rviz:=true aware:=true'

ov-closed-stress-cov:
	$(PIXI) bash -c 'source $(WS)/devel/setup.bash && \
	                  roslaunch $(WS)/experiments/ov-la/run_ov_closed.launch \
	                    map:=stress_cluster rviz:=true aware:=true \
	                    cov:=true \
	                    max_sigma_score_plan:=1.0 \
	                    max_cov_sigma_score_plan:=2.0'

# A/B trial harness: N seeds x {aware=true, aware=false} headless runs on MAP,
# outcome + RMSE per trial appended to /tmp/ov_trials/results.csv.
#   make ov-trials MAP=map1 N=5
N ?= 3
TRIAL_TIMEOUT ?= 300
ov-trials:
	$(PIXI) bash -c 'source $(WS)/devel/setup.bash && \
	                  bash $(WS)/experiments/ov-la/run_trials.sh $(MAP) $(N) $(TRIAL_TIMEOUT)'

# Offline plots from the bag recorded by ov-closed (record:=true default):
# GT vs estimated trajectory, per-state +/-3-sigma bands, NEES.
ov-plot:
	$(PIXI) bash -c 'source $(WS)/devel/setup.bash && \
	                  python $(WS)/experiments/ov-la/plot_closed.py /tmp/ov_closed_$(MAP).bag' && \
	open /tmp/ov_closed_plot.png
