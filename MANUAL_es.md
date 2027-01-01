<p align="center">
  <img src="media/ros2d2-logo.png" alt="ROS2D2" width="420">
</p>

# Consola web de ROS2D2 · Manual de usuario

[English version](MANUAL.md)

## Índice

- **Antes de empezar**
  - [Red y seguridad](#red-y-seguridad)
  - [La cabecera](#la-cabecera)
- **[Live](#live)**: ver a R2
  - [Lo que ve R2](#lo-que-ve-r2)
  - [Qué hace y por qué](#que-hace-y-por-que)
  - [Las cámaras](#las-camaras)
  - [Los avisos](#los-avisos)
  - [R2 en directo en 3D, en Lichtblick](#r2-en-directo-en-3d-en-lichtblick)
- **[Navigation](#navigation)**: cómo conduce R2 solo
  - [El mapa del suelo](#el-mapa-del-suelo)
  - [Arrancar un modo: PS + L2](#arrancar-un-modo-ps-l2)
  - [Patrol y Free roam](#patrol-y-free-roam)
  - [Explore](#explore)
  - [Go forward](#go-forward)
  - [Círculo de seguridad](#circulo-de-seguridad)
  - [Sensores perdidos y odometría](#sensores-perdidos-y-odometria)
  - [Solo donde ve](#solo-donde-ve)
  - [En la simulación](#en-la-simulacion)
  - [Telemetría](#telemetria)
- **[Map and route](#map-and-route)**: el mapa y la ruta
  - [Mapa nuevo y guardarlo](#mapa-nuevo-y-guardarlo)
  - [Dónde está R2 en un mapa guardado](#donde-esta-r2-en-un-mapa-guardado)
  - [Destinos en el mapa](#destinos-en-el-mapa)
  - [La ruta de patrulla](#la-ruta-de-patrulla)
- **[Mando a distancia](#mando-a-distancia)**
  - [Mandos](#mandos)
  - [Atajos](#atajos)
- **[Móvil](#móvil)**
  - [Modo invitado](#modo-invitado)
- **[Setup](#setup)**
- **[Cameras and dome](#setup--cameras-and-dome)**: cámaras y dome
  - [El dome](#el-dome)
- **[Sensors](#setup--sensors)**: los sensores
  - [En uso o ignorado](#en-uso-o-ignorado)
  - [Lo que ve normalmente un sensor, y calibrar el suelo](#lo-que-ve-normalmente-un-sensor-y-calibrar-el-suelo)
  - [La tarjeta del lidar](#la-tarjeta-del-lidar)
  - [IMU](#setup--sensors--imu)
- **[Motion](#setup--motion)**: velocidades, giros y distancias
  - [Calibrar la conducción](#calibrar-la-conduccion)
  - [Ajustes guardados](#ajustes-guardados)
- **[Modes and controllers](#setup--modes-and-controllers)**: modos y mandos
  - [Mando a distancia y móvil](#remoto-y-movil)
  - [Seguir un color](#seguir-un-color)
  - [R2 ven](#r2-ven)
  - [Gestos](#gestos)
- **[System](#setup--system)**: el sistema
  - [Lo que la Pi detecta](#lo-que-la-pi-detecta)
  - [La placa de la Pico, en directo](#la-placa-de-la-pico-en-directo)
  - [Lo ocupada que va cada parte](#lo-ocupada-que-va-cada-parte)
- **[Runs](#setup--runs)**: qué hizo R2, segundo a segundo
  - [El recorrido desde arriba](#el-recorrido-desde-arriba)
  - [La decisión](#la-decision)
  - [Las gráficas](#las-graficas)
  - [Lo que pasó](#lo-que-paso)
  - [Tiempo y distancia que ha andado solo](#tiempo-y-distancia-que-ha-andado-solo)
  - [Cuántos recorridos se guardan](#cuantos-recorridos-se-guardan)
  - [Abrir un recorrido en Lichtblick](#recorrido-en-lichtblick)
- **[Goals](#setup--goals)**: los trofeos, los récords y los días
- **[Advanced](#setup--advanced)**: avanzado
  - [El fichero de ajustes](#el-fichero-de-ajustes)
  - [El simulador](#el-simulador)

La consola la sirve la Pi que va dentro de R2: abre `http://<pi>:8080` en cualquier navegador de la
misma red (la dirección de la Pi en la red de casa, o `10.42.0.1` en la WiFi propia de R2). Tiene dos
vistas, en la barra de arriba: **Live**, para mirar a R2 mientras actúan los modos (no manda nada salvo
STOP), y **Setup**, para configurar y probar cada parte. La consola está en inglés; este manual está en
GitHub. Todos los botones tienen una ayuda: deja el ratón encima; y cada
tarjeta o pestaña tiene un botón **How it works** (o un **?**) que abre su ayuda en una ventana (se cierra con
Close, Esc o un clic fuera).

<a id="red-y-seguridad"></a>

**Red y seguridad.** Las páginas hablan con ROS por un puente, foxglove_bridge por defecto
(`web_bridge:=rosbridge` en `R2D2_ARGS` para usar rosbridge), que solo deja pasar los topics y
servicios que usan las páginas: por él no se puede publicar, llamar ni cambiar nada más, ni mandar
objetivos de acción. Cualquier equipo de la misma red **todavía** puede mover los pads virtuales (con
el límite del 20 % en los sticks, un dueño a la vez, y el Mega para a los 300 ms sin ellos), cambiar
los ajustes de navegación en vivo y pulsar STOP. El puente no está en la red: solo escucha dentro de
la Pi, y las páginas llegan a él por la propia dirección de la consola (`:8080/rosbridge`), que solo
acepta las páginas de la Pi, así que una web de otro sitio no puede alcanzarlo. Un programa de la red
que se haga pasar por una página sigue limitado a esa lista, y no hay contraseña, así que usa la WiFi
propia de R2 (`10.42.0.1`) o una red de confianza. Con rosbridge, tiene que
ser la 2.7.0 o posterior: una anterior no se arranca (y la consola no conecta); se actualiza con
`sudo apt-get install --only-upgrade ros-${ROS_DISTRO}-rosbridge-suite`.

<a id="la-cabecera"></a>

La cabecera es la misma en todas las páginas de escritorio. Tras el menú:
- **Las píldoras de modo**: el modo automático encendido (uno como mucho; Gestures añade *come here*
  mientras lleva a R2 hasta alguien) y **Face tracking** cuando está activo. Si no hay nada, no hay
  píldora.
- **Una fila de iconos pequeños**, uno por parte: droide real o simulación, el ordenador en el que
  corre R2 (Pi 4, Pi 5 8 GB o Simulation), la WiFi (el enlace de este navegador con la Pi, con
  su calidad al lado: el 100 % son 72 Mbit/s; ámbar por debajo de 39, rojo por debajo de 13, según se debilita
  la señal; al pasar el ratón salen todos los aparatos de la WiFi de R2; por cable lo dice), ROS (el
  enlace de la consola con ROS), el Mega, la placa
  de la Pico, el Lidar, la IMU, las cámaras, el mando del foot y el del dome (un PS3 Nav real o el
  virtual de la ventana Remote o del móvil); el icono del droide es un R2. Están **en verde mientras
  todo va bien** y **en gris mientras aún no se sabe**, y cambian de color cuando algo pide atención: **ámbar** hay que mirarlo (la simulación, la IMU sin nivelar,
  sin scans hace rato), **rojo** no está; **gris oscuro** no se usa (ningún mando emparejado,
  ninguna cámara). Al pasar el ratón por un icono sale su nombre y su estado; un clic abre donde se
  configura (`setup.html#system`, `#sensors`, `#sensors/imu`, `#cameras`, `#modes`); cada pestaña de Setup
  tiene su propia dirección.
- **Qué lleva el Mega**, escrito junto a su icono: la consola lo detecta sola. Con **Padawan360** los iconos
  de los dos Navs pasan a ser uno, el del mando de Xbox 360.

  | Shadow (ShadowMD Lite o el ShadowMD clásico) | Padawan360 |
  |---|---|
  | <img src="media/manual/header-shadow.png" alt="La cabecera con un Mega que lleva Shadow" width="400"> | <img src="media/manual/header-padawan360.png" alt="La cabecera con un Mega que lleva Padawan360" width="400"> |

- **El reloj de la Pi**: dentro del droide la Pi no tiene internet y una Pi 4 no tiene reloj con pila,
  así que arranca con la hora que tenía al apagarse. Cuando su reloj y el de este navegador difieren
  un minuto o más, la consola pone en hora la Pi (sale un aviso corto; no mientras conduce un modo
  automático). Hace falta haber ejecutado una vez `setup/install_power.sh` en la Pi.
- **Barritas de carga** de la **Pi** y de la **Pico**, pequeñas y grises, que solo se colorean en su
  zona alta (las mismas zonas que los anillos de Setup → System): la CPU, la RAM usada y la
  temperatura de la Pi; los dos núcleos, la temperatura y la memoria usada de la Pico. Al pasar el
  ratón sale el número. La memoria de la Pico necesita su firmware del 2026-12-19 o posterior: con uno
  anterior sale "sin dato". Las barritas solo se piden mientras la página está a la vista.

En una pantalla de menos de unos 1500 px el menú muestra solo sus iconos (al pasar el ratón sale el
nombre), para que la cabecera y su STOP quepan en una línea.

Si R2 deja de contestar, una ventana lo avisa y se quita sola cuando vuelve. **Ctrl+S** guarda la página
en la que estás, desde cualquier parte de ella.

El **STOP** rojo tras ellas está en todas las páginas de escritorio y nunca pregunta: suelta los
Navs de la ventana Remote, cancela el objetivo del go-to y apaga el modo automático y el seguimiento
de caras. Si algo no responde dice qué, en rojo, y pide usar el mando. La cabecera se queda arriba
aunque bajes por la página, y todas las ventanas (una confirmación, Details, el Remote) se
abren debajo de ella, así que el STOP sigue a la vista y se puede pulsar con cualquier ventana abierta.

---

## Live

![Live: R2 en Go forward él solo en el simulador, el mapa que va haciendo, y qué hace y por qué](media/manual/console.png)

Live es para mirar a R2 mientras actúan los modos, como complemento de los mandos: no manda nada salvo
el STOP de la cabecera (todo lo que da órdenes a R2 está en Setup o en los mandos). Dos columnas, que
en una pantalla estrecha van una encima de otra, con *What R2 sees* primero:

- <a id="lo-que-ve-r2"></a>**What R2 sees**: el suelo visto desde arriba (2D) y R2 en 3D, uno al lado del otro o solo uno
  (*2D · 3D · Both*, se recuerda en este navegador; con *2D* la vista 3D no se dibuja). Los puntos del
  lidar, el haz de cada sensor, el círculo libre, el círculo de seguridad, el rumbo que eligió y,
  mientras R2 está localizado, el mapa y la ruta de patrulla (mira
  [Navigation](#navigation)). *Layers*, plegado: haces de los sensores, rastro, mapa y ruta, que el 2D
  siga a R2 (el mapa se queda centrado en R2 mientras avanza; este navegador lo recuerda), que el 3D
  siga a R2, la habitación 3D y el modelo 3D. Arrastra el mapa 2D para moverlo y usa la rueda para
  acercarlo; **Centre on R2** vuelve a poner a R2 en el medio, al tamaño de siempre.
- El botón de las flechas, en la esquina de **What R2 sees**, deja solo el mapa a pantalla completa (muy cómodo en el móvil); el
  STOP sigue arriba. Con otra pulsación vuelves.
- <a id="que-hace-y-por-que"></a>**What it does and why**: el estado del navegador en una frase con su motivo (*avoiding: chair
  ahead*) y, cuando algo lo para, **quién**: *Stopped by tof_floor: no floor (47 cm; the floor is 35 to
  45 cm)* (*memory*: algo que vio hace un momento y ahora no ve ningún sensor). Después, el rumbo respecto a hacia dónde mira R2 y cuánto sitio libre hay, la velocidad pedida y la
  que mide de verdad la odometría, y el giro; en Patrol y Free roam, lo que hace la cabeza; en Come
  here y Explore, lo que está haciendo. El modo encendido sale arriba, con el tiempo que lleva y la distancia
  que ha hecho R2; al acabar se queda el último. Debajo, con qué se mueve R2: la **calibración** en uso (o *none yet*: ninguna todavía) y los ajustes
  guardados que son los de ahora; cada uno lleva a Setup → Motion, donde se cambia. *Advanced*, plegado: la lectura de
  cada sensor (la Telemetry de [Navigation](#navigation)), la edad de la odometría, los intentos y los
  puntos del lidar.
- <a id="las-camaras"></a>**Cameras**: la imagen de cada cámara, numeradas de izquierda a derecha: la imagen tal cual, o la de
  los recuadros de las caras mientras algo usa las caras (el seguimiento, un modo, Pixelate o Show
  faces, que se ajustan en Setup → [Cameras and dome](#setup--cameras-and-dome)). Una imagen dice
  OFFLINE tras 3 s sin noticias de su cámara. En el modo Gestures, el gesto que ve y cuánto lleva
  aguantado, sobre la imagen de esa cámara. *Hide* las pliega todas: mientras están ocultas no se manda
  ni imagen ni caras, y la Pi y la WiFi lo agradecen (se recuerda en este navegador). Debajo, el ángulo
  estimado del dome en un dial, si está girando, y *face tracking on*; a su derecha, cuántas caras hay a
  la vista y un icono por gesto con las veces que se ha visto desde que se abrió la página (el último con
  un aro amarillo; uno nuevo da un salto); *Last faces*, plegado: las
  últimas caras vistas, cuándo, con qué cámara y dónde.
- <a id="los-avisos"></a>**Warnings**: lo que ha pasado mientras la página estaba abierta, lo más nuevo arriba y con la hora:
  el navegador parándose, esperando o rindiéndose (con el porqué), un sensor perdido, una parte de la
  cabecera que pasa a ámbar o rojo, y los avisos del Mega (runaway, impact, gave up, did not confirm,
  ERR). Lo repetido en menos de 2 s cuenta una vez; se guardan los 50 últimos. Los avisos y el *Mega log* comparten el panel de abajo, una pestaña cada uno (la página recuerda
  cuál; el número de avisos se pone en rojo si hay uno grave): el *Mega log* es lo
  que se manda al Mega (→) y lo que contesta (←), como `tail -f`, con *Pause*, *Clear* y *show
  replies*. El registro completo está también en Setup → [System](#setup--system).

Los controles del dome, el seguimiento de caras, Pixelate y Show faces están en Setup → [Cameras and
dome](#setup--cameras-and-dome); el modo que arranca PS + L2, en Setup → [Modes and
controllers](#setup--modes-and-controllers); el destino por clic, el mapa y la ruta, en Setup →
[Motion](#setup--motion); el simulador, en Setup → [Advanced](#setup--advanced). La antigua página
Navigation (`nav.html`) lleva aquí, y `nav.html#settings` a Setup → Motion.

<a id="r2-en-directo-en-3d-en-lichtblick"></a>

**R2 en directo en 3D, en Lichtblick.** El botón **Open in Lichtblick** (arriba, en *What R2 sees*) abre la
aplicación [Lichtblick](https://github.com/lichtblick-suite/lichtblick) (gratis, sin cuenta) de este
ordenador ya conectada a R2: su modelo en 3D, los puntos del lidar a su alrededor y las gráficas de lo
pedido y lo medido, mientras se mueve. La primera vez:
1. Instala Lichtblick en el ordenador.
2. En Windows, ejecuta una vez `lichtblick-links.cmd`: Lichtblick no registra bien sus enlaces y el botón no
   lo abriría. Se descarga desde la **?** que hay junto al botón.
3. Pulsa el botón y deja que el navegador abra Lichtblick.
4. Elige el diseño "R2 runs" ([cómo se importa](tools/lichtblick/README_es.md)).

Si no se abre, sale una ayuda con estos pasos y la dirección para conectarse a mano:
`ws://<dirección de R2>:8080/lichtblick`. Solo mira: por esa conexión no se puede mover a R2 ni cambiar nada.
La Pi solo trabaja para ella mientras hay alguien conectado (tres ordenadores como mucho) y lo deja a los 10 s de
irse el último. Si la Pi no tiene instalado foxglove_bridge, el botón no sale.

---

## Navigation

Nav2 (la pila de navegación opcional) corre solo en la Pi 5 y en el simulador. Allí planifica y sigue los destinos en el mapa y la ruta de patrulla en lugar del A\* integrado, y sus velocidades siguen pasando por la seguridad propia de R2: Nav2 no puede llevar a R2 más allá de nada que vean sus sensores. Todo lo demás funciona igual en cualquier Pi, y un icono de la cabecera te dice en qué ordenador corre R2.

![Live: lo que ve R2 en 2D, en 3D y las dos a la vez](media/console-navigation-modes.gif)

Vídeo de todos los modos en el simulador: <https://youtu.be/Smfn6zQICm0>

<a id="el-mapa-del-suelo"></a>

**El mapa** (Live → *What R2 sees*, 2D): el suelo alrededor de R2 visto desde arriba. Los puntos del lidar son cian,
el haz de cada sensor va en su color, y el círculo verde discontinuo es el hueco libre alrededor de
R2 (con la distancia, *36 cm free*): llega hasta lo más cercano que vea el lidar **o cualquier sensor**,
medido desde el centro de R2 (la lectura de cada sensor se mide desde el propio sensor, por eso los
números no coinciden). En Setup → [Motion](#setup--motion) → *Map and route* (y en el simulador), **haz clic en
el suelo** para mandar a R2 allí (el destino es una bandera verde); *Cancel goal* lo olvida. Live solo
lo enseña; allí, *sensor beams* y *trail* (en *Layers*) muestran u ocultan los haces y el camino que ha
hecho R2. R2 solo va allí con el modo automático encendido (Go to a point, mira
[Modes](#setup--modes-and-controllers)). Go to a point es para el simulador: sirve para probar la distribución de los
sensores antes de montarlos (en el droide, sin encoders en las ruedas, su posición deriva).

<a id="arrancar-un-modo-ps-l2"></a>

**PS + L2 starts** (en Setup → Modes and controllers, arriba): eliges qué modo arranca PS + L2
en el mando del foot: un icono por modo (Go to a point, Go forward, Patrol, Follow a colour, Free roam, Come here, Gestures, Explore; al pasar el ratón sale su nombre); el texto en verde dice cuál
está en marcha. Encender un modo solo se puede desde el mando: así siempre hay alguien con el mando
en la mano cuando R2 empieza a moverse solo. **Stop** lo apaga desde la página; si el Mega no responde, el registro lo dice. Elegir un modo aquí
es lo mismo que darle PS + L2 en [Modes](#setup--modes-and-controllers): el modo que tenía PS + L2 se queda con la
combinación que tenía el elegido, así que no se pierde ninguna.

<a id="patrol-y-free-roam"></a>

**Patrol y Free roam**: R2 pasea despacio a su aire (15 cm/s por defecto), cambiando de rumbo de vez
en cuando, parándose a veces a mirar alrededor con el dome, y saludando (un sonido) a una cara nueva
que se acerca; el dome sigue a las caras todo el rato, también caminando. Si algo le corta el paso se
para, y si sigue bloqueado se da la vuelta (120-180°). **Patrol** se queda cerca de donde se encendió:
el círculo discontinuo ámbar del mapa es su radio (200 cm por defecto; aproximado, la odometría deriva) y
fuera de él los rumbos nuevos apuntan a casa. **Free roam** es lo mismo sin círculo, y con el lidar elige los rumbos nuevos (y hacia dónde se da la vuelta) entre los más despejados, prefiriendo sitios por los que no ha pasado en los dos últimos minutos. Bajo el estado sale
lo que está haciendo la cabeza (*walking*, *looking around*, *saying hello*, *turning away*) y, en
Patrol, a cuánto está del inicio.

<a id="explore"></a>

**Explore**: R2 se mueve él solo hacia lo que todavía no ha visto (Free roam va hacia donde hay sitio). Busca los bordes de lo que ya está en el mapa (suelo que
conoce junto a suelo que no ha visto), va al que más merece la pena para lo lejos que está, espera a que el
mapa crezca y vuelve a mirar. Cuando no quedan más, guarda el mapa como `explore` y sigue
por los sitios que lleva más tiempo sin visitar, hasta que lo apagas o se acaba el tiempo; con *all seen: back to
the start* encendido (viene apagado) vuelve a donde se encendió y se para. Necesita el mapa encendido: *New map* en [Map and route](#map-and-route); sin él, Live dice *needs
the map on* y no se mueve. Va despacio (20 cm/s), no busca nada a más de 8 m del inicio y dura 15 minutos como
mucho; las tres cosas se cambian en Setup → [Motion](#setup--motion) → *Explore*. Un borde al que no puede llegar lo deja y
prueba con otro (y lo reintenta a los 3 minutos: podía ser alguien en medio). En Live sale qué hace, cuánto
lleva y por qué. Solo da destinos: el círculo de seguridad, las frenadas y los sensores funcionan como en *Go to a
point*, y tocar el stick devuelve el control al momento. Si lo apagas a medias, el mapa sigue ahí: guárdalo
en *Map and route*. De momento solo está probado en el simulador.

<a id="go-forward"></a>

**Go forward**: R2 avanza recto en la dirección en la que miraba, esquivando lo que encuentra. Si se
atasca (o la única salida queda muy a un lado) gira despacio sobre sí mismo buscando un hueco libre y
sigue por él; si da una vuelta entera sin encontrar salida, se para y suena el sonido de *give up*.
Antes de esa búsqueda espera un momento (*wait before backing up*, 1,5 s: una persona que pasa se
aparta) y después retrocede un poco (*reverse max*, 30 cm, a *backing-up speed*, 15 cm/s), solo si *allow reverse* está encendido y algo
que mira hacia atrás lo ve libre. Si no avanzaba (empujaba algo que no ve), retrocede en el acto. Con
algo tan cerca que ni siquiera puede girar sobre sí mismo (a menos de *room to turn*, 40 cm de su centro), dice *stuck* y se queda quieto. Lo comprueba durante todo el giro, también en *Go to a point*: si alguien se acerca tanto, deja de girar al momento. *Room to turn* no
puede ser menor que *half the body width*: al girar, los pies barren al menos eso. Patrol y Free
roam hacen lo mismo; si se rinden tres veces seguidas sin salir, se paran hasta que se cambia de modo
(así se acaba el girar sin fin en un cuarto cerrado).
Si algo se le pone delante de golpe (una persona que pasa), se queda quieto *wait for something that
appears* (1 s); si sigue ahí, retrocede sin la primera espera. Entre dos caminos iguales para rodear
algo, *keep to its side* (Go forward y Go to a point) hace que siga por el que ya había elegido en vez
de cambiar de lado una y otra vez; con 0 se desactiva.

<a id="circulo-de-seguridad"></a>

**Círculo de seguridad**: el círculo rojo discontinuo alrededor de R2 (*safety circle* en Settings).
R2 no avanza mientras haya algo dentro de él por delante (dentro de *circle watched ahead*, 90° a
cada lado por defecto: toda la mitad delantera, que al avanzar se acerca): gira hacia el otro lado
hasta que queda libre. Lo que tiene detrás no lo para. Para pasar entre cosas necesita un pasillo de *half the
body width* (36 cm) a cada lado de su centro; el círculo tiene que ser más ancho que eso. Las
velocidades se pasan a unidades de los pies con la calibración del bridge del Mega (*foot_calibrate*),
así que tras calibrar los límites coinciden con los pies. Cuanto más rápido va, más crece el círculo por delante,
lo que necesita para frenar (*real braking*). Cuando tiene que parar por algo en el camino corta la
velocidad al momento, sin rampa. Los ultrasonidos de delante suman además lo que R2 recorre hasta que
su lectura se da por buena (disparan uno detrás de otro, así que un obstáculo nuevo tarda unos 0,6 s
en aparecer con los cinco de `sensors.yaml`): a 30 cm/s paran unos 18 cm antes. Ese tiempo es
`reaction_s` en `nav.yaml` (pestaña File); `null` lo calcula según cuántos ultrasonidos hay en uso.
No tiene campo en Settings.
Lo que solo ve un ultrasonido o un ToF (una caja baja que el lidar no ve porque pasa por encima) se
recuerda durante *remember what only the sensors saw* (Sensors, 6 s) cuando ya está al lado de R2 y
ningún sensor lo mira, así no gira contra ello; lo que también ve el lidar (una pared, una persona que
pasa) no deja rastro. Con 0 se desactiva; al cambiar de modo se olvida todo.

**Pi 4 y Pi 5**: en un Pi 4 la navegación decide 10 veces por segundo y recuerda lo que solo vieron
los sensores en cuadros de 10 cm; en un Pi 5 (8 GB) decide 20 veces por segundo, en cuadros de 5 cm.
Todos los modos funcionan igual en los dos.

<a id="sensores-perdidos-y-odometria"></a>

**Sensores perdidos y odometría**: un sensor que estaba dando datos y se calla (la Pico
desenchufada, el lidar parado) no se toma como "no hay nada": R2 se para (estado *sensor lost*) y su
lectura sale **LOST** en rojo con los segundos desde su último dato (pasa el ratón por una lectura
para ver su edad). Sin odometría (*/odom*) tampoco se mueve (estado *no odom*); la línea bajo el
estado dice la edad de */odom*, en rojo si falta. En el droide la odometría sale de lo que se manda a
la Mega más la IMU (el nodo *dead_reckoning*); en el simulador, de la sala simulada.

**Settings**: todos los ajustes de cómo se mueve R2 solo están en Setup → [Motion](#setup--motion), una ficha por grupo, cada uno con una explicación escrita bajo su deslizador (nav.yaml; una ficha muestra **● n unsaved changes** mientras un cambio está aplicado pero sin guardar, y el navegador pregunta antes de cerrar la página con él pendiente), por grupos: círculo de
seguridad, velocidad (con *slowing down* para las frenadas suaves y *real braking*, la deceleración con
la que R2 frena de verdad: mídela en el droide), qué hacer cuando se bloquea (Go to a point: cuánto
espera, cuánto retrocede, cuándo cuenta un intento y cuánto tiempo debe quedar libre el camino), la
búsqueda lenta de Go forward, **Patrol and Free roam** (velocidad máxima, radio de Patrol, cada cuánto y
cuánto cambia de rumbo, cada cuánto y cuánto rato se para a mirar, lo grande que tiene que ser una cara
para saludarla, cuánto dura el saludo y lo que espera para otro, cuándo se da la vuelta y lo recto que
vuelve a casa), **Explore** (velocidad máxima, hasta dónde, cuánto tiempo y qué hace cuando lo ha visto todo) y los sensores de distancia. El sonido del saludo y los de mientras mira están en
`nav.yaml` (`wander: hello`, `idle_sounds`). El círculo de seguridad no puede
ser menor de 40 cm (medio cuerpo son 36 cm). El círculo de seguridad tiene que ser más ancho que *half the
body width* y *room to turn* al menos igual: un cambio que lo rompa se rechaza, y la línea de información de la
consola dice por qué (por ejemplo `turn_room: must be at least half_width`).
Con las medidas de R2 en el bloque `body` de `nav.yaml` (viene desactivado), R2 usa su forma real: recto solo
necesita su propio ancho más un margen, así que pasa por puertas por las que el círculo no cabría; mientras
avanza solo gira hasta donde el cuerpo no toque nada, y para girar parado sigue necesitando todo el *room to turn*.
Las medidas van desde el punto por el que gira, y las de los sensores en Setup → Sensors también. Un cambio se aplica al momento (pruébalo en el simulador);
**Save** lo guarda en `~/.config/ros2d2/nav.yaml` y **Defaults** devuelve el grupo de esa ficha a los valores del paquete (pregunta antes; manda el ancho del cuerpo el primero o el
último, para que ninguna de esas comprobaciones rechace un paso intermedio).
Hasta que guardes, R2 usa los de por defecto; un ajuste cambiado respecto al de por defecto sale en
ámbar.

<a id="solo-donde-ve"></a>

**Solo donde ve**: en todos los modos automáticos R2 solo avanza hacia direcciones que cubre algún
sensor en uso y enviando datos, según dónde lo hayas colocado en Setup -> Sensors (la dirección y el
campo de visión de cada uno; no cuentan los sectores ciegos del lidar ni los sensores de suelo). Para
ir hacia delante necesita algo que mire al frente; para ir hacia donde no ve ningún sensor primero
gira y avanza cuando un sensor ya mira hacia allí. Para ir marcha atrás necesita un sensor trasero o
un lidar que vea detrás, con el camino libre: sin eso no retrocede, se para y gira (el estado dice
*no sensor looks behind*). Si nada mira al frente, se queda parado.

<a id="en-la-simulacion"></a>

**Solo en simulación** (Setup → [Advanced](#setup--advanced) → Simulator):
- **Sala**: carga un salón (sofá, patas de mesa y sillas, una caja baja), un pasillo estrecho con
  puerta, varias salas unidas por puertas o un evento con gente (una con la camiseta del color) y
  vallas. R2 vuelve a su salida; encima puedes seguir añadiendo patas, cajas y personas.
  **Reset room** (pregunta antes) deja la sala como empezó y borra el rastro.
- **PS + L2**: el PS + L2 del mando simulado, para arrancar y parar el
  modo que tenga asignado.
- **on / off** junto a cada lectura: simula ese sensor desconectado, para ver qué hace R2 sin él
  (no toca sensors.yaml).

**R2 en 3D** (Live, *3D* o *Both*): lo mismo en 3D, con la nube de puntos del lidar y los conos de los sensores. Arrastra
para girar y usa la rueda para acercar. *3D follows R2* lo mantiene en el centro; *3D room* dibuja la habitación simulada (los dos en *Layers*).

<a id="telemetria"></a>

**Telemetry** (Live → *What it does and why* → *Advanced*): la lectura de cada sensor. La barra se llena cuanto más cerca está algo; la marca
roja es donde R2 se para por ese sensor, y la marca fina la lectura sin filtrar. Un sensor ignorado (mira
[Sensors](#setup--sensors)) sigue en la lista, en gris y marcado *ignored*, y no se dibuja en el mapa. Debajo: qué hace el
navegador y por qué, y si el Mega está conectado (sin él no llega nada a los foot).

La telemetría solo vale si es actual. Cada lectura se fecha con el momento en que la midió la Pi, no
con el que llega al navegador: si la conexión se retrasa y las lecturas llegan con más de medio
segundo de retraso, un aviso en rojo dice cuánto (*Data 2.3 s late: not reliable*), cada fila
muestra *not current* y se ocultan el círculo de espacio libre y los puntos del lidar. En ese caso no
conduzcas mirando la pantalla. La navegación de R2 va en la Pi y no se ve afectada.

### Map and route

![Setup → Motion → Map and route: un mapa nuevo mientras R2 recorre la habitación](media/manual/setup-motion-map.png)

Setup → [Motion](#setup--motion) → **Map and route** usa el mapa guardado o el que se está haciendo. La cabecera del panel dice
qué está haciendo: *off*, *mapping*, o *localize in* y el nombre del mapa.

- <a id="mapa-nuevo-y-guardarlo"></a>**New map**: empieza un mapa nuevo. Lleva a R2 por la habitación (con el mando o con un modo) y el mapa
  va creciendo bajo la vista del suelo: el suelo libre en claro, las paredes en oscuro y lo que aún no
  ha visto, vacío. Se vuelve a dibujar cada 5 s.
- **Save map as…**: guarda el mapa con un nombre (la caja lo pasa sola a minúsculas, sin acentos y con `-` en los espacios). Con él se
  guardan la ruta de patrulla y el sitio donde empezó el mapa. Solo mientras mapea.
- **Localize in ▾**: elige un mapa guardado; R2 busca dónde está en él y tú dices si ha acertado (más abajo).
  Un nombre que no es un mapa guardado se rechaza (*no saved map …*).
- **Map off**: sin mapa; R2 navega solo con la odometría, como antes.

Al terminar de guardar pregunta *Use this map now* o *Keep mapping*. Con la primera deja de mapear y R2 busca dónde está
en el mapa recién guardado; tú lo confirmas, como se explica abajo, y ya navega sobre él.

*New map*, *Localize in* y *Map off* cambian el mapa con ROS2D2 en marcha: no se reinicia nada y la página sigue
conectada. Tarda unos segundos; mientras, la cabecera dice *switching to …* y estos botones esperan. Si se está haciendo un
mapa pregunta antes: lo que no esté guardado se pierde. Lo elegido se mantiene si ROS2D2 se reinicia. Un aviso de la Pi (por ejemplo, que falta la odometría del lidar para mapear) sale como aviso.
El mapa no se cambia mientras conduce un modo automático.

<a id="donde-esta-r2-en-un-mapa-guardado"></a>

**Dónde está R2 en un mapa guardado**: al elegir un mapa guardado, R2 busca solo, parado, el sitio del
mapa que encaja con lo que ve el lidar. No se mueve para hacerlo, y nada se da por bueno hasta que dices
que sí. La línea de encima de los botones cuenta cómo va:

- *87 %: R2 is where the map shows him now*: el mapa se dibuja con R2 donde cree que está, y los puntos del
  lidar deberían caer en sus paredes. El porcentaje es cuántas veces acertó una búsqueda así en casas
  simuladas, no lo bien que encajan los puntos. **Yes, he is here** lo coloca ahí; **No**, no.
- *Cannot find where R2 is*: por debajo del 60 % no ofrece ningún sitio, y dice por qué (hay otro sitio
  igual, un pasillo, o lo que ve no está en este mapa). Marca tú dónde está, o dale la vuelta.
- **Place R2**: pulsa en el mapa donde está, arrastra hacia donde mira y suelta. Lo ajusta a las paredes a
  menos de 80 cm y 30° de tu marca; si no encajan, deja tu marca y lo dice. Después, *Yes, he is here*,
  como siempre.
- **Turn by hand**: gira a R2 una vuelta entera sobre sí mismo con el mando, despacio, con la zona
  despejada y sin gente cerca (las personas tapan las paredes). Así el lidar ve mucho más. *Find R2* acaba
  la vuelta antes.
- **Find R2**: busca otra vez, cuando quieras.

Hasta que dices que sí, R2 no está localizado: un clic en el suelo no manda ningún destino, y lo dice. En
un sitio que se ve igual desde dos lados, el lidar no puede saber cuál es: colócalo a mano. Los mapas
guardados antes del 31 de diciembre de 2026 también valen, algo peor: vuelve a guardarlos para tener la
imagen limpia que usa esta búsqueda.

<a id="destinos-en-el-mapa"></a>

**Destinos en el mapa**: con R2 localizado (*loc ok*), un clic en el suelo en modo *Goal* manda el
destino en el mapa, y el planificador busca el camino rodeando las paredes. Mientras mapea y no está
localizado, el destino va en odometría; en un mapa guardado no se manda hasta que R2 está colocado y
localizado. Un destino en odometría sustituye a uno en el mapa: R2 no vuelve
al antiguo cuando se encuentra otra vez. Mientras mapea, R2 dice a menudo *not localized yet: the map
is still growing*: llévalo un poco más por la habitación, o guarda el mapa y localízate en él.

<a id="la-ruta-de-patrulla"></a>

**La ruta de patrulla**: con *Route point*, cada clic añade un punto a la ruta (hasta 50; solo donde el mapa
conoce el sitio; para mandar a R2 a un punto, pulsa antes *Goal*; en el móvil un toque es un clic, y dos dedos amplían el mapa), dibujada
como puntos ámbar numerados unidos en un bucle; el punto al que va R2 sale relleno. *Clear route* la
olvida. Con ruta, Patrol recorre sus puntos en vez de pasear. Los puntos de ruta necesitan a R2
localizado. Localizado en un mapa guardado, la ruta (o *Clear route*) se guarda con ese mapa al
momento (*route saved with …*); mientras mapea, la guarda *Save as…*.

Bajo los botones, una línea dice qué hace el planificador, en cm (*following · point 2 of 4 · 120 cm
to go*, *no path: goal inside a wall*), y la siguiente qué planificador se usa: *Planner: built-in
A\** en cualquier Pi, *Planner: Nav2* solo en una Pi 5. En una Pi 4 pone *Planner: built-in A\* ·
Nav2: needs Raspberry Pi 5*. Si el hardware no puede patrullar una ruta, el motivo sale en ámbar.
Con Nav2 la primera línea pone *following: following Nav2's plan* o *following: following the route
with Nav2*; un punto de la ruta al que Nav2 no pudo llegar se salta y se nombra (*skipped points 2,
4*). *Cancel goal* para también el destino de Nav2; en Patrol con ruta R2 espera entonces
(*cancelled: waiting for a new goal*) hasta una ruta nueva u otro modo. En Patrol sin ruta no hay
destino de Nav2: R2 sigue paseando con sus propios sensores, igual que con el planificador integrado.
Si los sensores de R2 lo paran ante algo que Nav2 no ve, R2 espera, retrocede un poco y deja que Nav2
lo intente otra vez; tras *give up after* intentos se para (*gave up: the navigator could not get past*)
hasta un destino, una ruta o un modo nuevos. Si se pierde en el mapa, se para en el acto
(*localization lost*). Si a los 15 s (*fallback_s* en nav.yaml) no se ha encontrado, Patrol sigue
paseando solo con sus propios sensores hasta que se encuentre, igual que con el planificador integrado,
y Go to a point se rinde (*gave up: lost on the map*).

---

## Mando a distancia

![La ventana Remote: los dos Navs virtuales](media/manual/remote.png)

El botón **Remote**, en todas las páginas, abre dos PS3 Nav virtuales, el del **foot** y el del
**dome**, para probar cosas en casa sin sacar los mandos de verdad. El Mega los toma exactamente
como Navs reales: los mismos botones hacen lo mismo. Hace falta un firmware del Mega con el Nav
virtual (`ENABLE_VIRTUAL_PAD` en ShadowMD Lite o en el ShadowMD clásico); la etiqueta de cada Nav dice
cómo está:

| Etiqueta | Quiere decir |
|---|---|
| **virtual** | la ventana maneja este Nav |
| **real Nav connected** | hay un mando real encendido: la ventana avisa antes de la primera acción, y si alguien mueve el real, **manda el real** |
| **no Mega** / **this firmware has no virtual Nav** | no hay a quién mandarlo: el Nav sale en gris |

Mientras la ventana está abierta los dos Navs están "encendidos" (su estado sale 20 veces por
segundo, como un Nav real). **Cerrar la ventana, ocultar la pestaña o salir de la página los
apaga**: se suelta todo y el Mega para los motores y los modos él solo, como cuando se pierde un
mando real. Si el seguimiento de caras o un modo automático va con un Nav virtual, cerrar la ventana
con su X o con el botón Remote pregunta antes (una pestaña oculta no puede preguntar). Solo hay una
ventana Remote abierta a la vez, entre todas las pestañas.

### Mandos

- **Clic** en un botón: pulsar y soltar.
- **Mantener un botón 0,6 s**: se queda pulsado (**HOLD**, en amarillo; se pone amarillo en cuanto
  llega al tiempo, así sabes que ya puedes soltar). Luego pulsa otro botón para mandar la
  **combinación**: los mantenidos y ese, a la vez. Mantén más de uno para combinaciones más largas
  (*L2* + *Cross* + una flecha…).
- **Clic en un botón mantenido**, o **Esc**, para soltarlo.
- **El stick**: arrastra la bola; vuelve al centro al soltarla. Un clic en la bola sin moverla es
  **L3**.

### Atajos

![La ventana Remote: Shortcuts](media/manual/remote-shortcuts.png)

La pestaña **Shortcuts** tiene todas las combinaciones que hacen algo, y las manda ella sola con
**un clic**, con una caja para buscar (*holo*, *song*, *panel*, *Patrol*…). Van en tres grupos:

- **Automatic modes**: la combinación de cada modo en Setup → Modes (encender / apagar).
- **Face tracking**: Dome PS + L2 (encender / apagar).
- **MarcDuino actions**: el mapa por defecto de ShadowMD Lite (el de su `CheatSheet.md`). Una
  combinación dada a un modo sale como ese modo, porque ya no hace su acción; las combinaciones
  libres no salen.

La ventana pulsa los botones en el orden en que los lee el Mega: primero los modificadores (Cross,
Circle, PS, L1, L2, L3) y después la flecha; y con el Nav del dome conectado el modificador va en el
otro Nav, como dice la chuleta (*Foot ↑ + Dome Cross*: cada botón dice de qué mando es). Después de
cada atajo la lista espera 1,2 s: el Mega no hace caso a una flecha que llega antes de un segundo
desde la anterior.

<a id="padawan360"></a>

### Con Padawan360: un mando de Xbox 360

![La ventana Remote con un Mega que lleva Padawan360](media/manual/remote-xbox.png)

Si el Mega lleva [nuestro fork de padawan360](https://github.com/BeskarCode/padawan360JoyCon) con `ENABLE_ROS2D2 1`, la ventana es un **mando de Xbox
360** virtual, y el del móvil también: el stick izquierdo mueve los foot y el derecho gira el dome. **Pulsa
antes Start**: como en el de verdad, sin él los foot no se mueven. Los modos se encienden con **L2 o R2 y la
cruceta** (se eligen en Setup → Modes), el seguimiento de caras con L2 + R2 + ←, y **Shortcuts** enseña las
acciones de padawan360 en lugar de las de MarcDuino. Un mando real en uso siempre manda.

La ventana Remote y el móvil comparten los mismos mandos virtuales: solo maneja uno a la vez (el otro
dice *Another device is driving R2*), y sus sticks llegan solo hasta el límite de Setup → Modes.

---

## Móvil

| Live | Controller | Controller, con sus botones |
|---|---|---|
| <img src="media/manual/phone-live.png" alt="Vista del móvil, Live" width="300"> | <img src="media/manual/phone-drive.png" alt="Vista del móvil, los dos sticks" width="300"> | <img src="media/manual/phone-buttons.png" alt="Vista del móvil, los sticks con los botones de cada Nav" width="300"> |

<img src="media/manual/phone-turn.png" alt="El móvil en vertical: gíralo" width="170">

En el móvil la consola es solo lo básico: **qué ve y qué hace R2, y el mando**. Lo demás es para el PC o una
tablet; un móvil que abre Live o Setup acaba en esta vista. Conéctate a la WiFi de R2 (`R2D2`) y abre
**`http://10.42.0.1:8080/phone.html`**. En el iPhone, en Safari, **Compartir → Añadir a pantalla de inicio**
la deja como una app, a pantalla completa y con su icono; en Android funciona igual.

El móvil se usa **en horizontal**. En vertical te pide que lo gires, con STOP arriba igual; si lo giras
mientras conduces, los sticks se sueltan y R2 para. ¿Lo giras y no pasa nada? Quita el bloqueo de rotación
del móvil.

- **Live**: R2 desde arriba con lo que ve (dos dedos amplían, el botón de la esquina lo vuelve a centrar), qué
  está haciendo, el tiempo y la distancia del recorrido, y un botón por cada modo automático con combinación
  en Setup → Modes y otro para el seguimiento de caras. Un toque pulsa la combinación, como en el mando; otro,
  lo apaga. Si la IMU no está nivelada lo dice, con **Level now**: R2 quieto, en suelo plano. Si R2 no está
  calibrado, eso se hace en Setup, en un PC.
- **Controller**: el stick del foot a la izquierda y el del dome a la derecha, bajo los pulgares. **Buttons**
  enseña los de cada Nav (L1, L2, L3, PS, ✕, ○ y las cuatro flechas), pulsados mientras tienes el dedo encima:
  mantén uno y pulsa otro para una combinación. **Los sticks solo llegan hasta un punto**: el 20 % del
  recorrido del mando por defecto (Setup → Modes → Remote and phone), y la Pi los mantiene ahí mande lo que
  mande la página, así que desde el móvil R2 nunca va tan rápido como con el PS3 Nav. Un stick que vuelve al
  centro para ese motor.
- **STOP** (siempre en pantalla): lo suelta todo, cancela el objetivo del go-to y apaga el modo y el seguimiento de caras. Si algo no responde (sin conexión con la Pi, o sin Mega) dice en rojo qué no se ha parado y pide usar el mando: nunca dice "Stopped" si no se ha confirmado.

Mientras la página está en pantalla, el móvil es los dos Navs, encendidos. **Con la pantalla bloqueada,
otra app delante o la página cerrada no manda nada**, y el Mega se para solo, como cuando se pierde un
mando real. Solo un dispositivo maneja a la vez: si está la ventana Remote u otro móvil, este lo avisa y
toma el relevo un segundo después de que el otro se calle. Un Nav real en uso siempre manda.

<a id="modo-invitado"></a>

**Modo invitado** (Setup → Modes): el móvil solo enseña las acciones de MarcDuino, por grupos y con buscador,
y STOP, para prestárselo a alguien. Un toque lanza una; **mantén una pulsada** para hacerla favorita con un
nombre corto, guardada en R2 para cualquier móvil. Es una comodidad, no un candado: lo que mantiene a R2
despacio es el límite de velocidad.

---

## Setup

Setup tiene ocho pestañas, lo más usado primero: **Sensors** (con la IMU), **Cameras and dome**,
**Motion**, **Modes and controllers**, **System**, **Runs**, **Goals** y **Advanced** (el fichero de ajustes y el
simulador). Cada una tiene su dirección (`setup.html#sensors`, `#sensors/imu`, `#cameras`,
`#cameras/dome`, `#motion`, `#modes`, `#system`, `#runs`, `#goals`, `#advanced/file`, `#advanced/sim`); las antiguas
(`#imu`, `#file`) siguen valiendo. Una pestaña con dos partes tiene un interruptor arriba (*Sensors ·
IMU*, *Cameras · Dome*, *File · Simulator*). Motion usa el esquema común de fichas: una lista a la
izquierda; una ficha por grupo con lo básico a la vista, el resto en **Advanced (n)** y un **?** con su
ayuda; y la misma barra de acciones al pie: **Defaults**, **● n unsaved changes**, **Save**. En la pantalla de un ordenador la página no hace scroll: cada pestaña llena la
ventana y sus columnas hacen scroll por dentro. **Save** guarda los ajustes de la pestaña en la Pi (se aplican al
momento); **Save and restart** solo hace falta para la lista de cámaras, así que solo está en la pestaña Cameras.
Pregunta antes, y la Pi no se reinicia mientras conduce un modo automático: la página dice entonces
"Saved, but not restarted" y por qué.

Junto a Save aparece un chip **Unsaved changes** mientras una pestaña tiene cambios sin guardar, y el
navegador pregunta antes de cerrar o recargar la página con cambios pendientes (nunca pregunta si no
hay nada pendiente, y nunca estorba a una parada). Las pestañas se manejan con el teclado: izquierda y
derecha (también Inicio y Fin) pasan de una a otra. Los controles que actúan al momento, sin Save (la
tarjeta Remote, el interruptor *in use* de un sensor, el USB del lidar), llevan al lado el texto
**saves at once**. Cada campo tiene su etiqueta visible, y en una pantalla táctil las pestañas, los
botones de los sensores y los campos tienen tamaño para pulsarlos. A la tarjeta de un sensor se llega
con Tab; Intro o Espacio la elige.

### Setup → Cameras and dome

![Setup, Cameras](media/manual/setup-cameras.png)

A la izquierda, R2 visto desde arriba con el abanico de cada cámara; a la derecha, cada cámara
enchufada a la Pi (o en la WiFi de R2), con:

- **use** (encendida o no), **number** (las flechas la mueven a la izquierda o a la derecha de la
  lista), **size** y **turn** (las dos flechas giran la imagen un cuarto de vuelta a cada lado: 0, 90,
  180, 270°, se ve al momento),
- **points to** y **field of view**: hacia dónde mira en R2, para que el seguimiento con el dome sepa
  dónde está una cara.

*Size* ofrece como mucho los fps a los que este Pi mueve las cámaras: 15 en un Pi 4 y 30 en un Pi 5. Un
fps escrito a mano en la pestaña File sigue ganando; si supera esa cifra, ROS2D2 lo avisa en su log en
cada arranque.

Bajo la imagen de la cámara que usa R2 ven, una línea ensaya su mirada (*staring 1.2 / 2.5 s*,
*CALLED*) sin mover nada; con el modo Gestos encendido, la misma línea dice qué gesto ve.

*Identify* pone cada número sobre su imagen: tapa una cámara con la mano para ver qué imagen se pone
negra. La dirección y el campo de visión se aplican al momento; encender o apagar una cámara o
cambiar el orden necesita **Save and restart**.


<a id="el-dome"></a>

**Dome** (el interruptor *Cameras · Dome* de arriba; `setup.html#cameras/dome`): lo que era la tarjeta
del dome de la Console. Las imágenes de las cámaras, numeradas de izquierda a derecha, con cuántas
caras ve, la mejor puntuación y dónde está la mejor. *Identify* pone el número de cada cámara sobre su
imagen. *Pixelate faces* difumina las caras que encuentra (para fotos y vídeos de eventos); *Show faces*
enseña los recuadros de las caras aunque nada use las caras. Las dos cosas se recuerdan en este
navegador, y Live también las usa. Las imágenes y el dome en 3D solo se siguen mientras Dome está
abierto.

**Dome**: R2 en 3D con el dome girado como la Pi cree que está.

- La barra de debajo es la velocidad del dome (izquierda / derecha).
- *Track* enciende o apaga el seguimiento de caras: el dome gira para mirar a la cara más cercana. Con
  varias personas sigue mirando a la primera, aunque se acerque otra; cuando la pierde espera 2 s con
  el dome quieto (si vuelve, es la misma), y luego elige la cara más grande que vea y la saluda con un
  sonido (`sound_new_face` en `dome_tracker.yaml`).
- *Dome to front* lo vuelve a poner mirando al frente.
- El dome no tiene sensor de posición: su ángulo se calcula a partir de las órdenes de velocidad.
  Cronometra una vuelta entera a velocidad 80 y escribe `360 ÷ segundos` en **°/s at speed 80**.
- *Simulate (no Mega)* prueba el seguimiento sin Mega: las caras se mueven como si la cámara hubiera
  girado. Mientras está activado, al final de los iconos de la cabecera sale un icono ámbar
  de **simulated dome**.
- *Camera view* dibuja hacia dónde mira la cámara.

### Setup → Sensors

![Setup, Sensors: cada sensor elegido enseña su haz y sus ajustes](media/console-sensors-setup.gif)

Tres paneles, como en un editor de código: la **lista** de sensores a la izquierda (una línea cada uno), el mapa y R2 en 3D en el centro, y el **sensor elegido** a la derecha con todos sus ajustes. Los botones « y » pliegan un lateral a una tira estrecha (un clic en la tira lo vuelve a abrir) y el centro aprovecha el sitio; la página lo recuerda.

R2 visto desde arriba, a escala (anillos cada 50 cm), y R2 en 3D (*Top*, *3D* o *Both*).

- **Arrastra un sensor** por el mapa para moverlo. Haz clic en su tarjeta para ajustar hacia dónde
  **apunta**, lo ancho que ve (**field of view**), hasta dónde (**range**), su **altura**, cuánto se
  **inclina hacia abajo** y a qué distancia **se para** R2 por él. R2 se para por un sensor en la mayor
  de dos distancias: la suya propia o el círculo de seguridad (la tarjeta dice dónde cae el círculo para
  ese sensor); una distancia menor no lo acerca más, y el lidar siempre usa el círculo.
- **colour**: cada sensor puede tomar uno de 9 colores fijos (los que ya usa otro salen apagados), que se usa en el mapa, en el 3D, en su
  tarjeta y junto a su conector en la placa (System). El botón de al lado le devuelve el color de su tipo.
- Los **puntos rojos** son sitios cerca de R2 que no cubre ningún sensor; los números bajo el mapa
  dicen cuánto suelo se cubre hasta 50 cm y hasta 100 cm, y hacia dónde está ciego R2. El anillo rojo
  discontinuo es el **círculo de seguridad de la navegación**, para ajustar los sensores contra él.
- Encima de la lista: **Connected only** esconde los sensores que no están midiendo; **Hide all** y
  **Show all** esconden o enseñan de golpe todos los haces (y los puntos del lidar) en el mapa, como
  los ojos de cada tarjeta.
- **Test object**: elige uno (pata de silla, persona, pared, caja baja) y arrástralo: se iluminan
  los sensores que lo verían, con la distancia que leerían.
- **Add sensor** usa el primer conector libre de la placa de la Pico; **Remove** lo quita.
- Cada tarjeta dice si el sensor contesta (*plugged in*, *not responding*...). La bombilla hace
  parpadear el LED de su conector en la placa, para encontrarlo.

<a id="en-uso-o-ignorado"></a>

**In use / ignored**: el interruptor de cada tarjeta. Un sensor que da lecturas falsas se puede
ignorar con un clic: la navegación y el seguimiento dejan de usarlo en uno o dos segundos, pero sigue
midiendo y su lectura se queda en la tarjeta, en gris, para que veas cuándo vuelve a estar bien y lo
actives otra vez. El interruptor se guarda al momento (solo esa línea) y sigue ignorado tras
reiniciar. Si no queda ningún sensor en uso mirando hacia delante, la consola avisa: R2 no se moverá.

<a id="lo-que-ve-normalmente-un-sensor-y-calibrar-el-suelo"></a>

**Normally sees** (qué ve normalmente; cada ToF y cada ultrasonido): lo que lee cuando todo está bien.

![La tarjeta de un sensor de suelo: ve normalmente el suelo, sus márgenes, Calibrate floor y las lecturas que paran a R2](media/manual/setup-sensors-floor.png)

- **Nothing: free** (nada, libre): mira al espacio abierto, y lo que vea más cerca que su distancia de
  parada para a R2. **Check** lo escucha unos segundos, con R2 quieto y nada delante: no debería ver
  nada. Si lee siempre lo mismo, está viendo el suelo o una pieza de R2.
- **The floor** (el suelo): mira hacia abajo (10° como mínimo) y debería leer siempre lo mismo. Si lee
  **más**, o nada, es un escalón; si lee **menos**, algo bajo que el lidar no ve. Las dos cosas paran a
  R2, en todos los modos. *Stops for* ajusta la altura del escalón y la de la cosa, 3 cm cada una al
  principio (hasta 20). Al inclinar un sensor más de 30° se elige solo; lo puedes cambiar.
- **Calibrate floor**: con R2 **quieto en suelo plano y nada delante**, mide unos segundos y guarda esa
  lectura como la normal, al momento. No lo hace si hay un modo automático encendido o si las lecturas
  bailan más de 5 cm. La línea de debajo dice lo que lee, las dos lecturas que paran a R2 y si está
  calibrado; hasta entonces R2 la calcula con la altura y el ángulo. Si mueves o inclinas el sensor, te
  pide calibrar otra vez. Con R2 quieto, también avisa si la lectura se va desviando.

R2 recuerda un escalón durante 30 s, así que no vuelve hacia él cuando ningún sensor lo mira. En Follow y
Come here no olvida el que tenga a menos de 1 m, por mucho que espere: se queda *blocked* hasta que la persona
esté en su lado. Uno falso (un suelo brillante) se quita apagando y encendiendo el modo. **Un solo sensor de suelo en el centro solo ve delante del centro**: yendo a lo
largo de un borde, un foot aún puede llegar a él. No dejes a R2 solo cerca de unas escaleras.

<a id="la-tarjeta-del-lidar"></a>

**La tarjeta del lidar** también ajusta el propio lidar:

- **USB**: *Disconnect* para el motor y desconecta el USB del lidar por software, como si quitaras el
  cable (su driver se para); *Connect* lo vuelve a conectar y el driver arranca en unos segundos.
  Se aplica al momento, sin Save, y al reiniciar la Pi vuelve conectado. El puerto sigue dando 5 V
  (una Pi 4 no puede apagar un solo puerto). Hace falta ejecutar una vez `setup/install_lidar_usb.sh`
  en la Pi.
- **Motor**: *Always*; *Only with an automatic mode* (con R2 quieto no hace ruido; al empezar un
  modo, espera hasta 5 s al lidar antes de moverse; el motor se para 5 s después del último modo);
  u *Off*.
- **Scan mode**: los modos que dice tener el lidar (un C1: *Standard*, 1600 cm; *DenseBoost*, 4000 cm).
  Cambiarlo reinicia solo el lidar unos segundos.
- **Upside down**: si va montado boca abajo.
- **Blind sectors**: ángulos de la vista del propio lidar que se ignoran (la pierna de R2), con borde
  gris en el mapa. El abanico de color del lidar muestra solo lo que ve de verdad: su campo de visión
  menos las zonas ciegas.
- **Adjust** (junto a las zonas ciegas): con el lidar en R2 y nada a menos de 50 cm de R2, busca dónde
  ve el lidar el propio cuerpo de R2 y propone con eso **points to** y la **zona ciega** (R2 es
  simétrico: el centro de lo que lo tapa queda justo detrás; los huecos entre las patas cuentan como
  R2). Si el lidar va colgado, marca **upside down** y pulsa **Save** antes: el lidar mide con lo
  guardado y la medida no lo distingue. Con cambios sin guardar, Adjust te pide guardar. Mientras
  mide, una ventana bloquea la consola (un segundo); después otra ventana muestra la propuesta. La propuesta entra en la tarjeta como cambios sin guardar;
  revisa la zona morada en el mapa y pulsa **Save**. Si hay cualquier otra cosa a menos de 50 cm de R2, no ajusta y dice dónde.
- La línea **lidar**: modelo, firmware, hardware, salud, modo, vueltas por segundo y puntos por
  vuelta. La velocidad del C1 no se puede cambiar (gira a unas 10 vueltas por segundo).

**Save** se aplica al momento: ROS mueve los sensores y el recorte del lidar.

### Setup → Sensors → IMU

![Setup → IMU con una IMU simulada](media/manual/setup-imu.png)

La **IMU BNO085** de la caja ROS2 dice cuánto está inclinado R2, hacia dónde apunta y cómo lo empujan.
Esta pestaña la configura, la nivela y enseña lo que mide. El droide arranca siempre el nodo de la IMU:
sin placa, las píldoras dicen **not connected** y los botones esperan.

- **Telemetry** (el mismo interruptor que System): **Live** solo lee mientras está encendido y la
  pestaña abierta.
- **Píldoras**: conectada (o simulada), tramas por segundo, errores de checksum (cableado o velocidad),
  puerto, postura de la caja y si está **nivelada** (levelled). Mientras no esté nivelada (nunca se niveló, o marca más de 10° estando quieto), una franja roja bajo la cabecera de todas las páginas lo avisa, con un botón a esta pestaña, y R2 no arranca ningún modo automático; el mando conduce como siempre.
- **Live**: la **esfera** es el mundo visto desde R2: cielo arriba, suelo abajo, una línea cada 10° de
  cabeceo y el rumbo alrededor; las flechas son R2 (X roja adelante, Y verde a la izquierda, Z azul
  arriba) y la **amarilla** es la aceleración sin la gravedad. Se arrastra para mirarla desde otro lado.
  Al lado, R2 **de lado** (cabeceo, frente abajo +), **de frente** (alabeo, izquierda abajo −) y **desde
  arriba** (rumbo y lo rápido que gira); la **inclinación** (ámbar por encima de 10°, roja por encima de
  20°); las barras de aceleración con el 0 en medio; el **golpe** (bump), el más fuerte del último
  segundo (ámbar por encima de 6 m/s²), y el giro de los últimos 10 s.
- **Setup**: **In use** (apagado, el nodo sigue informando aquí pero no da nada a la navegación), el
  **puerto** (Enter para aplicarlo), la **caja** de pie (placa en el suelo) o tumbada (placa en el
  tabique), qué flecha de la placa apunta al **frente de R2** y **girar a la izquierda sube el rumbo**
  (desmárcalo si baja). Cada cambio lo guarda al momento el nodo de la IMU en `~/.config/ros2d2/imu.yaml`.
- **Level here** (nivelar aquí): con R2 **quieto en suelo plano**, la inclinación con la que queda la caja
  (unos 10°, o boca abajo con la caja tumbada) pasa a ser 0, y se guarda. Mira el último segundo: si R2 se ha
  movido u oscila más de 1°, no guarda nada, deja la anterior y sale un aviso con **Level again** para
  repetirlo cuando se quede quieto. Si lo nivelado no encaja con la postura elegida, sale un aviso.
- **Heading to 0** (rumbo a 0): hacia donde apunta R2 ahora es el rumbo 0, **hasta que el nodo de la IMU
  se reinicie** (el chip cuenta el rumbo desde que se enciende, así que no se guarda).
- **Forget the calibration** (pregunta antes): vuelve a la inclinación en bruto de la placa.
- **Check it**, la primera vez: los pasos se marcan solos al llegar tramas, al inclinar el frente de R2
  hacia abajo y al girarlo a la izquierda (si el rumbo baja, ofrece **Invert it**); el último, con los
  motores del foot en marcha, lo marcas tú con **Done**.

Sin la placa, `ros2 run r2_imu_bno085 bno085_node --ros-args -r __node:=imu -p simulate:=true` (parando
antes el nodo de la IMU del droide) enseña una IMU de mentira, como en la imagen. La simulación del
droide (`sim:=true`) lee la placa real como siempre, así que también se puede ver y nivelar ahí;
nada de la simulación la usa.

### Setup → Motion

Todos los ajustes de cómo conduce R2 solo (`nav.yaml`; lo que hace cada uno está en
[Navigation](#navigation)), una ficha por grupo en la lista de la izquierda, más **Map and route** (mira
[Map and route](#map-and-route)). Cada ficha enseña lo básico; el resto está en **Advanced (n)**,
plegado, y su **?** muestra la ayuda:

| Grupo | Básico (a la vista) | Avanzado (plegado) |
|---|---|---|
| Safety circle | safety circle, slow down from | circle watched ahead, half the body width, arrived within |
| Speed | top speed, top turn, acceleration | slowing down, real braking, turn acceleration, drive power cap, turn power cap |
| Blocked (Go to a point, Patrol) | when blocked, may back up | give up after, wait for the way, back up, backing-up speed, a try after, clear for |
| Go forward | search turn speed, room to turn | free to leave, search when gap beyond, boxed in under, stuck after, wait before backing up, keep to its side, wait for something that appears |
| Patrol and Free roam | top speed, Patrol radius | new course every, from, … to, course change, from, … to, stops to look, looks round for, from, … to, says hello to a face from, hello lasts up to, no new hello for, turns away after, back towards the start ± |
| Explore | top speed, how far from the start, time limit | all seen: back to the start |
| Sensors | smooth the distance sensors | remember what only the sensors saw |

Un deslizador se aplica al momento (pruébalo en el simulador); **Save** guarda todos los grupos en
`~/.config/ros2d2/nav.yaml`; **Defaults** devuelve el grupo de esa ficha a los valores del paquete
(pregunta antes). Un grupo con cambios sin guardar lleva **●** en la lista, y su ficha dice cuántos
(**● 2 unsaved changes**). `setup.html#motion` la abre.

<a id="calibrar-la-conduccion"></a>

**Drive calibration** enseña a los modos automáticos cómo te gusta que se mueva R2 y cuánta
potencia necesitan tus motores en tu suelo. Conduces tú con el mando; aquí R2 no se mueve solo. Hazlo con sitio alrededor.

![Drive calibration: las doce pruebas de un suelo, una con su dibujo y lo medido, y los ajustes de ahora y los nuevos](media/manual/setup-motion-drive.png)

1. **New floor**: ponle nombre (Jardín, Casa, Evento…). Cada suelo guarda sus propias pruebas.
2. Elige una prueba, pulsa **Record**, haz lo que dice y pulsa **Done**. Son doce: quieto, arrancar despacio, tu paso
   normal, giros en el sitio, curvas y marcha atrás.
   Un dibujo animado enseña el camino en el suelo y hacia dónde va el stick. Mientras graba ves en directo la velocidad, el
   giro y la fuerza, y lo que la prueba espera: un tic verde cuando ya lo ha visto, un círculo gris si falta y una cruz
   roja si no es lo que se pedía.
3. Ves lo que se ha medido. **Happy with this?** (¿te vale?): **Keep** la guarda y **Record again** la repite; si ya
   había una, salen las dos juntas. Si una prueba no vale, dice por qué (corta, hacia el otro lado…). Cualquiera se
   puede volver a grabar otro día.
4. **Settings from** *el suelo* enseña los ajustes de ahora y los nuevos. **Apply** los usa en el momento y los guarda; **Undo** vuelve
   a los de antes. Las pruebas que no hagas dejan sus ajustes como están.

**R2 no arranca ningún modo automático hasta que está calibrado**, igual que con la IMU sin nivelar: cada droide tiene sus motores,
su peso y su suelo. Una franja roja bajo la cabecera de todas las páginas lo avisa, con un botón que lleva aquí, y el mando conduce como
siempre. Cuenta como calibrado cuando has guardado y aplicado todas las pruebas; si queda algún ajuste sin medir, **Apply** dice
cuántos. El simulador no necesita calibración.

**Edit by hand** (editar a mano) es para usuarios avanzados y solo sale con R2 ya calibrado: los once ajustes en uso, cada uno con sus
límites. Es bajo tu responsabilidad: nadie ha medido esos valores en tu droide, y uno malo puede hacer que R2 vaya demasiado rápido, a tirones
o que frene tarde. Cambia uno cada vez, poco, y pruébalo en un sitio despejado, lejos de la gente y con el mando en la mano. **Undo** deshace el último cambio.

Nunca cambia las distancias que R2 guarda con la gente y las cosas, ni los límites del Mega. Necesita el lidar, la IMU y
que el Mega escriba sus líneas de los motores (`SHADOW_VERBOSE`). Después de Apply, pruébalo en un sitio despejado y con
el mando en la mano. Se abre con `setup.html#motion/drive`.

<a id="ajustes-guardados"></a>

**Saved settings** (la última de la lista) guarda con un nombre cómo se mueve R2, para volver a ello si los ajustes nuevos
van peor: todo lo de Motion y lo que puso la calibración.

![Saved settings: unos guardados, en uso ahora](media/manual/setup-motion-saved.png)

- **Save as…** guarda los ajustes de ahora (*Jardín, buenos*). Guarda los que funcionan antes de probar otros.
- **View** enseña todo lo que llevan, sin usarlos, al lado de los ajustes de ahora; arriba puedes elegir otros cualesquiera para comparar
  los dos. Lo distinto sale en ámbar, y *Only what is different* esconde el resto.
- **Apply** enseña primero qué cambia, del valor de ahora al guardado, y después los usa en el momento. Los ajustes de ese
  instante se quedan como *Before the last load*: siempre se puede volver.
- *In use* marca los que son iguales a los de ahora; los demás dicen cuántos ajustes son distintos.
- **Edit by hand** los aplica y los abre en Drive calibration para editarlos (lee antes su aviso, más arriba).
- **Repeat tests** los aplica y abre Drive calibration en un suelo con su nombre: graba otra vez solo las pruebas que quieras y pulsa
  **Apply**; los ajustes de las que no repitas se quedan como estaban. Después, **Save…** con el mismo nombre los sustituye.
- **Export** descarga unos como fichero, para tener una copia fuera de la Pi o llevarlos a otra. **Import…** añade a la lista los de
  un fichero; no cambia nada hasta que pulsas **Apply**. Pregunta si el fichero es de este mismo droide: con los ajustes de otro, R2 cuenta
  como no calibrado y no arranca ningún modo automático hasta que hagas la calibración.

Los de nuestro droide están en [`setup/droids/nandomadrid-r2d2.json`](setup/droids/nandomadrid-r2d2.json), como ejemplo.

Algunos ajustes (las medidas del cuerpo, los sonidos, los del mapa) solo se leen al arrancar ROS2D2: si cambia uno de esos,
avisa. No se carga nada mientras conduce un modo automático. Se guardan en la Pi, en `~/.config/ros2d2/saved/`. Se abre
con `setup.html#motion/saved`.

### Setup → Modes and controllers

![Setup, Modes](media/manual/setup-modes.png)

La columna de la derecha (Colour to follow, Come here, Gestures, Remote and phone) enseña una sección a
la vez: un clic en un título la abre y pliega las demás; la página recuerda la abierta.
La lista de modos de la izquierda funciona igual: un modo enseña su dibujo (lo que hace) y los demás
ocupan una línea, nombre y combinación; un clic en el nombre de un modo abre su dibujo. En Gestures,
cada gesto es una línea con su icono (al pasar el ratón sale la descripción completa), en dos columnas;
las explicaciones de Come here y Gestures están tras su *How it works*.

Cada modo automático se enciende con su propia **combinación del mando**; pulsarla otra vez lo
apaga, y tocar el stick devuelve el control al momento. Solo se ofrecen las combinaciones que
ShadowMD Lite deja libres (flecha + L3 del otro Nav, flecha del Dome + L2, + L2 + Cross o + L2 +
Circle, y Foot PS + L2), así un modo no pisa ninguna acción de Shadow; un modo que ya tenga una de
Shadow la conserva, marcada, con un aviso para elegir una libre. *Dome PS + L2* es el seguimiento de
caras y no se puede dar a un modo.
*Go to a point* es solo para el simulador: sirve para probar la distribución de los sensores antes de
montarlos (sin encoders en las ruedas, en el droide su posición deriva). *Patrol* y *Free roam* son el
paseo lento mirando a la gente (mira [Navigation](#navigation)). *Explore* hace el mapa del sitio, y necesita el
mapa encendido. Free roam y Explore no tienen combinación hasta que se la das.

Arriba, **Foot Nav PS + L2 starts**: el modo que arranca PS + L2 en el mando del foot, un icono por modo
(al pasar el ratón sale su nombre), y **Stop** (mira [Navigation](#navigation)).

<a id="remoto-y-movil"></a>

**Remote and phone** (debajo del color): hasta dónde llegan los sticks de los Navs virtuales (de 15 a
100 %, 20 % por defecto; por debajo de 15 % el stick del foot se quedaría en la zona muerta de ShadowMD), el modo invitado del móvil y el enlace a la vista del móvil. Se guarda en
cuanto cambia (`remote.yaml`).

| | |
|---|---|
| ![Go to a point](ros2_ws/src/r2_web/www/img/modes/goto.svg) | ![Go forward](ros2_ws/src/r2_web/www/img/modes/forward.svg) |
| ![Patrol](ros2_ws/src/r2_web/www/img/modes/patrol.svg) | ![Follow a colour](ros2_ws/src/r2_web/www/img/modes/follow.svg) |
| ![Free roam](ros2_ws/src/r2_web/www/img/modes/free.svg) | ![Come here](ros2_ws/src/r2_web/www/img/modes/come.svg) |
| ![Gestures](ros2_ws/src/r2_web/www/img/modes/gestures.svg) | ![Explore](ros2_ws/src/r2_web/www/img/modes/explore.svg) |

<a id="seguir-un-color"></a>

**Follow a colour**: ponte algo de un color claro, **haz clic sobre él en la imagen de la cámara** y
mira cuánto de la imagen coincide (lo que coincide se pinta en magenta). Sus deslizadores ajustan lo
parecido que tiene que ser el color, la distancia a mantener, la velocidad máxima y cuánto tiempo
busca cuando lo pierde. Con la cámara del dome ESP32-P4 (`firmware/r2_domecam_p4`) es la propia
cámara la que busca el color mientras R2 lo sigue, así que no viaja vídeo por la WiFi; con las demás
cámaras lo busca la Pi en el vídeo, como antes. Si la cámara pierde el color un momento (hasta 1 s),
R2 sigue los puntos del lidar donde estaba la persona (estado *tracking*). Si lo pierde más tiempo,
se para, gira el cuerpo hacia donde la vio por última vez y busca con el dome, primero por ese lado.
Cualquier cosa dentro de su círculo de seguridad por delante, aunque esté a un lado, lo para, como en
los demás modos.

La pestaña va en tres columnas: los modos, cada uno con su combinación y un dibujo pequeño de lo que
hace; la imagen de la cámara para hacer clic en el color; y los ajustes del color.

<img src="media/manual/setup-modes-come.png" alt="Setup, Modes: la tarjeta Come here" width="460">

<a id="r2-ven"></a>

**R2 ven** (*Come here* en la consola): míralo fijamente y viene hacia ti. Necesita la cámara del dome
ESP32-P4 (`firmware/r2_domecam_p4`), la única que dice si una cara mira de frente; la consola dibuja
en azul los recuadros de esas caras en la imagen de la cámara. Cuando alguien lo ha mirado durante
*stare time* (2,5 s por defecto) sin moverse (*how still the stare must be*), R2 gira el cuerpo hacia
esa persona, alinea el dome, comprueba con el lidar que hay alguien donde dice la cara (si falla,
vuelve a esperar; mira a otro lado y vuelve a mirarlo para llamarlo otra vez) y avanza hasta
detenerse a *stops in front of you* (100 cm) de ti, sin pasar de *max speed* (30 cm/s). Ignora a quien
esté más lejos de *farthest he answers* (400 cm) y, cuando ha llegado, espera *wait to be called again*
(5 s) antes de atender otra mirada. Si te pierde por el camino, te busca con el dome durante *search
time* y se para; si algo le impide llegar hasta ti durante 10 s (un obstáculo, un sensor perdido) se
rinde igual, y tienes que mirar a otro lado antes de volver a llamarlo. Al arrancar R2 ven, la cámara
vuelve a buscar caras y recibe cuánto de frente debe mirar una cara para contar: `frontal_tol` en
`modes.yaml` (pestaña File; 0,05-0,5, 0,25 por defecto, cuanto más bajo, más exigente). Si deja de
llegar el ángulo del dome durante más de 1 s, no hace caso a las caras y la tarjeta dice *no dome
angle*. Como todos los modos, solo arranca desde el mando: R2 ven no tiene combinación hasta
que le das una (o lo eliges en *PS + L2 starts*), y tocar el stick te devuelve el control al
instante. Los sonidos (al arrancar, al parar, al ser llamado, al llegar y al perderte) se ajustan en
`modes.yaml` (pestaña File). Mientras está encendido, la tarjeta dice qué está haciendo (*waiting for
someone to stare*, *turning to you*, *coming*, *arrived*, *lost you*), y la página Navigation también,
bajo el estado de la navegación. La seguridad no cambia: el círculo de seguridad, el frenado y el
sensor de suelo funcionan como en cualquier modo y R2 nunca marcha atrás.

<a id="gestos"></a>

**Gestos** (*Gestures* en la consola): R2 lee gestos de la mano y cada uno hace lo que le asignes, una
vez. Necesita la cámara del dome ESP32-P4: en este modo la cámara busca caras a tamaño completo y, al
lado de la cara más grande, manos y su gesto (*one*, *two*, *three*, *four*, *five* (palma abierta),
*like* (pulgar arriba), *dislike* (pulgar abajo), *ok* y *call* (pulgar y meñique)), así que levanta
la mano **al lado de la cara**; sin una cara en la imagen ningún gesto cuenta. Mantén el gesto
durante *hold the gesture* (0,7 s): R2 toca el *recognised sound* (vacío: ninguno) y hace la acción
una vez. Para repetirla, baja la mano un segundo o cambia de gesto; después de una acción espera
*wait after an action* (2 s). Al arrancar el modo, un gesto que ya estés haciendo no cuenta: baja la
mano primero.

En la tabla de la tarjeta cada gesto tiene **nothing** (nada), **Come here** (R2 viene hacia la cara
que está junto a la mano, con todas las comprobaciones y ajustes de R2 ven; al llegar o al perderte
vuelve a escuchar gestos), una **combinación del mando** (se pulsa en los Navs virtuales como los
atajos del Remote; solo se ofrecen las de MarcDuino, nunca una que arranque un modo ni la del propio
modo Gestos, así que ningún
gesto mueve a R2 salvo R2 ven) o una **orden de MarcDuino** (va al Mega tal cual, p. ej. `S1:$12`,
aunque no esté en ninguna combinación). *call* empieza como R2 ven y el resto sin nada. Una
combinación necesita un Nav (real o el del Remote) en el mando que usa, y no se pulsa mientras la
ventana Remote está conduciendo (la tarjeta dice *pad busy*); si tocas el Nav real a mitad de la
combinación, el Mega la corta y la tarjeta dice *cut: the real Nav was used*. Mientras R2 viene
porque se lo has pedido con un gesto, la línea dice *Come here is on its way*. Con el modo encendido, la tarjeta y la
línea bajo la imagen de la cámara en *Cameras* dicen qué ve (*holding like 0.4 / 0.7 s*, *done like
-> md:S1:$12 · lower your hand to do it again*, *no face*); en la imagen, cada mano sale en un
recuadro morado con su gesto. El Mega necesita ShadowMD Lite con el modo gestures: uno más antiguo
rechaza la combinación del modo y el puente del Mega lo anota como *update the Mega firmware* (Explore necesita uno aún más nuevo). Hasta
qué distancia de R2 funciona un gesto queda por medir en el droide.

### Setup → System

![Setup, System: la placa Pico en directo (lecturas, LEDs y su pantalla), la telemetría y el log del Mega](media/manual/setup-system.gif)

Dos tarjetas: a la izquierda, lo que la Pi detecta y la placa de la Pico en directo; a la derecha, un
bloque por cada parte (la Raspberry Pi, la placa de la Pico y cada cámara del dome) con su
telemetría, y un botón que abre sus detalles y ajustes en una ventana aparte.

<a id="lo-que-la-pi-detecta"></a>

**Arriba, lo que la Pi detecta**: una tira con el Mega, la Pi, el lidar, la placa de la Pico y cada
cámara, en verde si están y en gris si no, unidos por los cables USB (verdes cuando están los dos
extremos). Sabertooth, SyRen, MarcDuino y los mandos no salen: la Pi no los puede ver.

<a id="la-placa-de-la-pico-en-directo"></a>

**La placa de la Pico, en directo** (firmware de la Pico 0.3.0 o posterior): una copia de la placa
real, a escala y con cada pieza en su sitio del PCB: los conectores, la Pico, el pulsador DISPLAY y
la pantalla de 0,96" en su módulo, a su tamaño. Mientras la pantalla enseña un sensor, su conector
lleva un marco amarillo y una flecha lo señala (en la pantalla *all*, todos los conectores con
sensor), para seguir fácilmente los pasos del botón DISPLAY. El LED de cada conector se enciende y
parpadea como el real, con la lectura del sensor al lado; también el LED verde de la propia Pico
(parpadea hasta que la Pi está, luego queda fijo: firmware de la Pico 0.4.1); la
pantalla enseña la imagen de la pantalla real, píxel a píxel. El botón **DISPLAY** funciona como el
real: un clic es una pulsación y mantenerlo 3 s apaga la pantalla (mientras lo mantienes se llena
una barra). El ciclo del botón: logo → todos los sensores → VL1 … US5 → IMU → todos los sensores (firmware de la
Pico 0.4.0). La página IMU enseña el cabeceo, el alabeo, el rumbo, lo rápido que gira y la inclinación
de la BNO085, con una barra de inclinación, que la Pi le manda mientras se ve; sin la IMU dice NOT
CONNECTED. *IMU* también está en el selector de pantallas.
Si pulsas el botón de la placa, la copia lo sigue. PWR se enciende cuando responde algún
HC-SR04 (necesitan sus 5 V); si no responde ninguno sale punteado, porque la Pico no lo puede saber.
La placa solo manda esto mientras esta pestaña está abierta.

![Setup, System: telemetría](media/manual/setup-system-telemetry.png)

<a id="lo-ocupada-que-va-cada-parte"></a>

**Telemetry** (el interruptor verde): lo ocupada que va cada parte, leído solo mientras está
encendido y esta pestaña abierta. Los indicadores están siempre: **en color** mientras está
encendido, **en gris** con los últimos valores (o vacíos) mientras está apagado. Cada valor es un
anillo con sus zonas de color (verde, ámbar, rojo), relleno hasta el valor con el color de su zona;
al pasar el ratón se ven el rango visto y los límites. **every** elige cada cuánto se lee (de 1 a
30 s; a la Pico se le sigue pidiendo cada 2 s para que no deje de mandarla).

- **Raspberry Pi**: SD libre, RAM libre, CPU (y cada núcleo) y temperatura, con sus zonas normal,
  caliente y de freno; debajo sale el aviso de tensión si lo hay. **Switch to simulation** / **Switch to
  real droid** cambia lo que lleva ROS2D2, y está también en Advanced → Simulator (pregunta antes, no mientras conduce un modo
  automático; ROS2D2 se reinicia, unos 30 s; en la simulación la IMU sigue siendo la placa real, así
  que también se puede nivelar ahí). **Restart** (reiniciar) y **Shut
  down** (apagar), cada uno pregunta antes, no funcionan mientras conduce un modo automático y paran
  antes el motor del lidar: después de Shut down, espera a que el LED verde de la Pi deje de
  parpadear (unos 20 s) antes de cortar la batería; nunca la cortes con la Pi encendida (se puede
  estropear la microSD). Para encenderla no hay que hacer nada: arranca sola al volver la corriente.
  Hace falta ejecutar una vez `setup/install_power.sh` en la Pi. **Details**: su nombre, cuánto
  lleva encendida, sus direcciones (cable y WiFi de R2), las versiones del sistema y de ROS 2, la del
  software, y **R2's WiFi**: el punto de acceso propio de R2 (al que se conecta la cámara del dome)
  elige el canal más tranquilo entre el 1, el 6, el 11 y el 13 cada vez que arranca; una barra por canal
  enseña lo ocupado que está (verde libre, ámbar ocupado, rojo muy ocupado; ● el que está en uso).
  **Check now** vuelve a mirar sin cortar nada. Un escaneo no ve todo el ruido, así que **Test the
  channels** pone el punto de acceso en cada canal por turno, hace ping a la cámara del dome en cada
  uno y se queda en el que menos pierde (unos 2 minutos, las cámaras se cortan mientras); una barra
  por canal enseña el % perdido y los ms. Desde entonces el punto de acceso arranca en ese canal, y
  en cada arranque la Pi lo comprueba con la cámara y repite la prueba ella sola si pierde más de un
  2 %. Conviene repetirla al llegar a un sitio nuevo (un evento). Hace falta ejecutar una vez
  `setup/install_wifi_channel.sh` en la Pi.
- **Placa de la Pico**: la carga de cada núcleo, el bus I2C y la temperatura del chip. **Settings**:
  si está conectada, su firmware, cuánto lleva encendida, las lecturas por segundo de cada sensor, y
  - **sus ajustes**: cuánto tiempo sigue encendida su pantalla, el brillo y cuándo se encienden sus
    LEDs (*only with the display on*, *always on*, *on, only the ones connected*, *always off*,
    *only the ones failing*); encender la pantalla (con la pantalla que elijas) o apagarla;
    *Identify* hace parpadear el LED de un conector;
  - **su firmware**: *Check for update* pregunta a GitHub; *Flash firmware* lo descarga, compila y
    graba desde la Pi (unos minutos; no mientras conduce un modo automático); la ventana se queda
    abierta con una barra de progreso hasta que dice que ha terminado. Si la copia falla, *Retry* lo
    vuelve a copiar sin compilar.
- **Cada cámara del dome** (cada cámara de red de cameras.yaml, preguntada por la Pi): temperatura
  del chip, lo ocupado que va cada núcleo (núcleo 0: WiFi y web; núcleo 1: el buscador de caras o de
  color) y la señal WiFi. **Details**: cuánto lleva encendida, cuántas veces ha arrancado y por qué
  arrancó la última vez (*crash*, *watchdog* o *brownout* salen en rojo), cuántas veces se le ha
  caído la WiFi y por qué, lo rápido que contesta, qué está buscando y a qué ritmo, sus clientes, la
  memoria y el firmware (y la partición desde la que arranca: *on trial* justo después de actualizarla).
  Una cámara con firmware antiguo enseña solo una parte. **Update firmware** (cámara ESP32-P4): compila
  `firmware/r2_domecam_p4` en un ordenador, pulsa el botón y elige `build/r2_domecam_p4.bin`. La Pi
  se lo manda a la cámara por la WiFi de R2; la cámara lo comprueba, arranca con él (medio minuto sin
  caras) y, si el firmware nuevo no vuelve a la WiFi, vuelve al que tenía. No con un modo automático
  en marcha. La primera vez la cámara lo necesita por USB (`firmware/r2_domecam_p4/README.md`).

  <img src="media/manual/setup-system-camera-firmware.png" alt="Details de una cámara del dome: su firmware y Update firmware" width="560">


Entre los anillos de la Pico está la **memoria** que usa (con su firmware del 2026-12-19 en adelante;
con uno anterior sale –, nunca un error). Debajo de los bloques, el **Mega log**: todo lo que se manda
al Mega (→) y sus respuestas (←), con *Pause* y *Clear*; solo se sigue mientras System está abierto.

### Setup → Runs

Cada modo automático se graba solo, desde que empieza hasta que para: no hay nada que activar.
**Runs** (`setup.html#runs`) los lista, el más nuevo arriba: cuándo, qué modo, cuánto duró, cuánto
anduvo, cuánto ocupa y **por qué terminó** (cogiste el mando, se apagó con el botón, se desconectó el
Mega, empezó otro modo, o el motivo de la propia navegación). *sim* marca una ejecución en el
simulador y *kept* una que guardas. Al terminar un modo, Live avisa: **Run saved — Setup → Runs**.
Mientras se carga una larga, una barra dice cuánto ha llegado.

![Setup → Runs: el calendario y la lista, y un Go forward real de 196 m en 13:42: las gráficas, el mapa que vio R2 con su camino, qué decidió el navegador en el cursor y la lista de lo que pasó](media/manual/runs.png)

**Find runs**, al lado de la lista, sirve para cuando hay muchos:

- **El calendario** enseña cuántos recorridos tiene cada día, más verde cuantos más haya. Las flechas cambian de mes. Haz
  clic en un día para ver solo los suyos, y otra vez en el mismo para volver a verlos todos.
- **Distance** (metros) y **Time** (minutos): el mínimo, el máximo o los dos. Se suman al día elegido, y el calendario
  cuenta solo los recorridos que cumplen.
- **Sort by** ordena por fecha, distancia o tiempo, en los dos sentidos.
- **Clear** quita el día y los límites. Un clic en **Find runs** pliega el calendario y los límites y
  estrecha el panel, para dejar más sitio a las gráficas.

La lista de recorridos y **What happened** se pliegan al lado, como los paneles de Sensors (las flechas de su
título), para dejar más sitio a las gráficas y al mapa; el navegador lo recuerda.

Dos barras reparten el sitio: una entre las gráficas y el mapa, y otra entre el mapa y la decisión de debajo. Se arrastran,
y con doble clic vuelven a como estaban. El navegador también lo recuerda.

La más nueva se abre sola; elige otra para abrirla. Todo sigue a **un solo cursor**: pasa el ratón por las gráficas para mirar,
haz clic para fijar un momento, **←** / **→** avanzan una muestra y **Play** (1x o 2x) reproduce la
ejecución a velocidad real.
La lista **What happened** va con él: se desplaza hasta lo que pasaba en ese momento y lo marca.

![El mismo recorrido con Find runs plegado: lo que decidió el navegador y cada orden enviada a los pies van con el cursor](media/manual/runs-list.png)

![Runs con los dos paneles plegados y el mapa ampliado: más sitio para las gráficas y el mapa](media/manual/runs-zoom.png)

- <a id="el-recorrido-desde-arriba"></a>**Desde arriba**: el mapa que R2 lleva visto hasta el cursor (gris), su camino entero (verde), R2 en el instante del cursor
  (amarillo: hacia dónde mira; rojo discontinuo: el círculo de seguridad) y los puntos del lidar del
  barrido más cercano a ese momento, dibujados desde donde estaba R2 al tomarlo (el resumen guarda uno
  por segundo). Las ejecuciones grabadas antes de esta vista lo dicen.
  Arrastra para moverlo y usa la rueda para el zoom; **Whole run** (o doble clic) lo enseña entero otra vez. Con
  zoom, **Play** mantiene ese nivel y sigue a R2; arrastra mientras corre para mirar otra parte.
- <a id="la-decision"></a>**La decisión**, debajo: el tiempo y el estado del navegador, su motivo en palabras, **quién paró a R2**
  con un enlace a los ajustes de ese sensor, la velocidad
  y el giro que eligió frente a lo que hizo R2, y una tabla con cada sensor de distancia: **Raw** (lo
  que leyó), **Filtered** (lo que creyó el navegador) y **Stops at** (dónde para a R2 ese sensor;
  *never* para el lidar, que lo para con el círculo de seguridad; en un sensor de suelo, las dos
  lecturas: por debajo de la primera, algo bajo; por encima de la segunda, falta suelo). En **negrita**:
  el que paró a R2. En **rojo**: un sensor que lee dentro del círculo de seguridad (los de suelo
  nunca). Las ejecuciones antiguas no tienen ni lectura filtrada ni distancia de parada.
- **La franja** encima de las gráficas: cada decisión del navegador como un tramo, las paradas en
  rojo y la búsqueda de una salida en ámbar; al pasar el ratón da su motivo, y un clic pone el cursor en su inicio: lo que leían los sensores
  justo antes de decidir.
- <a id="las-graficas"></a>**Las gráficas** comparten el eje de tiempo: **Speed** (lo que pidió la navegación, azul, y lo que
  midió el lidar, naranja), **Turn** (lo pedido y lo que midió la IMU), **Motor units** (avance y giro
  que se mandan a los pies), **Distance ahead** (el punto más cercano del lidar en ±30° y el sensor de
  distancia más cercano) y **Sensors (raw)**, una curva por sensor con el radio de seguridad
  discontinuo; un clic en el nombre de un sensor oculta o muestra su curva. Un hueco en una línea es un
  momento sin medida (por ejemplo, sin la odometría del lidar), no un cero.
- <a id="lo-que-paso"></a>**What happened**, a la derecha (debajo en una pantalla estrecha): los estados de la navegación y sus motivos, sus paradas, los avisos de los
  lazos, lo que se mandó al Mega y sus líneas AUTO y ERR, y el final. Se iluminan los eventos cercanos
  al cursor; un clic en uno pone el cursor en él.

- <a id="recorrido-en-lichtblick"></a>**Open in Lichtblick** abre el recorrido en la aplicación Lichtblick de este ordenador, leído de la Pi (sin
  descargar nada). Necesita lo mismo que [el botón de Live](#r2-en-directo-en-3d-en-lichtblick); si no se abre nada, una ventana dice qué falta.
- **Download bag** descarga la grabación entera (`.mcap`): se reproduce en un PC con
  `tools/replay_run.py` ([cómo](tools/README_replay.md#repetir-una-ejecución-en-el-pc)), o se abre en [Lichtblick](https://github.com/lichtblick-suite/lichtblick) (gratis, sin cuenta): [cómo, y cómo ayuda a afinar la navegación](tools/lichtblick/README_es.md).
- **Keep** salva una ejecución de la limpieza automática; **Unkeep** la devuelve.
- **Delete** la borra de la Pi (pregunta antes; no se puede deshacer). La que se está grabando no se
  puede borrar.

<a id="tiempo-y-distancia-que-ha-andado-solo"></a>

**By itself** (arriba): cuánto tiempo y cuánta distancia ha andado R2 solo, en total y en cada modo, con el
recorrido más largo. Las ejecuciones borradas siguen contando; las del simulador no. La distancia sale de la
odometría del lidar.

<a id="cuantos-recorridos-se-guardan"></a>

**Keep the newest … runs, at most … GB** (encima de la lista): cuántas guarda la Pi, al principio 50
ejecuciones y 5 GB; manda el límite que se alcance antes. Después de cada ejecución, las más viejas se van
solas; las guardadas con Keep no cuentan y nunca se borran. Al lado, lo que ocupan ahora. Si un límite más
bajo supone borrar ejecuciones, **Save** dice antes cuántas y de cuándo, y no hace nada si cancelas. Con menos de 2 GB libres en la tarjeta no se graba.

### Setup → Goals

![Setup → Goals: los totales, los trofeos ganados, lo que falta para los siguientes, los récords y los días](media/manual/goals.png)

Arriba, todo lo que R2 ha andado solo: tiempo, distancia y recorridos. Debajo, los trofeos que ha ganado. Cada uno es por **una sola vuelta**, desde que se enciende el modo hasta que
acaba, sin que nadie toque el mando: por tiempo (1, 3, 5, 10 y 15 minutos) y por distancia (10, 25, 50, 100 y 250 m). El
ganado dice cuándo y en qué recorrido; el siguiente, cuánto falta.

Debajo están los **Records** (de todos los modos y de cada uno) y los **Days**, los días, el más nuevo primero. Pulsa un
valor para abrir ese recorrido en Runs, mientras su grabación siga en la Pi. Los trofeos se quedan aunque se borren las
grabaciones viejas: la Pi guarda una línea por recorrido en `~/r2_runs/log.json`. El simulador no cuenta. Se abre con
`setup.html#goals`.

### Setup → Advanced

Dos partes, con el interruptor de arriba: **File** (`setup.html#advanced/file`, la antigua `#file`) y
**Simulator** (`#advanced/sim`).

<a id="el-fichero-de-ajustes"></a>

**File**:

![Setup, File](media/manual/setup-file.png)

Los ajustes de la última pestaña que usaste, como texto (`sensors.yaml`, `modes.yaml`,
`cameras.yaml`...). Puedes editarlos aquí o a mano en la Pi (`~/.config/ros2d2/`): las dos cosas
editan el mismo fichero. **Save** comprueba el fichero antes y no guarda uno roto. La consola muestra toda distancia en cm, cm/s y
cm/s² (la IMU sigue en m/s²), pero los ficheros guardan metros, como hace ROS.

<a id="el-simulador"></a>

**Simulator**: solo mientras ROS2D2 corre el simulador (se cambia en [System](#setup--system)); en el
droide lo dice y no enseña nada más. La sala simulada vista desde arriba, donde un clic en el suelo
manda a R2 allí y un obstáculo se puede arrastrar, quitar (Supr, o clic derecho) o vestir con el
color; *Room* (*A step down (10 cm)* prueba el sensor de suelo), *Reset room*, *Cancel goal*, los objetos que se añaden (pata de silla, caja, persona,
caja baja), el mando simulado (*Take control*, un toque del stick del foot; *PS + L2*), y la lectura
de cada sensor con su interruptor **on / off** (mira *Solo en simulación* en [Navigation](#navigation)).
