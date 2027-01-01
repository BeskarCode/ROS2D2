# ROS2D2: lista de materiales

*In English: [BOM.md](BOM.md)*

Todo lo que hace falta, por apartados. Solo el primero es imprescindible; los demás, cuando los quieras.

Lo que tu droide ya lleva no está aquí: el Arduino Mega con Shadow o Padawan360, los motores y sus controladoras,
la batería con su alimentación de 5 V y el mando. Cómo se conecta todo: [HARDWARE.md](HARDWARE.md).

| Apartado | Qué consigues | ¿Hace falta? |
|---|---|---|
| [1 · El cerebro y el lidar](#1--el-cerebro-y-el-lidar) | R2 conduce solo | Sí, empieza por aquí |
| [2 · Soporte del lidar](#2--soporte-del-lidar) | El lidar en la pata delantera | Sí, este o uno tuyo |
| [3 · Sensores de distancia](#3--sensores-de-distancia) | Ve escalones, cosas bajas y cristales | Antes de usar los modos cerca de gente o de escaleras |
| [4 · Placa de la Pico](#4--placa-de-la-pico) | Los sensores se enchufan, sin cablear a mano | Opcional, viene muy bien con el 3 |
| [5 · Soportes de los sensores](#5--soportes-de-los-sensores) | Cada sensor sujeto y orientado | Con el 3 |
| [6 · Cámara del dome](#6--cámara-del-dome) | Caras, colores y gestos | Opcional |
| [7 · La caja (v5)](#7--la-caja-v5) | La Pi, la placa de la Pico y la alimentación en una caja | Opcional |

Las cantidades son para un droide. Los tornillos y los insertos se venden en bolsas: [al final está la suma](#tornillos-e-insertos-todo-junto).

## 1 · El cerebro y el lidar

| Cant. | Pieza | Notas |
|---|---|---|
| 1 | Raspberry Pi 4 de 4 GB | También vale una Pi 5 |
| 1 | Tarjeta microSD de 32 GB o más, A1 o A2 | Ubuntu Server y ROS 2 |
| 1 | Disipador para la Pi, o un ventilador pequeño | Con las cámaras trabaja bastante |
| 1 | Slamtec RPLIDAR C1 | Trae su adaptador y su cable USB |
| 1 | IMU Adafruit BNO085 (ref. 4754) | Cuánto gira R2 y si está nivelado |
| 4 | Cables Dupont hembra-hembra | De la IMU a la Pi: 3V3, GND, P0 y datos. Antes hay que soldarle los pines a la IMU |
| 1 | Cable USB A a B | De la Pi al Mega ADK. Si tu Mega tiene otro conector, el cable que le toque |
| 1 | Cable USB-C para alimentar la Pi | De los 5 V que tu droide ya tiene: 3 A para la Pi 4, 5 A para la Pi 5 |
| 1 | Portafusibles con fusible de 3 A | En ese cable de 5 V, para una Pi 4 |

## 2 · Soporte del lidar

Impreso: [`hardware/lidar_mount`](hardware/lidar_mount) (la base y una de las U).

| Cant. | Pieza | Notas |
|---|---|---|
| 4 | Tornillos M2.5 | Del lidar a su base |
| 2 | Tornillos M3 avellanados | Del soporte al droide, del largo que pida |
| 2 | Tornillos M4 × 16 con palomilla | Fijan la inclinación |

## 3 · Sensores de distancia

| Cant. | Pieza | Notas |
|---|---|---|
| 1 | Raspberry Pi Pico 2 | Lee los sensores y se los pasa a la Pi |
| 2 | Tiras de pines macho de 1 × 20 | Si tu Pico viene sin pines. Se sueldan hacia abajo |
| 1 | Cable USB A a micro-USB, **de datos** | De la Pico a la Pi |
| 4 | Módulos láser VL53L0X (GY-530, con pin XSHUT) | Cosas cercanas y escalones |
| 5 | Sensores de ultrasonidos HC-SR04 | Cristal, espejos y negro mate |
| 9 | Cables de hasta 1 m | 5 hilos para cada VL53L0X y 4 para cada HC-SR04. Con la placa del apartado 4, Dupont hembra-hembra |

**Sin la placa del apartado 4** necesitas además, para cada HC-SR04, una resistencia de 1 kΩ y otra de 2 kΩ: su pin ECHO
da 5 V y la Pico solo admite 3,3 V. Hilo a hilo, en [el esquema](firmware/r2_pico_sensors/wiring.svg). En ese caso, los
cables de los VL53L0X, de menos de 50 cm.

## 4 · Placa de la Pico

La placa viene con los conectores, las resistencias, los LEDs y el botón ya soldados. **La Pico, la pantalla, los
sensores y los cables no vienen con ella.**

| Cant. | Pieza | Notas |
|---|---|---|
| 1 | Placa de la Pico, montada | Se encarga con [estos archivos](https://github.com/BeskarCode/ROS2D2-pico-carrier) (JLCPCB o PCBWay). El pedido mínimo eran 5 placas |
| 1 | Pantalla OLED de 0,96", 128 × 64, SSD1306 o SSD1315, I2C, 4 pines | Pines en el orden **GND-VCC-SCL-SDA** y sin la tira soldada |
| 4 | Separadores M2 × 2,5 mm | Opcionales, para sujetar la pantalla |
| 2 | Cables para el borne de 5 V | De los 5 V del droide. También vale un cargador USB-C |
| | Todo lo del apartado 3 | La Pico con sus pines, los sensores y los cables |

## 5 · Soportes de los sensores

Impresos: [`hardware/sensor_mounts`](hardware/sensor_mounts), 5 juegos para los HC-SR04 y 4 para los VL53L0X.

| Cant. | Pieza | Notas |
|---|---|---|
| 18 | Insertos térmicos M3 | 2 por soporte |
| 18 | Tornillos M3 × 10 avellanados | El eje, 2 por soporte |
| 18 | Tornillos M3 avellanados | Del soporte al droide, 2 por soporte, del largo que pida |
| | Cola de contacto o cinta de doble cara fina | El sensor va pegado a su cuna |

## 6 · Cámara del dome

Impresos: [`hardware/camera_mount`](hardware/camera_mount/README_es.md), con sus tornillos.

| Cant. | Pieza | Notas |
|---|---|---|
| 1 | Placa Waveshare ESP32-P4-WIFI6 | Encuentra ella las caras y se lo dice a la Pi por WiFi |
| 1 | Cámara OV5647, tipo Raspberry Pi Camera (B) | Enfoque manual: ponla a unos 2 m |
| 1 | Cinta de cámara de 15 a 22 pines | Viene en el kit de Waveshare con la cámara |
| 1 | Cable USB-C | Para alimentarla con los 5 V que ya tienes en el dome y para cargarle el firmware desde el PC |

## 7 · La caja (v5)

Impresa: [`hardware/ros2_box_rack_v5`](hardware/ros2_box_rack_v5). Qué archivos imprimir: [guía de impresión](hardware/ros2_box_rack_v5/print_guide/GUIA_IMPRESION.md).
Paso a paso: [montaje](hardware/ros2_box_rack_v5/MONTAJE.md).

Dentro van la Pi y la IMU del apartado 1 y la placa de la Pico del apartado 4, con su pantalla.

**Para cerrarla:**

| Cant. | Pieza | Notas |
|---|---|---|
| 34 | Insertos térmicos M3 de 5,7 mm de largo | Para agujero de 4,0 mm |
| 4 | Insertos térmicos M2.5 de 5 mm de largo | Para agujero de 3,6 mm: los de la Pi |
| 24 | Tornillos M3 × 8 avellanados | Tapa, pared, orejas y tapas ciegas |
| 8 | Tornillos M3 × 6 de cabeza redonda | Placa de la Pico, marco trasero y HDMI |
| 2 | Tornillos M3 × 6 de cabeza cilíndrica | Convertidor |
| 2 | Tornillos M3 × 10 de cabeza redonda, con 2 tuercas M3 | XT60 |
| 4 | Tornillos M2.5 × 6 | La Pi, en sus insertos |
| 4 | Tornillos M2.5 × 6 | La IMU: van directos al plástico, sin insertos |
| 4 | Tornillos M4 × 12 | De las orejas al droide, o los que pida el tuyo |

**Alimentación y conectores:**

| Cant. | Pieza | Notas |
|---|---|---|
| 1 | Conector de panel XT60E-F | Por donde entra la corriente |
| 1 | Interruptor basculante KCD1 | Para un hueco de 19,2 × 13 mm |
| 1 | Medidor de batería de panel | Marco de hasta 61 × 33 mm, y que admita **tu** batería. Imprime antes `meter_test.stl` para probarlo |
| 1 | Convertidor a 5 V | La caja tiene sitio para uno de 63,7 × 57,6 × 22 mm (RCNUN). **Solo si alimentas la caja desde la batería**: su entrada tiene que valer para la tuya (la nuestra es de 24 V). Si le llevas los 5 V del droide, no hace falta |
| 1 | Cable USB-C recto a cable pelado, 15-20 cm | Los 5 V de la Pi; en lugar del cable de alimentación del apartado 1 |
| 1 | Cable micro-USB recto a USB-A, unos 30 cm, de datos | De la Pico a la Pi; en lugar del que sale en el apartado 3 |
| | Cable de 0,5 mm² para los 5 V y de 1 mm² desde la batería | |

**Opcional:**

| Cant. | Pieza | Notas |
|---|---|---|
| 1 | Kit HDMI FPC: cabeza micro-HDMI recta, cinta y placa HDMI A hembra | Una toma de monitor en la trasera |
| 1 | Ventilador de 30 × 30 × 7 mm a 5 V, con 4 tornillos M3 × 12 y 4 tuercas M3 | Con `shell_fan.stl`. Si no lo pones, `fan_grille.stl` cierra su hueco |
| 4 | Tornillos M3 y 4 insertos M3, para la base o una bandeja | M3 × 12 para la base y la bandeja en alto, M3 × 8 para la baja. Sustituyen a las orejas |
| 1 | Cinta de velcro de 20 mm | Con cualquiera de las dos bandejas |

**Para imprimirla:** PETG. Las lentillas de los LEDs, en PLA translúcido o PETG transparente.

## Tornillos e insertos, todo junto

Con el soporte del lidar, los 9 soportes de sensores y la caja. Sin contar lo opcional de la caja ni los tornillos que van al cuerpo de tu droide.

| Cant. | Pieza |
|---|---|
| 52 | Insertos térmicos M3 (34 caja, 18 soportes de sensores) |
| 4 | Insertos térmicos M2.5 (caja) |
| 24 | M3 × 8 avellanados (caja) |
| 18 | M3 × 10 avellanados (soportes de sensores) |
| 8 | M3 × 6 de cabeza redonda (caja) |
| 2 | M3 × 6 de cabeza cilíndrica (caja) |
| 2 | M3 × 10 de cabeza redonda y 2 tuercas M3 (caja) |
| 8 | M2.5 × 6 (caja: 4 de la Pi, 4 de la IMU) |
| 4 | M2.5 (lidar) |
| 2 | M4 × 16 con palomilla (lidar) |

**Herramientas:** un soldador con punta para insertos, una impresora 3D, un calibre y llaves Allen.
