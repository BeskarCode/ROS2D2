# r2_web

*En castellano: [README_es.md](README_es.md)*

The ROS2D2 web console, on `http://<pi>:8080`. How to use it is in the
[user manual](../../../MANUAL.md) ([castellano](../../../MANUAL_es.md)); this is how it is made.

- **`www/`**: the pages (Console, Navigation, Setup) and their scripts, plain ES modules with no
  build step. They talk to ROS through **foxglove_bridge** (C++, the default) or **rosbridge**
  (Python, `web_bridge:=rosbridge` in `R2D2_ARGS`), which only listens inside the Pi (`127.0.0.1:9090`): the
  pages reach it through the web server's same-origin relay, `ws://<pi>:8080/rosbridge`
  (`r2_web/ws_relay.py`, which refuses other sites' pages): topics and services straight
  from the browser, and only the ones in `r2_web/rosbridge_allow.py` (the bridge refuses the rest;
  `test/test_rosbridge_allow.py` fails if a page uses a name that is not there). `www/rosbridge.js`
  gives every page the same functions with either bridge (`GET /api/bridge` says which); with
  foxglove_bridge the messages arrive as CDR and `www/cdr.js` reads them into the same objects
  rosbridge gave (`test/fixtures/cdr`: bytes and JSON captured from both on the Pi). foxglove_bridge
  costs a sixth of rosbridge's CPU on a Pi 4 (Live: 6 % of a core instead of 40 %, PERF.md). Two
  things it does not do are done by `web_console`: it does not apply its list of what a page may
  publish, so the relay reads the page's announcements and cuts one outside the list
  (`r2_web/ws_filter.py`); and it publishes VOLATILE, so the two latched topics go by
  `POST /api/latched` and `web_console` publishes them TRANSIENT_LOCAL. `console.css` holds the shared colours and sizes; the logic with no page in it
  (formatting, the remote's pad, the shortcuts, the sensor maths...) is in its own modules, tested
  with `node --test test/*.mjs`.
- **`r2_web/web_server_node.py`** (`web_console`): serves the pages and a small HTTP API for what
  topics cannot do: read and save the YAML settings (cameras, sensors, modes, navigation, the Pico
  board) in `~/.config/ros2d2/`, the USB cameras plugged in, the Pi's telemetry and info
  (`/api/system`), the dome cameras' status, R2's WiFi channel, the lidar's USB and settings, and
  the Pico firmware update from GitHub. Each part is its own module (`*_api.py`), tested with pytest.
  It also watches the bridge and restarts it if it stops passing messages.

```
ros2 launch r2_web web.launch.py
```

The **phone view** (`www/phone.html`, `phone.js`, `phonelogic.js`) drives R2 from a phone: two
sticks, the actions with favourites, the modes and STOP; `remote_api.py` keeps its settings
(`remote.yaml`: the sticks' limit, guest mode, favourites). It and the Remote window send through
`padlink.js`.

The **Remote** window (`www/remote.js`, `padlogic.js`, `shortcuts.js`) drives two virtual PS3 Navs
through `/pad/foot` and `/pad/dome`; the Mega bridge sends them to the Mega as `ROS:PAD`. Its
shortcuts follow ShadowMD Lite's button map ([CheatSheet](https://github.com/BeskarCode/ShadowMDLite/blob/main/CheatSheet.md)).

Third-party code in `www/vendor` (three.js and its add-ons, Font Awesome) keeps its own licence.
