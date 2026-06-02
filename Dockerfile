# LA-Planner (Robotics-STAR-Lab) — ROS Noetic + Ubuntu 20.04
# https://github.com/Robotics-STAR-Lab/LA-Planner
FROM osrf/ros:noetic-desktop-full

ARG DEBIAN_FRONTEND=noninteractive
ENV LANG=C.UTF-8 LC_ALL=C.UTF-8 TZ=Etc/UTC

# ---- Base tools + project deps -----------------------------------------
RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates curl wget git sudo \
        build-essential cmake pkg-config \
        libarmadillo-dev libdw-dev libelf-dev \
        python3-catkin-tools python3-rosdep \
        ros-noetic-rviz \
        ros-noetic-rosbridge-server ros-noetic-rosbridge-suite \
        ros-noetic-tf2-web-republisher \
    && rm -rf /var/lib/apt/lists/*

# ---- nlopt v2.7.1 (source) ---------------------------------------------
RUN git clone --depth 1 -b v2.7.1 https://github.com/stevengj/nlopt.git /tmp/nlopt \
    && cd /tmp/nlopt && mkdir build && cd build \
    && cmake .. && make -j"$(nproc)" && make install \
    && rm -rf /tmp/nlopt && ldconfig

# ---- Dev user ----------------------------------------------------------
ARG HOST_UID=1005
ARG HOST_GID=1006
RUN (userdel -r ubuntu 2>/dev/null || true) \
    && groupadd -g ${HOST_GID} ryan && useradd -m -s /bin/bash -u ${HOST_UID} -g ${HOST_GID} ryan \
    && echo "ryan ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/ryan
USER ryan
WORKDIR /home/ryan

# ---- Catkin workspace + LA-Planner source (COPY build context) ---------
RUN mkdir -p /home/ryan/catkin_ws/src
COPY --chown=ryan:ryan . /home/ryan/catkin_ws/src/LA-Planner
RUN /bin/bash -c "source /opt/ros/noetic/setup.bash \
    && cd /home/ryan/catkin_ws \
    && catkin_make -DCMAKE_BUILD_TYPE=Release -j$(nproc)"

# ---- Shell env: alias, auto-source ROS + workspace ---------------------
RUN echo 'source /opt/ros/noetic/setup.bash' >> /home/ryan/.bashrc \
    && echo 'source /home/ryan/catkin_ws/devel/setup.bash' >> /home/ryan/.bashrc \
    && echo 'alias map1="roslaunch exploration_manager run_map1.launch rviz:=true auto_trigger:=true"' >> /home/ryan/.bashrc \
    && echo 'alias map2="roslaunch exploration_manager run_map2.launch rviz:=true auto_trigger:=true"' >> /home/ryan/.bashrc \
    && echo 'alias map3="roslaunch exploration_manager run_map3.launch rviz:=true auto_trigger:=true"' >> /home/ryan/.bashrc \
    && echo 'alias foxglove="roslaunch rosbridge_server rosbridge_websocket.launch port:=9090"' >> /home/ryan/.bashrc \
    && echo 'alias rebuild="catkin_make -C /home/ryan/catkin_ws -DCMAKE_BUILD_TYPE=Release -j$(nproc)"' >> /home/ryan/.bashrc

WORKDIR /home/ryan/catkin_ws
CMD ["/bin/bash"]

# ---- tmux ---------------------------
USER root
RUN apt-get update && apt-get install -y --no-install-recommends tmux     && rm -rf /var/lib/apt/lists/*
USER ryan
RUN echo 'alias dev="tmux new -As main"' >> /home/ryan/.bashrc
