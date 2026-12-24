# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The BNO085 IMU (UART-RVC): the chip fuses gyro and accelerometer itself, no filter node needed.

    ros2 launch r2_imu_bno085 imu.launch.py
    ros2 launch r2_imu_bno085 imu.launch.py imu_impl:=python  # the Python node instead of the C++ one
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration, PythonExpression
from launch_ros.actions import Node


def generate_launch_description():
    config = os.path.join(get_package_share_directory("r2_imu_bno085"), "config", "imu.yaml")
    return LaunchDescription([
        DeclareLaunchArgument("imu_impl", default_value="cpp", choices=["python", "cpp"],
                              description="The IMU node: cpp (r2_imu_bno085_cpp, the default) or python (r2_imu_bno085)"),
        Node(package=PythonExpression(["'r2_imu_bno085_cpp' if '", LaunchConfiguration("imu_impl"),
                                       "' == 'cpp' else 'r2_imu_bno085'"]),
             executable="bno085_node", name="imu", parameters=[config], output="screen"),
    ])
