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

.PHONY: build clean rebuild run shell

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
