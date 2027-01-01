# hardware

*In English: [README.md](README.md)*

Las piezas de ROS2D2 que se imprimen o se encargan. La lista completa de material (Pi, sensores,
cables...) está en [BOM_es.md](../BOM_es.md). Las piezas impresas están también en Thingiverse, en la [colección ROS2D2](https://www.thingiverse.com/Magodcito/collections/44491354/things).

| Carpeta | Qué es |
|---|---|
| [`ros2_box_rack_v5`](ros2_box_rack_v5) | **La caja actual, v5** (64 × 95 × 160 mm): la v4 con un **medidor de batería** en la cara, bajo la pantalla, y una pared con LEDs que se imprime con sus lentillas (AMS). Cambian la pared principal y la base para el R2; la base de la v4 vale con un agujero más. Para sujetarla en el R2: orejas, base con pestañas o dos bandejas con velcro. STL, guía de impresión y montaje paso a paso (fuentes OpenSCAD y sus tests) |
| [`ros2_box_rack_v4`](ros2_box_rack_v4) | La caja anterior, v4 (64 × 95 × 160 mm): como la v3, con 30 mm bajo la Pi para un USB-C recto y un micro-HDMI recto (sin clavijas acodadas), el interruptor del lado de la Pico y dos sitios para la IMU BNO085 en la base. STL, guía de impresión y montaje paso a paso (fuentes OpenSCAD y sus tests) |
| [`ros2_box_rack_v3`](ros2_box_rack_v3) | La caja previa a esa, v3 (62 × 95 × 145 mm) para la Raspberry Pi, la placa de sensores de la Pico y el conversor de 24 → 5 V: huecos para los sensores en el frente, XT60 e interruptor delante, orejas desmontables. STL, guía de impresión y montaje paso a paso (fuentes OpenSCAD y sus tests) |
| [`r2_pico_carrier`](r2_pico_carrier) | La placa de sensores (KiCad): una Raspberry Pi Pico 2 con conectores para 4 VL53L0X y 5 HC-SR04, un LED de estado por conector, una pantalla de 0,96" y el pulsador DISPLAY. Gerbers para JLCPCB y PCBWay en [ROS2D2-pico-carrier](https://github.com/BeskarCode/ROS2D2-pico-carrier) |
| [`r2_servo_hub`](r2_servo_hub) | Placa de reparto para los 16 servos del dome (KiCad): alimentación propia de 5-6 V para que su corriente ya no pase por el BetterDuino, cada pin de S IN justo encima de su servo, protección contra polaridad invertida, fusible rearmable, TVS y condensadores de reserva. Esquema y renders; todavía sin fabricar ni probar |
| [`sensor_mounts`](sensor_mounts) | Soportes impresos para los VL53L0X y los HC-SR04 en el droide, con inclinación |
| [`camera_mount`](camera_mount) | Soportes impresos para la cámara del dome: base plana, radar eye y su placa |
| [`lidar_mount`](lidar_mount) | Un soporte basculante para el RPLIDAR C1, colgado boca abajo, y un colgador para quitarlo sin herramientas |
