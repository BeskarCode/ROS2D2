# Dónde colocar los sensores de distancia

*In English: [SENSOR_PLACEMENT_GUIDE.md](SENSOR_PLACEMENT_GUIDE.md)*

Guía para decidir dónde poner en R2 los dos tipos de sensores de distancia de ROS2D2, el **VL53L0X**
(láser) y el **HC-SR04** (ultrasonidos): qué alcance tienen, qué ven y qué no, y cómo combinarlos con
el lidar para que R2 no se deje huecos.

Los números de esta guía son los que usa ROS2D2 de verdad: el firmware de la Pico, la navegación y la
pestaña **Setup → Sensors** de la consola, que dibuja el cono de cada sensor sobre R2.

## Los dos sensores de un vistazo

| | **VL53L0X** (ToF, láser) | **HC-SR04** (ultrasonidos) |
|---|---|---|
| Cómo mide | Tiempo de vuelo de un pulso infrarrojo de 940 nm | Tiempo de vuelo de un pulso de sonido de 40 kHz |
| Distancia mínima | 3 cm | 2 cm |
| Distancia máxima en ROS2D2 | **1,2 m** (más lejos, el firmware lo da como "nada") | **3 m** (lo mismo) |
| Cono de visión | **25°** (estrecho) | **30°** (más ancho, y con los bordes difusos) |
| Lecturas por segundo, cada uno | **~32** | **5** (con los 5 conectados) |
| Cuántos admite la placa de la Pico | 4 (VL1-VL4) | 5 (US1-US5) |
| Lo ve bien | Ropa, piernas, tela, objetos finos, cosas oscuras de cerca | Cristal, espejos de frente, objetos grandes, cosas oscuras |
| Lo ve mal | Cristal, superficies muy oscuras o brillantes, sol directo | Tela y ropa (absorben el sonido), superficies en ángulo, objetos finos |

En resumen: el **VL53L0X** es rápido y preciso de cerca, y el **HC-SR04** llega más lejos y ve lo
que el láser no ve (el cristal). Se complementan, igual que los dos con el lidar.

![Los conos del VL53L0X y del HC-SR04 vistos desde arriba, a escala](img/guia_conos_arriba.svg)

## VL53L0X: el láser

### Alcance

El chip puede llegar a 2 m en condiciones ideales, pero en interior y con su configuración normal da
lecturas fiables hasta **1,2 m**, y ROS2D2 lo corta ahí. Por debajo de **3 cm** no mide bien.

### El cono

Ve un cono de **25°**. Lo ancho que es a cada distancia:

| Distancia | Ancho del cono |
|---|---|
| 20 cm | 9 cm |
| 50 cm | 22 cm |
| 1 m | 44 cm |
| 1,2 m | 53 cm |

(La cuenta: ancho = 2 × distancia × tan(12,5°) ≈ 0,44 × distancia).

Dentro del cono da **una sola distancia**, más o menos la de lo que más luz devuelve. No dice dónde
está el objeto dentro del cono.

### Lo que lo engaña

- **Cristal y metacrilato**: el infrarrojo pasa a través o rebota; puede no ver una puerta de cristal.
- **Superficies negras mate** (y algunas telas negras): devuelven poca luz y el alcance baja mucho, a
  veces a la mitad.
- **Superficies brillantes en ángulo** (un espejo, un suelo pulido): la luz rebota hacia otro lado y
  no vuelve.
- **El sol**: a pleno sol el alcance cae mucho. En interior no hay problema.
- **Una tapa delante**: si se tapa con plástico, aunque sea transparente, el reflejo de la tapa puede
  dar lecturas falsas muy cortas. Mejor el sensor al aire, con un agujero, y sin hundirlo en un tubo
  largo.

### Lo bueno

- **Rápido**: ~32 lecturas por segundo cada uno. Es el que mejor frena a tiempo.
- **Ve ropa y piernas**, que es justo lo que el ultrasonido ve mal.
- **Varios no se molestan entre sí** aunque miren a la misma zona.

## HC-SR04: el ultrasonido

### Alcance

La hoja de datos dice de 2 cm a 4 m. En la práctica, a partir de unos 3 m las lecturas fallan a
menudo, y ROS2D2 lo corta en **3 m**.

### El cono

La hoja de datos habla de 15°, pero en la práctica detecta en un cono de unos **30°**, con los bordes
difusos: un objeto grande en el borde se ve, uno pequeño no. Lo ancho que es:

| Distancia | Ancho del cono (30°) |
|---|---|
| 50 cm | 27 cm |
| 1 m | 54 cm |
| 2 m | 1,07 m |
| 3 m | 1,61 m |

(La cuenta: ancho = 2 × distancia × tan(15°) ≈ 0,54 × distancia).

### Lento, y por turnos

Un HC-SR04 no puede volver a disparar hasta que su eco ha vuelto o ha pasado el tiempo máximo (unos
38 ms). Si dos disparan a la vez, uno puede oír el eco del otro. Por eso la Pico los dispara **de uno
en uno**, en rueda, con 40 ms para cada uno: con los 5 conectados, **cada uno mide 5 veces por
segundo**.

Y la navegación no se cree un obstáculo hasta que **3 lecturas** lo ven (así un eco fantasma no la
hace frenar). Con el sonar eso son **unos 0,6 s**; con el VL53L0X, unos 0,1 s. Yendo a 0,3 m/s, en
0,6 s R2 avanza **18 cm** antes de reaccionar a lo que ve un sonar. Para frenar de cerca, mejor el
VL53L0X. El sonar es para ver más lejos y para lo que el láser no ve.

### Lo que lo engaña

- **Tela, ropa, cortinas, cojines**: absorben el sonido. Una persona con abrigo puede no verse hasta
  que está muy cerca.
- **Paredes en ángulo**: si una superficie lisa no está de frente (más de unos 30-40°), el sonido
  rebota hacia otro lado como una pelota y no vuelve. Una pared lisa vista en diagonal puede ser
  invisible.
- **Objetos finos**: patas de silla, mástiles, cables. Devuelven muy poco sonido.
- **El suelo**: ver el apartado siguiente; es el fallo más típico al ponerlos bajos.
- **Una tapa delante**: el sonido no atraviesa el plástico. Los dos "ojos" tienen que quedar al aire,
  con el agujero algo más ancho que el ojo; si el agujero es un tubo largo y estrecho, el sonido rebota
  dentro y da lecturas falsas muy cortas.

### Lo bueno

- **Ve el cristal** y los espejos de frente, que el láser y el lidar no ven.
- **Llega más lejos**: 3 m frente a 1,2 m.
- **No le afecta la luz** ni el color.

## La altura: que no vean el suelo

Es el error más típico. Un sensor que mira al frente, con su cono, acaba tocando el suelo a cierta
distancia, y desde ahí lee el suelo como si fuera un obstáculo:

> distancia a la que toca el suelo = altura ÷ tan(medio cono)

| Altura del sensor | VL53L0X (medio cono 12,5°) | HC-SR04 (medio cono 15°) |
|---|---|---|
| 5 cm | 23 cm | 19 cm |
| 10 cm | 45 cm | 37 cm |
| 20 cm | 90 cm | 75 cm |
| 27 cm | **1,2 m** (ya no ve el suelo dentro de su alcance) | 1,0 m |
| 40 cm | — | 1,5 m |
| 80 cm | — | **3 m** (ya no ve el suelo dentro de su alcance) |

![Dónde toca el suelo el cono de cada sensor según su altura](img/guia_suelo_lado.svg)

En la práctica:

- El **VL53L0X** mirando al frente necesita estar a **unos 27 cm o más** del suelo para no verlo nunca.
  Más bajo, se puede **inclinar unos grados hacia arriba**: los soportes giran de 10° en 10°.
- El **HC-SR04** solo ve el suelo si el suelo devuelve el sonido. Un suelo duro y liso visto en ángulo
  rasante lo suele hacer rebotar lejos, pero una alfombra, un suelo rugoso o una junta sí pueden dar
  eco. Si un sonar bajo marca un obstáculo fijo a la misma distancia aunque no haya nada, es el suelo:
  súbelo, inclínalo hacia arriba o bájale el alcance en la consola (`range_max`).
- La consola dibuja cada cono en 3D sobre R2. Si un cono toca el suelo dentro de su alcance, se ve ahí.

## El sensor que mira al suelo (escalones)

Un VL53L0X **inclinado hacia abajo más de 30°** se convierte en sensor de suelo: ya no busca
obstáculos, sino que vigila que el suelo siga ahí. En la consola, pon su inclinación (`pitch_deg`,
positivo hacia abajo). Con menos inclinación (10° como mínimo) lo eliges tú: *normally sees* → *the floor*.

- Sobre suelo plano lee siempre lo mismo: altura ÷ sen(inclinación).
- Si lee **menos**, hay algo bajo delante: R2 para.
- Si lee **más**, o nada, hay un escalón o un agujero: R2 para.
- Cuánto menos o más: una cosa o un escalón de **3 cm** (*stops for*, en su tarjeta). A 40° es una lectura
  4,7 cm más corta o más larga.

Cuando esté montado, pulsa **Calibrate floor** en su tarjeta, con R2 quieto en suelo plano y nada delante:
R2 usa entonces lo que lee de verdad en vez de la cuenta de arriba. Repítelo si lo mueves.

![El sensor de suelo: un VL53L0X a 10 cm inclinado 45°](img/guia_sensor_suelo.svg)

Lo que mira por delante de R2 es altura ÷ tan(inclinación). Ejemplos:

| Altura | Inclinación | Lee en suelo plano | Mira por delante a |
|---|---|---|---|
| 10 cm | 45° | 14 cm | 10 cm |
| 15 cm | 40° | 23 cm | 18 cm |
| 20 cm | 35° | 35 cm | 29 cm |

Tiene que mirar **más lejos que lo que R2 necesita para frenar**. Cuanto más rápido vaya R2, menos
inclinación y más altura. Y un suelo negro y brillante puede no devolver luz, y se leería como "no hay
suelo": pruébalo en el suelo real.

## Cuántos y dónde: cubrir sin huecos

### Lo que hace la navegación con ellos

- Los modos automáticos **solo se mueven hacia donde mira algún sensor**. Sin nada detrás, R2 no va
  marcha atrás: para y gira. Sin nada delante, no arranca. Por eso **hace falta al menos uno mirando
  hacia atrás** si quieres que R2 pueda retroceder.
- R2 frena cuando cualquier sensor ve algo dentro de su **círculo de seguridad** (`safety_radius`, en
  los ajustes de navegación). Cada sensor puede además tener su **distancia de parada**
  (`stop_distance`) en la consola, para frenar **antes**: cuenta la mayor de las dos.
- Un obstáculo cuenta cuando lo ven **3 lecturas seguidas** (y deja de contar tras 3 vacías). Por eso
  un sensor lento como el HC-SR04 reacciona más tarde: tenlo en cuenta con la velocidad.
- El sensor de suelo no cuenta para "hacia dónde puedo ir": solo para parar.

### Repartir los ángulos

Para que no queden huecos entre dos sensores, la separación entre ellos no debe pasar del ancho de su
cono: **25°** entre dos VL53L0X y **30°** entre dos HC-SR04. Si se separan más, a cierta distancia hay
una franja que no ve ninguno.

![Dos VL53L0X separados 25° y separados 50°](img/guia_separacion.svg)

El lidar va en la pata delantera y ve **200°** en un plano a su altura (unos 24 cm). Delante ve
lejos y con detalle, así que **no hace falta llenar el frente de sensores**: repetirían lo que el
lidar ya ve. Los sensores van **donde el lidar no llega**:

1. **Lo que está fuera de su plano**: el borde de una mesa por encima, un escalón por debajo.
2. **Lo que el lidar no ve**: es infrarrojo como el VL53L0X, así que tampoco ve bien el cristal ni el
   negro mate. Un **HC-SR04 al frente** cubre eso.
3. **Los lados**, por donde R2 roza al girar sobre sí mismo, a dos alturas: abajo (los foot, la base
   de los muebles) y a la altura de los boosters (la parte ancha del cuerpo).
4. **Detrás**, donde el cuerpo de R2 tapa el lidar. R2 casi no va marcha atrás (solo un paso corto
   para buscar otro camino), pero al girar la parte de atrás de los foot barre hacia los lados, y sin ningún sensor
   detrás no puede retroceder nada.

### Una propuesta para R2

Con los **4 VL53L0X y 5 HC-SR04** que admite la placa, todos, y **simétricos**: lo que ve un lado lo
ve también el otro. Cada sensor mira hacia fuera desde donde va montado.

| Sensores | Dónde | Hacia dónde | Para qué |
|---|---|---|---|
| 1 HC-SR04 | Frente, centro, en la falda, 28 cm | Al frente, 10° hacia arriba | Cristal, espejos, lo que el lidar no ve |
| 1 VL53L0X | Frente, centro, en la falda, 30 cm | Al frente, 30° hacia arriba | El borde de las mesas |
| 1 VL53L0X | Frente, centro, en la falda, 26 cm | 40° hacia abajo | Sensor de suelo: escalones y huecos |
| 2 HC-SR04 | Laterales, 60 cm (piezas de los boosters) | ±90° | La parte ancha del cuerpo al girar: mesas, sillas, personas |
| 2 VL53L0X | Laterales, 20 cm, en la cara de fuera de cada foot (a unos 38 cm del centro) | ±90°, 5° hacia arriba | Lo bajo al girar: rodapiés, patas, la base de un sofá |
| 2 HC-SR04 | Detrás, a ±165° del frente (12 cm entre ellos), 25 cm | ±170°: un poco hacia el centro, 10° hacia arriba | La parte de atrás de los foot al girar y el paso corto hacia atrás |

Los ángulos van como en la consola: 0° al frente, positivo a la izquierda (±170° es 10° a cada lado de
justo detrás).

Por qué así:

- **Delante** manda el lidar. Los tres sensores del centro solo vigilan lo que él no ve: el cristal
  (HC-SR04), lo alto (VL53L0X inclinado 30° hacia arriba) y el suelo (VL53L0X inclinado).
- **A los lados**, cada lado queda cubierto **a dos alturas**: el HC-SR04 a 60 cm llega a 3 m y ve
  el hueco antes de girar; el VL53L0X de abajo ve lo bajo y frena rápido. A 60 cm, con su cono de 30°,
  el HC-SR04 no toca el suelo hasta unos 2,2 m: no da falsos obstáculos. El VL53L0X de abajo, a 20 cm,
  vería el suelo a 0,9 m mirando recto: inclinado 5° hacia arriba ya no lo toca dentro de su alcance
  (1,2 m).
- **Detrás** bastan dos: R2 no va marcha atrás, solo retrocede un poco para buscar otra salida. Cada uno
  va girado 10° hacia el centro para que los conos **se crucen justo detrás**, a unos 70 cm; más
  cerca queda una franja de 12 cm. Juntos cubren de 155° a 185° a cada lado. Si los pones mirando
  recto hacia fuera (±155° o ±165° sin girar), los bordes de dentro se separan y justo detrás queda
  una cuña ciega que crece con la distancia.
- **Los tres sensores del centro** van uno encima de otro, así que la simetría se mantiene.

![La propuesta de colocación en R2, vista desde arriba](img/guia_propuesta_r2.svg)

![Las alturas de los sensores, vistas de lado](img/guia_alturas_lado.svg)

La consola parte de esta propuesta: es el `ros2_ws/src/r2_sensors/config/sensors.yaml` del paquete
(nombres, posiciones, ángulos y pines de la Pico), hasta que guardas el tuyo desde **Setup → Sensors**.

No es la única forma: la consola deja ver la cobertura en 3D y en planta, y avisa en **Blind within
50 cm** de los sectores ciegos que queden cerca de R2.

## Comprobarlo

1. Coloca los sensores y apúntalos en **Setup → Sensors**: posición (x, y, z), hacia dónde miran
   (`yaw_deg`, positivo a la izquierda) y la inclinación (`pitch_deg`, positivo hacia abajo).
2. Mira la vista 3D: cada cono debe llegar a su alcance **sin tocar el suelo**, salvo el de suelo.
3. Mira el recuento de cobertura (cerca, lejos) y la línea de **Blind within 50 cm**.
4. Con R2 quieto y nada delante, todas las lecturas en directo deben estar estables. Una que marca
   una distancia fija sin nada delante está viendo el suelo o una pieza del propio R2.
5. **Check** en la tarjeta de cada sensor libre y **Calibrate floor** en la del de suelo.
6. Pasa delante de cada sensor con la mano, con un cristal y con un abrigo, y mira cuál lo ve.

---

Los dibujos se generan con `python hardware/sensor_mounts/guide/make_beams.py`, a partir de los mismos
números que usa ROS2D2. Si cambia alguno, se regeneran.
