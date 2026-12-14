# ROS2D2 test bench: the same ROS 2 Jazzy as the Raspberry Pi, on any PC with Docker.
# Lets you build and run the nodes with a video file instead of the camera and a
# virtual serial port instead of the Mega.
#
#   docker build -t ros2d2-dev ROS2D2/docker
#   docker run -it --rm -v <path to ROS2D2>:/r2 ros2d2-dev

FROM ros:jazzy-ros-base

# Nav2: the loose packages the Pi 5 tier needs (not navigation2 nor nav2-bringup: they pull in
# Gazebo, AMCL, map_server, rviz...), so the simulation can test that tier
RUN apt-get update && apt-get install -y --no-install-recommends \
      ros-jazzy-vision-msgs \
      ros-jazzy-imu-filter-madgwick \
      ros-jazzy-slam-toolbox \
      ros-jazzy-nav2-controller ros-jazzy-nav2-planner ros-jazzy-nav2-navfn-planner \
      ros-jazzy-nav2-behaviors ros-jazzy-nav2-bt-navigator ros-jazzy-nav2-waypoint-follower \
      ros-jazzy-nav2-collision-monitor ros-jazzy-nav2-lifecycle-manager \
      ros-jazzy-nav2-regulated-pure-pursuit-controller ros-jazzy-nav2-msgs \
      python3-serial python3-smbus2 python3-yaml python3-pytest python3-pip \
      socat \
    && rm -rf /var/lib/apt/lists/*

# YuNet 2023 needs OpenCV >= 4.8 (Ubuntu 24.04 ships 4.6); numpy < 2 keeps ROS's ABI
RUN pip3 install --break-system-packages --no-cache-dir \
      "numpy<2" "opencv-python-headless>=4.10,<4.11"

ENV ROS_DOMAIN_ID=2
# A test bench, never a droid: its benches launch nav/cameras alone, with no /etc/default/r2d2 and
# no sim:=true, so the hardware profile (r2_sensors/hardware.py) is set here
ENV R2_HW_PROFILE=sim
RUN echo 'source /opt/ros/jazzy/setup.bash' >> /root/.bashrc \
 && echo '[ -f /ws/install/setup.bash ] && source /ws/install/setup.bash' >> /root/.bashrc

WORKDIR /ws
