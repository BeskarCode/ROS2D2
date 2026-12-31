# r2_imu_bno085

*In English: [README.md](README.md)*

Nodo de la IMU **Adafruit BNO085** (ref. 4754) del ROS2D2, en modo **UART-RVC**: el propio chip
junta el giroscopio y el acelerómetro y manda la orientación ya calculada 100 veces por segundo
por un solo cable. Publica lo mismo que [`r2_imu`](../r2_imu) (el del MPU6050), así que a quien use
`/imu/data` le da igual qué IMU lleve R2.

![Setup, IMU: el BNO085 en directo en la consola web (esfera, los tres diales de R2, aceleración, velocidad de giro y las comprobaciones)](../../../media/console-imu-setup.gif)

Datos del modo UART-RVC sacados de la hoja de datos de CEVA (BNO08X, 1000-3927 v1.17, apartado 1.2.5):
115200 baudios, 8N1, 100 tramas por segundo de 19 bytes. El rumbo cuenta **desde que se enciende
el chip** y en este modo no se usa la brújula (no se calibra el magnetómetro), lo que nos viene
bien: dentro de R2 los motores y las baterías la engañarían.

El droide corre el mismo nodo escrito en C++, [`r2_imu_bno085_cpp`](../r2_imu_bno085_cpp) (2 % de CPU
en la Pi 4 en vez de 10 %); `imu_impl:=python` arranca este. Este código de Python sigue siendo la
referencia: el de C++ se comprueba contra él.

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

## Conexión

| BNO085 (Adafruit 4754) | Raspberry Pi 4 |
|---|---|
| VIN | 3,3 V (pin 1) |
| GND | GND (pin 9) |
| SDA (en modo RVC es su **TX**) | GPIO 5, RX del `uart3` (pin 29) |
| P0 | 3,3 V (pin 17): elige el modo UART-RVC (P1 se queda a GND, como viene) |

El modo se lee al arrancar el chip: si cambias P0, quita y vuelve a dar corriente.

En la Pi, activar el `uart3` (deja libre el UART de los pines 8 y 10, que tiene la consola de Linux):

```
# /boot/firmware/config.txt
dtoverlay=uart3
```

Reiniciar y mirar qué nombre le da: `ls /dev/ttyAMA*`. En una Pi 4 con Ubuntu es `/dev/ttyAMA3`, el de
`config/imu.yaml` (comprobado con la placa: 100 tramas por segundo, ninguna mala). El usuario tiene que
estar en el grupo `dialout`.

**Si no llega nada** (el nodo dice "no BNO085 frames"):
- El LED verde de la placa tiene que estar encendido: si no, VIN o GND no hacen contacto.
- Los cuatro cables van en la fila de los impares de la Pi (la de hacia el centro de la placa), contando
  desde el extremo contrario a los USB: VIN en la 1.ª punta, GND en la 5.ª, P0 en la 9.ª y SDA en la
  **15.ª** (pin 29; la 14.ª es el pin 27, que no es el bueno).
- Con el polímetro (DC, negra en GND de la placa): VIN, P0 y SDA unos 3,2 V; P1 0 V.
- `sudo grep "^3:" /proc/tty/driver/ttyAMA`: el contador `rx:` tiene que subir unos 1900 bytes por segundo.

**Dónde montarlo:** en la caja ROS2: en la caja v4, en sus propios apoyos de la base (el suelo con la
caja de pie, el tabique con la caja tumbada; ver `hardware/ros2_box_rack_v4`, paso 9); en la caja v3, en el
soporte `imu_bracket` atornillado a la Pi (`hardware/ros2_box_rack_v3`). O en el cuerpo, plano, centrado y lo más cerca posible del eje del foot, con
la flecha X mirando hacia delante. Sujeto con cinta de doble cara gruesa o espuma para que no le
llegue la vibración de los motores.

## Uso

```
ros2 launch r2_imu_bno085 imu.launch.py
```

| Topic | Tipo | Qué es |
|---|---|---|
| `/imu/data` | `sensor_msgs/Imu` | Orientación (del chip), velocidad de giro y aceleración (m/s²), 50 veces por segundo (`publish_hz`; el chip manda 100 y el nodo las lee todas) |
| `/imu/tilt` | `std_msgs/Float32` | Grados de inclinación respecto a la horizontal, 10 veces por segundo |

- El modo RVC no manda la velocidad de giro: el nodo la calcula con la diferencia entre dos
  tramas seguidas (el tiempo sale del contador de tramas, no de cuándo llegan).
- `zero_yaw`: el rumbo vale 0 hacia donde mira R2 cuando arranca el nodo.
- `invert_yaw`: si al girar R2 a la izquierda el rumbo baja, ponlo a `true`.
- Si no llegan tramas o llegan con el checksum mal, el nodo lo avisa en el log (P0, cable o baudios).

## Ajustes desde la consola

La pestaña **Setup → IMU** de la consola la configura, la nivela y enseña lo que mide. El arranque del
droide lanza siempre este nodo: sin placa, su estado dice «not connected».

- **Fichero de ajustes:** `~/.config/ros2d2/imu.yaml`, que escribe la consola, gana a `config/imu.yaml`:
  `in_use`, `port`, `box` (`standing` de pie | `lying` tumbada), `front` (qué flecha de la placa apunta al
  frente de R2: `+x`, `-x`, `+y`, `-y`), `invert_yaw` y `level`. Se cambian en marcha con
  `ros2 param set /imu ...` y se guardan. Con `in_use: false` el nodo sigue informando pero no publica
  `/imu/data`.
- **Nivelar:** con R2 quieto en suelo plano, `ros2 service call /imu/level_here std_srvs/srv/Trigger`
  guarda como 0 la inclinación de la placa (los ~10° de la caja, o la placa boca abajo de la caja tumbada).
  `/imu/data` sale en los ejes de R2: orientación, giro y aceleración. `/imu/forget_calibration` lo borra.
- **Rumbo 0:** `/imu/heading_zero` hace que donde apunta R2 ahora sea el rumbo 0, **hasta que el nodo se
  reinicie**: en UART-RVC el rumbo cuenta desde que se enciende el chip, así que no se guarda.
- **Estado:** `/imu/status` (`std_msgs/String`, JSON dos veces por segundo): conectada, puerto, tramas por
  segundo, tramas malas, nivelada, los ajustes, la edad de la última trama y el golpe más fuerte del último
  segundo (m/s²).
- **Sin placa:** `ros2 run r2_imu_bno085 bno085_node --ros-args -r __node:=imu -p simulate:=true` hace
  de IMU de mentira para probar la consola. El arranque del droide con `sim:=true` lee la placa real
  (para nivelarla también ahí); nada de la simulación la usa.

## Probada en el droide

Va en el droide desde diciembre de 2026, en el launch principal: nivelada desde la consola, comprobado el
sentido del rumbo, y su velocidad de giro gobierna los giros de los modos automáticos con los motores del
foot en marcha (el bucle de giro del bridge del Mega); la alarma de golpes también funciona.

Falta todavía: meterla en un filtro (robot_localization) junto con la odometría del lidar (`rf2o`).

## Tests

```
cd ros2_ws/src/r2_imu_bno085 && python -m pytest test
```

Incluyen la trama de ejemplo de la hoja de datos de CEVA.
