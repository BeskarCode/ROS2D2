# Replaying a recorded run on a PC

*[Castellano más abajo](#repetir-una-ejecución-en-el-pc)*

Every automatic run is recorded on the Pi (Setup → Runs). `tools/replay_run.py` feeds a run's
recording through the navigator's own logic again, on your PC and without ROS, to answer *"what
would R2 have decided with other settings?"*.

1. **Get the bag:** Setup → Runs → pick the run → **Download bag** (a `.mcap` file).
2. **Install the reader** (once): `pip install mcap mcap-ros2-support pyyaml numpy`
   (if `lz4` fails to build, as on Python 3.15: `pip install --no-deps mcap mcap-ros2-support` and
   `pip install zstandard pyyaml numpy`; the droid's bags are zstd, not lz4)
3. **Run it** from the repository's folder:

       python tools/replay_run.py 20261224-103005_forward.mcap
       python tools/replay_run.py run.mcap --nav my_nav.yaml          # other navigation settings
       python tools/replay_run.py run.mcap --sensors sensors.yaml     # the droid's sensors.yaml
       python tools/replay_run.py run.mcap --csv out.csv              # every tick, for a spreadsheet

   Use the droid's own `sensors.yaml` and `nav.yaml` (`~/.config/ros2d2/` on the Pi) when they differ
   from the package's: where the sensors sit changes what the navigator sees.

**Reading the report.** It replays every tick the navigator recorded (10 a second) and compares the
new decision with the recorded one. *same decisions all along* means the settings change nothing on
this run. Otherwise it lists the stretches where the state (forward, waiting, turning...) or the
speed or turn differ. R2 does not move differently in a replay: from the first difference on, the
recording no longer shows what R2 would have met, so read what follows as a hint, not a verdict.

Replayed: Go to a point, Go forward, Patrol and Free roam (with the wander node's course). Not
replayed: follow a colour, come here, gestures, and the map planner / Nav2 (their own nodes decide).

**With ROS instead:** in the project's Docker image (`docker/`), `ros2 bag play run.mcap` plays the
run back to every node, to watch it in RViz or Foxglove.

---

# Repetir una ejecución en el PC

Cada modo automático se graba en la Pi (Setup → Runs). `tools/replay_run.py` vuelve a pasar la
grabación de una ejecución por la lógica del navegador, en tu PC y sin ROS, para responder a *"¿qué
habría decidido R2 con otros ajustes?"*.

1. **Descarga el bag:** Setup → Runs → elige la ejecución → **Download bag** (un archivo `.mcap`).
2. **Instala el lector** (una vez): `pip install mcap mcap-ros2-support pyyaml numpy`
   (si `lz4` no compila, como en Python 3.15: `pip install --no-deps mcap mcap-ros2-support` y
   `pip install zstandard pyyaml numpy`; los bags del droide van en zstd, no en lz4)
3. **Lánzalo** desde la carpeta del repositorio:

       python tools/replay_run.py 20261224-103005_forward.mcap
       python tools/replay_run.py run.mcap --nav mi_nav.yaml          # otros ajustes de navegación
       python tools/replay_run.py run.mcap --sensors sensors.yaml     # el sensors.yaml del droide
       python tools/replay_run.py run.mcap --csv salida.csv           # cada tick, para una hoja de cálculo

   Usa el `sensors.yaml` y el `nav.yaml` del droide (`~/.config/ros2d2/` en la Pi) si no son los del
   paquete: dónde van los sensores cambia lo que ve el navegador.

**Cómo leer el informe.** Repite cada tick que grabó el navegador (10 por segundo) y compara la
decisión nueva con la grabada. *same decisions all along* quiere decir que esos ajustes no cambian
nada en esta ejecución. Si no, lista los tramos donde cambia el estado (forward, waiting, turning...)
o la velocidad o el giro. En una repetición R2 no se mueve distinto: desde la primera diferencia, la
grabación ya no enseña lo que R2 se habría encontrado, así que lo que sigue es una pista, no un
veredicto.

Se repiten: Ir a un punto, Avanzar, Patrulla y Free roam (con el rumbo del nodo wander). No se
repiten: seguir un color, R2 ven, gestos, ni el planificador del mapa / Nav2 (allí deciden sus
propios nodos).

**Con ROS:** en la imagen Docker del proyecto (`docker/`), `ros2 bag play run.mcap` reproduce la
ejecución para todos los nodos, para verla en RViz o Foxglove.
