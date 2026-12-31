# r2_sim

*In English: [README.md](README.md)*

Un simulador para probar los modos y la consola sin el droide, y sin riesgo: una habitación con
obstáculos, un R2 de mentira y un Mega de mentira.

```
ros2 launch r2_bringup dome_tracker.launch.py sim:=true
```

| Nodo | Qué hace |
|---|---|
| `sim_world` | La habitación. R2 se mueve con lo que el puente del Mega **de verdad** le manda al Mega falso (`ROS:FOOT:`, cada uno dura 0,3 s como en el Mega), y su lidar y sus sensores de distancia de mentira (con ruido) publican en los mismos topics que los reales: `/scan_raw`, `/range/<nombre>`, `/odom`. Las habitaciones, los obstáculos y una persona con el color a seguir se editan desde la página Navigation de la consola |
| `fake_mega` | Un Mega ShadowMD de mentira en un pty: contesta al protocolo de ROS2D2 como el firmware (`ROS:AUTO`, `ROS:TRACK`, `ROS:BIND`...) y sus mandos también son de mentira (los botones de modo de la consola) |

La navegación corre exactamente igual que en el droide: solo el mundo de alrededor es de mentira.

## Por qué no Gazebo

[Gazebo](https://gazebosim.org/) es un simulador muy bueno, y para muchos robots es el que hay que usar. Pero no encaja
con lo que hacemos aquí.

Compensa cuando diseñas el robot: eliges dónde va el lidar, los sensores, los motores y el peso, y lo pruebas antes de
construirlo. ROS2D2 empieza por el otro lado. El droide es una réplica de R2-D2, ya construida, y se reutiliza lo que
tiene su constructor: el cuerpo, los foot y el Mega con un fork de Shadow MD.

ROS2D2 no está hecho para un solo R2: está pensado para reutilizarse en muchos, y no hay dos iguales:

- **Peso**: depende de los materiales (aluminio, madera, plástico impreso o una mezcla) y de lo que lleve dentro, y
  también cómo se reparte.
- **Motores**: cada constructor usa los suyos, con su reducción, sus ruedas y sus controladoras.
- **Forma de conducir**: los límites de velocidad y las rampas se ajustan en cada droide, al gusto de su constructor.

Y hacer un buen modelo es mucho trabajo: medir las piezas, pesar todo el conjunto, cómo se reparte ese peso, los motores, el
rozamiento de las ruedas, y después ajustarlo todo hasta que se mueva como el de verdad. El nuestro no valdría para el tuyo, así que
cada constructor tendría que repetir ese trabajo, para un droide que ya tiene delante para probar.

Lo que es igual en todos es cómo deciden los modos, las paradas de seguridad, la consola y lo que se manda al Mega.
Eso es lo que prueba este simulador, con los **nodos de verdad** y en la propia Raspberry Pi, sin instalar nada más:
se enciende desde la consola y los obstáculos se mueven en el navegador.

No dice cómo frena o patina un droide de verdad. El agarre, cómo responden los motores con carga o cuánto patinan las
ruedas no se pueden medir a mano, y cambian con cada suelo. Sin eso, cualquier física es solo orientativa. Se ajusta
en cada droide, en el suelo y con sus propias grabaciones.

Para eso estamos preparando algo más sencillo: un **modo de calibración**. Llevas tu droide con el mando por unas pruebas
guiadas, y ROS2D2 mide cómo responde y calcula sus ajustes, así que no hay que hacer ningún modelo. Está hecho, pero
todavía no lo hemos probado en el droide; llegará aquí cuando lo esté.

No hemos analizado Gazebo a fondo. Si te animas a hacer un modelo de tu droide, avísanos y lo probamos.
