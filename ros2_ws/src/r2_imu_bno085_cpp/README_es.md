# r2_imu_bno085_cpp

*In English: [README.md](README.md)*

El nodo de la IMU BNO085 de [`r2_imu_bno085`](../r2_imu_bno085), escrito otra vez en C++. Hace **lo
mismo**: los mismos topics (`/imu/data`, `/imu/tilt`, `/imu/impact`, `/imu/status`), servicios
(`/imu/level_here`, `/imu/heading_zero`, `/imu/forget_calibration`), parámetros, `/tf_static` y
fichero de ajustes (`~/.config/ros2d2/imu.yaml`), así que ni la consola ni el resto de ROS2D2 notan
cuál corre. Lo que cambia es lo que cuesta en la Pi 4: **2,2 % de un núcleo en vez de 10,1 %**, y
61 MB en vez de 112 MB (medido con la placa real, ver [PERF.md](../../../PERF.md)).

Es el que arranca por defecto. Para usar el de Python:

```
ros2 launch r2_bringup dome_tracker.launch.py imu_impl:=python   # todo el droide
ros2 launch r2_imu_bno085 imu.launch.py imu_impl:=python         # solo la IMU
```

En el droide, pon `imu_impl:=python` en `R2D2_ARGS` (`/etc/default/r2d2`). Los dos usan el
`config/imu.yaml` de `r2_imu_bno085`, y la conexión, los ajustes y la consola son como en
[su README](../r2_imu_bno085/README_es.md).

Por qué gasta menos: el nodo de Python se despertaba cada 10 ms a mirar el puerto serie; aquí un
hilo espera en `poll()` y el puerto lo despierta una vez por trama (19 bytes). La lectura de
tramas, las cuentas y los ajustes son C++ sin ROS (`imu_core`), y el nodo solo publica.

## Por qué UART-RVC y no el protocolo completo (SH-2)

Se decidió en noviembre de 2026, antes de que llegara la placa. Lo que R2 necesita de la IMU es saber hacia dónde mira.

- **El I2C de la Raspberry Pi**, la conexión habitual del protocolo completo: el BNO085 a veces frena la línea de reloj
  (*clock stretching*), y en la Raspberry Pi eso es una fuente conocida de problemas.
- **Sin tocar la Pico**: colgar la IMU de ella obligaba a cambiar el firmware, el protocolo y el bridge. La Pi 4 tenía
  libre otra UART.
- **Un solo cable de datos y nada que configurar**: el chip hace la fusión y manda la orientación ya calculada.
- **Sin magnetómetro**, que no queríamos: los motores, la batería y el metal del droide lo desvían.

A cambio perdemos las lecturas del giroscopio, más de 100 tramas por segundo y poder configurar el chip. El rumbo deriva
poco a poco; donde se usa el lidar, él lo corrige.

El protocolo completo también funciona por UART, con más cables y bastante más código. Lo volveríamos a mirar si R2
necesitara el giroscopio real, por ejemplo para fusionarlo con la odometría en un EKF.

## Los mismos resultados que el nodo de Python

El paquete de Python hace de árbitro. `test/make_fixtures.py` pasa su código (lectura de tramas,
montaje y nivelado, fichero de ajustes, JSON de estado, simulación) por cientos de casos y escribe
lo que sale en `test/fixtures/*.txt`; los tests de C++ (gtest) leen esos ficheros y tienen que dar
los mismos números (a 1e-9) y los mismos textos, byte a byte: el JSON de estado como `json.dumps`,
`imu.yaml` como `yaml.safe_dump`, los redondeos como el `round` de Python. El test del nodo
(`test/test_node_ros.py`) comprueba los dos nodos desde fuera, igual.

```
cd ros2_ws/src/r2_imu_bno085 && python -m pytest test             # incluye: los fixtures están al día
python ros2_ws/src/r2_imu_bno085_cpp/test/make_fixtures.py         # rehacerlos tras cambiar el código de Python
colcon test --packages-select r2_imu_bno085_cpp                    # en una Pi: los gtest
python3 -m pytest -q ros2_ws/src/r2_imu_bno085_cpp/test/test_node_ros.py                          # el nodo C++
IMU_PKG=r2_imu_bno085 python3 -m pytest -q ros2_ws/src/r2_imu_bno085_cpp/test/test_node_ros.py    # el de Python
```

Un cambio en el comportamiento de la IMU va primero al nodo de Python, luego a los fixtures y luego aquí.

Compila en Jazzy (Pi 5) y Lyrical (Pi 4); 1 min 54 s en la Pi 4.
