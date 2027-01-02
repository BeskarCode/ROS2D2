# Paquetes de ROS: qué usamos, qué hemos modificado y qué es nuestro

*In English: [ROS_PACKAGES.md](ROS_PACKAGES.md)*

ROS2D2 se apoya en el trabajo de otros. Esto es lo que viene de la [comunidad de ROS](https://github.com/ros2), lo que hemos tenido
que cambiar y lo que hemos escrito para R2. Cómo encaja todo: [SOFTWARE.md](SOFTWARE.md).

## Los que usamos tal cual

| Paquete | Para qué lo usamos |
|---|---|
| [ROS 2](https://docs.ros.org) (`ros-base`: `rclpy`, `rclcpp`, `launch`, `tf2`, los mensajes estándar) | La base de todo: Jazzy o Lyrical |
| [`rmw_cyclonedds_cpp`](https://github.com/ros2/rmw_cyclonedds) | La comunicación entre los nodos |
| [`slam_toolbox`](https://github.com/SteveMacenski/slam_toolbox) | Hace el mapa con el lidar y sitúa a R2 en uno guardado |
| [`foxglove_bridge`](https://github.com/foxglove/foxglove-sdk) | Une la consola web con ROS (el que va por defecto) |
| [`rosbridge_suite`](https://github.com/RobotWebTools/rosbridge_suite) (`rosbridge_server`, `rosapi`) | La alternativa a `foxglove_bridge` (`web_bridge:=rosbridge`) |
| [`web_video_server`](https://github.com/RobotWebTools/web_video_server) | El vídeo de las cámaras en el navegador |
| [`vision_msgs`](https://github.com/ros-perception/vision_msgs) | Los mensajes de las caras y las manos detectadas |
| [`rosbag2`](https://github.com/ros2/rosbag2) (mcap) | Graba cada recorrido, para verlo después |
| [Nav2](https://github.com/ros-navigation/navigation2): planificador, controlador, comportamientos, puntos de paso, monitor de colisiones | **Opcional, solo en una Raspberry Pi 5 (8 GB).** La Pi 4 usa nuestro planificador |

## Los que hemos modificado

| Paquete | Qué hemos cambiado | Dónde |
|---|---|---|
| [`sllidar_ros2`](https://github.com/Slamtec/sllidar_ros2) (Slamtec), el driver del RPLIDAR C1 | Compila en Lyrical; publica `/lidar/info` (modelo, firmware, estado, modos de barrido); al volver a arrancar el motor conserva el modo elegido, y al pararlo un C1 se para de verdad | [Nuestro fork](https://github.com/BeskarCode/sllidar_ros2) ([los cambios](https://github.com/BeskarCode/sllidar_ros2/compare/27305eb4a39ebf0a549befb6099b0094035b1843...e61428a65853147cb989e438dd584060fa144adc)) |
| [`rf2o_laser_odometry`](https://github.com/MAPIRlab/rf2o_laser_odometry) (MAPIRlab), odometría con el lidar | Solo lo necesario para que compile en ROS más nuevos (CMake y cabeceras de `tf2`); los cálculos no se tocan | Lo aplica [`setup_r2_brain.sh`](setup/setup_r2_brain.sh) al instalar. También está en [nuestro fork](https://github.com/BeskarCode/rf2o_laser_odometry), con dos arreglos de otros colaboradores, y lo hemos [propuesto al original](https://github.com/MAPIRlab/rf2o_laser_odometry/pull/51) |
| [`laser_filters`](https://github.com/ros-perception/laser_filters) | Un filtro nuevo para los puntos falsos del lidar por reflejos. **R2 no usa este paquete**: los filtros que trae no nos valían, porque quitaban los reflejos pero también paredes lejanas o cosas finas de verdad ([los datos que sacamos](https://github.com/BeskarCode/laser_filters/blob/rolling/README.md#results)). R2 lleva su propia comprobación en `r2_nav`, y con la misma idea hicimos este filtro para los demás | [Nuestro fork](https://github.com/BeskarCode/laser_filters), rama `reflection-filter` |

## Los que hemos escrito nosotros

Todos con licencia MIT y en [`ros2_ws/src`](ros2_ws/src), menos `bno08x_rvc`, que tiene su propio repositorio.

| Paquete | Qué hace |
|---|---|
| [`r2_bringup`](ros2_ws/src/r2_bringup) | El launch que lo arranca todo |
| [`r2_camera`](ros2_ws/src/r2_camera) | Las cámaras: USB o por red (ESP32) |
| [`r2_vision`](ros2_ws/src/r2_vision) | Encuentra caras y el color que hay que seguir (OpenCV, YuNet) |
| [`r2_dome_tracker`](ros2_ws/src/r2_dome_tracker) | Gira el dome hacia una cara |
| [`r2_shadow_bridge`](ros2_ws/src/r2_shadow_bridge) | El único nodo que habla con el Arduino Mega (Shadow MD) por USB |
| [`r2_imu_bno085_cpp`](ros2_ws/src/r2_imu_bno085_cpp) | IMU BNO085 en modo UART-RVC, en C++: la que se usa por defecto |
| [`r2_imu_bno085`](ros2_ws/src/r2_imu_bno085) | El mismo nodo en Python: la referencia del de C++ |
| [`bno08x_rvc`](https://github.com/BeskarCode/bno08x_rvc) | El driver de la IMU como paquete independiente, para cualquier robot: BNO080, BNO085 y BNO086 por un solo cable serie. [Aceptado en el índice de ROS](https://github.com/ros/rosdistro/pull/56631) (Jazzy y Lyrical) |
| [`r2_sensors`](ros2_ws/src/r2_sensors) | Dónde va cada sensor, y el barrido del lidar sin lo que tapa el propio R2 (`scan_crop`) |
| [`r2_pico_bridge`](ros2_ws/src/r2_pico_bridge) | Habla con la Pico que lee los sensores de distancia |
| [`r2_nav`](ros2_ws/src/r2_nav) | Los modos automáticos, esquivar obstáculos, odometría, planificador de rutas (A*) y grabador de recorridos |
| [`r2_sim`](ros2_ws/src/r2_sim) | Una sala, un R2 y un Mega simulados |
| [`r2_web`](ros2_ws/src/r2_web) | La consola web |

Fuera de ROS, pero parte del mismo sistema: el [firmware](firmware) de la Pico y de la cámara del dome
(ESP32), y el programa del Arduino Mega, que puede ser [ShadowMD Lite](https://github.com/BeskarCode/ShadowMDLite) (un fork del Shadow MD
original) o [nuestra versión del Shadow MD clásico](https://github.com/BeskarCode/SHADOW_MD_EEBEL).

Gracias a todos los que escriben y mantienen los paquetes de arriba.
