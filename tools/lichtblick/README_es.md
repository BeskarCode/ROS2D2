# Ver un recorrido en Lichtblick

Cada recorrido automático de R2 queda grabado (Setup → Runs). [Lichtblick](https://github.com/lichtblick-suite/lichtblick)
(gratis, de código abierto y sin cuenta) abre esas grabaciones y las enseña en una línea de tiempo:
lo que vio el lidar, la velocidad pedida frente a la que hizo R2 de verdad, los sensores de
distancia y el porqué de cada decisión del navegador. Es la herramienta para afinar la navegación
con datos reales. [English](README.md).

![Un recorrido en Lichtblick: R2 y el lidar en 3D, velocidad y giro pedidos frente a medidos, los sensores de la Pico y el porqué del navegador](../../media/lichtblick-run.gif)

## Prepararlo (una vez)

1. Instala Lichtblick desde su página de [versiones](https://github.com/lichtblick-suite/lichtblick/releases)
   (Windows, macOS o Linux).
2. Copia esta carpeta (`tools/lichtblick`) a tu ordenador. Si no queda en
   `C:\Claude\R2D2\ROS2D2\tools\lichtblick`, cambia las dos rutas que apuntan a ella: la malla en
   `r2d2.urdf` y la `url` de la capa de R2 en `runs_layout.json` (Lichtblick necesita rutas absolutas).
3. En Lichtblick: barra izquierda → **Layouts** → **Import from file…** → `runs_layout.json`. Se
   queda guardada como "R2 runs" para la próxima vez.

## Abrir un recorrido

1. En la consola web, **Setup → Runs**, abre un recorrido y pulsa **Download bag**: baja un `.mcap`.
2. En Lichtblick, **Open local file(s)…** (o arrastra el archivo a la ventana) y elige "R2 runs" en
   Layouts.
3. Muévete por la línea de tiempo de abajo o pulsa play. Todos los paneles van a la vez.

Un recorrido empieza cuando se enciende un modo y acaba cuando se apaga. Uno grabado en la
simulación (`sim:=true`) no tiene IMU, así que su línea sale vacía.

## R2 en directo

Lichtblick también puede enseñar a R2 mientras se mueve, con el mismo diseño. Lo más fácil es el botón
**Open in Lichtblick** de la consola, en Live (está en el [manual](../../MANUAL_es.md#live)). Sin la consola, con estos
scripts: tu ordenador tiene que estar en la WiFi de R2 (o en su cable) y poder entrar en la Pi por ssh.

- **Windows**: `powershell -ExecutionPolicy Bypass -File live.ps1 -Login pi@10.42.0.1` (añade
  `-Key C:\ruta\a\la\clave` si entras con clave). Lichtblick se abre solo, ya conectado.
  Si la dirección de la Pi cambia (el cable de casa), `-HostKeyAlias 10.42.0.1` usa la clave que ya
  tienes guardada de R2.
- **Linux, macOS**: `./live.sh pi@10.42.0.1` y, en Lichtblick, **Open connection** →
  **Foxglove WebSocket** → `ws://localhost:8765`.

Elige el diseño "R2 runs". Para acabar, cierra la ventana (o Ctrl+C).

Solo mira: la conexión no acepta órdenes, así que nadie puede mover a R2 desde Lichtblick. Va por un túnel
ssh (no se abre nada en la red de R2), no instala nada y la Pi solo trabaja para ella mientras estás
conectado. La parada de emergencia sigue donde estaba: el mando y la consola.

## Qué enseña cada panel

| Panel | Qué enseña |
|---|---|
| **3D** | R2 (el modelo detallado de la consola, a tamaño real) donde lo pone la odometría, los puntos del lidar a su alrededor y dónde va cada sensor de distancia. La línea amarilla va al origen de la odometría (donde empezó a contar). |
| **Speed: asked and measured** | `asked` es lo que el navegador pidió a los foot (`/foot/cmd_vel`, m/s); `measured` es lo que hizo R2 de verdad, según la odometría (lidar + IMU: R2 no tiene encoders en las ruedas). |
| **Turn: asked and measured** | Lo mismo para el giro (rad/s), y además lo que mide la IMU en el droide real. |
| **Pico sensors** | La distancia que dio cada sensor de ultrasonidos y ToF (m). |
| **Why (navigator)** | El estado del navegador en ese momento: `why` en palabras, la velocidad y el giro que eligió, y en `stops` hasta dónde le dejaría ir cada sensor. |

## Cómo ayuda a afinar la navegación

Los ajustes están en Setup → Navigation (`nav.yaml`). Busca estos patrones:

- **La velocidad medida va muy por detrás de la pedida, durante mucho rato.** R2 tarda más en
  arrancar de lo que cree el navegador: baja `accel`, o sube `max_drive_power` si R2 nunca llega a
  `max_speed`.
- **La velocidad medida pasa de la pedida, o sube y baja.** R2 se pasa: baja `max_speed` o `accel`.
  Una rampa o una alfombra gruesa también se ven aquí.
- **El giro medido llega tarde o se queda corto.** Baja `turn_accel_deg` o `max_turn_deg`; si R2
  nunca gira tan rápido como se le pide, sube `max_turn_power`.
- **R2 se paró y no sabes por qué.** Ve al momento en que paró: `why` lo dice en palabras y `stops`
  dice qué sensor estaba más cerca. El 3D enseña si el lidar estaba de acuerdo.
- **Un sensor que salta** (baja de golpe a una distancia corta y vuelve, como un eco de sonar en un
  suelo brillante). Puede parar a R2 sin motivo: comprueba que `filter` está activo, dale más tiempo
  a los sensores con `reaction_s`, o mueve o reorienta el sensor (Setup → Sensors enseña dónde está).
- **R2 se para demasiado lejos o demasiado cerca de las cosas.** Compara los puntos del lidar en el
  3D con `safety_radius` (el círculo que R2 mantiene libre), `slow_from` (donde empieza a frenar) y
  `half_width` (el pasillo que necesita).
- **Esperó, retrocedió o buscó salida cuando no tocaba.** El texto de `why` dice qué maniobra hizo; los
  tiempos de cada una son `sudden_wait_s`, `recover_wait_s`, `forward_stuck_s` y `wait_max_s`.

Cambia un solo ajuste cada vez, repite el mismo recorrido y compara las dos grabaciones.

## Los archivos

- `runs_layout.json`: la disposición (paneles y topics).
- `r2d2.urdf`: R2 para el panel 3D: el modelo detallado sobre `base_link`, de 1,09 m de alto.
- `r2d2-vladimirov.dae` y `.png`: el modelo y sus colores (créditos en [CREDITS.md](CREDITS.md)).
- `live.ps1`, `live.sh`, `live_bridge.sh`: la conexión en directo.
