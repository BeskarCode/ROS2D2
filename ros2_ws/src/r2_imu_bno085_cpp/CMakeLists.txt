cmake_minimum_required(VERSION 3.8)
project(r2_imu_bno085_cpp)

if(NOT CMAKE_CXX_STANDARD)
  set(CMAKE_CXX_STANDARD 17)
endif()
if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)   # the Pi 4 runs it all the time: optimized
endif()

find_package(ament_cmake REQUIRED)

# the parts without ROS (rvc, calib, imustate): the node and the tests use them
find_package(yaml_cpp_vendor REQUIRED)
find_package(yaml-cpp REQUIRED)

add_library(imu_core STATIC src/rvc.cpp src/pyfmt.cpp src/calib.cpp src/imustate.cpp)
target_include_directories(imu_core PUBLIC include)
set_target_properties(imu_core PROPERTIES POSITION_INDEPENDENT_CODE ON)
target_link_libraries(imu_core yaml-cpp)

# the node
find_package(rclcpp REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(std_msgs REQUIRED)
find_package(std_srvs REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(tf2_msgs REQUIRED)
find_package(rcl_interfaces REQUIRED)
add_executable(bno085_node src/bno085_node.cpp src/serial_reader.cpp)
target_link_libraries(bno085_node imu_core)
if(COMMAND ament_target_dependencies)
  ament_target_dependencies(bno085_node rclcpp sensor_msgs std_msgs std_srvs geometry_msgs tf2_msgs rcl_interfaces)
else()
  target_link_libraries(bno085_node rclcpp::rclcpp ${sensor_msgs_TARGETS} ${std_msgs_TARGETS} ${std_srvs_TARGETS}
    ${geometry_msgs_TARGETS} ${tf2_msgs_TARGETS} ${rcl_interfaces_TARGETS})
endif()
install(TARGETS bno085_node DESTINATION lib/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_cmake_gtest REQUIRED)
  foreach(t rvc calib imustate)
    ament_add_gtest(test_${t} test/test_${t}.cpp)
    target_link_libraries(test_${t} imu_core)
    target_compile_definitions(test_${t} PRIVATE FIXTURES_DIR="${CMAKE_CURRENT_SOURCE_DIR}/test/fixtures")
  endforeach()
endif()

ament_package()
