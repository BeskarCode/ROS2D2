# r2_web

*In English: [README.md](README.md)*

La consola web de ROS2D2, en `http://<pi>:8080`. Cómo se usa está en el
[manual](../../../MANUAL_es.md) ([English](../../../MANUAL.md)); aquí, cómo está hecha.

- **`www/`**: las páginas (Console, Navigation, Setup) y sus scripts, módulos ES sin paso de
  compilación. Hablan con ROS por **foxglove_bridge** (C++, el de por defecto) o por **rosbridge**
  (Python, `web_bridge:=rosbridge` en `R2D2_ARGS`), que solo escucha dentro de la Pi (`127.0.0.1:9090`): las
  páginas llegan a él por el relé del servidor web, en el mismo origen, `ws://<pi>:8080/rosbridge`
  (`r2_web/ws_relay.py`, que rechaza las páginas de otros sitios): topics y servicios directamente
  desde el navegador, y solo los de `r2_web/rosbridge_allow.py` (el puente rechaza el resto;
  `test/test_rosbridge_allow.py` falla si una página usa un nombre que no está). `www/rosbridge.js`
  da a cada página las mismas funciones con cualquiera de los dos (`GET /api/bridge` dice cuál); con
  foxglove_bridge los mensajes llegan en CDR y `www/cdr.js` los convierte en los mismos objetos que
  daba rosbridge (`test/fixtures/cdr`: bytes y JSON capturados de los dos en la Pi). foxglove_bridge
  gasta la sexta parte de CPU que rosbridge en una Pi 4 (Live: 6 % de un núcleo en vez de 40 %,
  PERF.md). Dos cosas que no hace las hace `web_console`: no aplica su lista de lo que una página puede
  publicar, así que el relé lee los anuncios de la página y corta uno que esté fuera de la lista
  (`r2_web/ws_filter.py`); y publica en VOLATILE, así que los dos topics retenidos van por
  `POST /api/latched` y `web_console` los publica en TRANSIENT_LOCAL. `console.css` tiene los colores y tamaños comunes; la lógica sin página
  (formatos, el mando del Remote, los atajos, las cuentas de los sensores...) va en sus propios
  módulos, probados con `node --test test/*.mjs`.
- **`r2_web/web_server_node.py`** (`web_console`): sirve las páginas y una pequeña API HTTP para lo
  que no se puede hacer con topics: leer y guardar los ajustes YAML (cámaras, sensores, modos,
  navegación, la placa de la Pico) en `~/.config/ros2d2/`, las cámaras USB enchufadas, la telemetría y
  los datos de la Pi (`/api/system`), el estado de las cámaras del dome, el canal WiFi de R2, el USB y
  los ajustes del lidar, y la actualización del firmware de la Pico desde GitHub. Cada parte es su
  propio módulo (`*_api.py`), probado con pytest. También vigila el puente y lo reinicia si deja de
  pasar mensajes.

```
ros2 launch r2_web web.launch.py
```

La **vista del móvil** (`www/phone.html`, `phone.js`, `phonelogic.js`) maneja a R2 desde un móvil: dos
sticks, las acciones con favoritas, los modos y STOP; `remote_api.py` guarda sus ajustes
(`remote.yaml`: el límite de los sticks, el modo invitado, las favoritas). Ella y la ventana Remote
mandan a través de `padlink.js`.

La ventana **Remote** (`www/remote.js`, `padlogic.js`, `shortcuts.js`) maneja dos PS3 Nav virtuales
por `/pad/foot` y `/pad/dome`; el puente del Mega se los manda al Mega como `ROS:PAD`. Sus atajos siguen
el mapa de botones de ShadowMD Lite ([CheatSheet](https://github.com/BeskarCode/ShadowMDLite/blob/main/CheatSheet.md)).

El código de terceros de `www/vendor` (three.js y sus complementos, Font Awesome) mantiene su propia licencia.
