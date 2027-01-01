<img src="../../../media/ros2d2-logo.png" alt="ROS2D2" width="360"> <img src="../../../media/astromech-spain-logo-circular.png" alt="Astromech Spain" width="70">

# Caja ROS2 rack · Guía de impresión

*In English: [PRINT_GUIDE.md](PRINT_GUIDE.md)*

Qué ficheros imprimir y cuándo elegir uno u otro. Solo para la caja rack (`hardware/ros2_box_rack_v5`). Todos los ficheros están en su carpeta `stl/`.

**Versión al día:** <https://github.com/BeskarCode/ROS2D2/tree/main/hardware/ros2_box_rack_v5>

## Qué imprimir

- **Siempre:** `base.stl`, `shell.stl` y `push_rod.stl`.
- **Tapa con hueco para ventilador (opcional, en lugar de `shell.stl`):** `shell_fan.stl`. Si no pones el ventilador, ciérrala con `fan_grille.stl`.
- **Antes de la pared:** `meter_test.stl`, para probar tu medidor de batería en su ventana.
- **Una pared principal** de las ocho opciones (tabla de abajo).
- **Lentillas**, solo si la pared que eliges es con LEDs: `leds/led_lenses.stl` para C, D y E; `leds/led_lenses_cone.stl` para F y G (las de cono). La H ya las trae.
- **Un marco trasero:** `frame_pi4.stl` o `frame_pi5.stl`, según tu Raspberry Pi.
- **HDMI trasero (opcional):** `hdmi_holder.stl` o `hdmi_cover.stl`, o ninguno (ver su apartado).
- **Orejas y tapas ciegas:** 5 × `ear.stl` (4 y 1 de repuesto) y 4 × `ear_blank.stl`.
- **Base para el R2 (opcional, en lugar de las orejas de abajo):** `cradle.stl` y una `ear_blank.stl` más (5).
- **Bandeja para el R2 (opcional, en lugar de la base y de todas las orejas):** `tray_flat.stl` o `tray_raised.stl`, y 8 × `ear_blank.stl`.
- **Tapas de conectores (opcional):** las de `blanks/` de los conectores que no uses.

### ¿Qué pared?

| ¿Ver los LEDs de la placa de la Pico? | ¿Tienes AMS? | Imprime |
|---|---|---|
| No | Sí | A · `wall_multicolor_bambu.3mf` |
| No | No | B · `wall_monocolor.stl` (logo grabado, un color) |
| Sí | Sí | C · `leds/wall_led_multicolor_bambu.3mf` + lentillas |
| Sí | No, pero quiero el logo en colores | D · `no_ams/wall_led_no_ams.stl` + 3 rellenos + lentillas |
| Sí | No, un solo color me vale | E · `leds/wall_led_monocolor.stl` + lentillas |
| Sí, y sin soportes (cono) | Sí | F · `leds/wall_led_cone_multicolor_bambu.3mf` + lentillas de cono |
| Sí, y sin soportes (cono) | No, un solo color me vale | G · `leds/wall_led_cone_monocolor.stl` + lentillas de cono |
| Sí, con las lentillas ya puestas | Sí | H · `leds/wall_led_lenses_multicolor_bambu.3mf` |

PETG, capa de 0,2 mm, boquilla de 0,4, sin soportes, salvo donde se indica otra cosa. Los insertos térmicos y los tornillos son los mismos con cualquier pared: mira la guía de montaje.

## Cambios de la v5 (si ya imprimiste la v4)

- **Nueva, `fan_grille.stl`:** rejilla que cierra el hueco de `shell_fan.stl` sin volver a imprimir la tapa. Vale también para la `shell_fan.stl` de la v4.
- **Pared principal (todas, A a H):** ventana para un medidor de batería bajo la OLED (marco de hasta 61 × 33 mm). Imprime la tuya de nuevo. Si no vas a poner medidor, quédate con la v4.
- **Base:** solo cambia un agujero del suelo. La de la v4 vale: taladra uno de 3,4 mm, avellanado por debajo, a 7,5 mm del lado exterior de la pared principal y a 81,7 mm del frontal (el lado del interruptor).
- **Base para el R2 (`cradle.stl` y `cradle_test.stl`):** abierta delante del medidor. La de la v4 lo tapa. La plantilla de taladrar es la misma.
- **Sin cambios:** tapa, varilla, marcos, HDMI, orejas, tapas ciegas, lentillas, rellenos del logo y tapas de conectores.

## 1 · Pared principal (elige una)

La pared grande con la ventana de la OLED, la del medidor de batería, el pulsador DISPLAY y las bahías por donde se conectan los sensores desde fuera. Las ocho tienen los mismos insertos y encajan igual con la base y la tapa: solo cambian el logo y los LEDs.

### Prueba del medidor de batería

<img src="img/meter_test.png" alt="Prueba del medidor de batería" width="480">

**Ficheros:** `stl/meter_test.stl`

**Qué es:** Solo la ventana del medidor (58,3 × 28,1 mm) con los rebajes de sus dos pestañas, igual que en la pared.

**Cuándo:** Antes de imprimir la pared: el medidor tiene que entrar y engancharse. Mide también su fondo con los cables: hay 23,6 mm.

**Cómo imprimir:** Tal como sale, con los rebajes hacia arriba.

### A · Pared con logo en 4 colores

<img src="img/wall_multicolor.png" alt="A · Pared con logo en 4 colores" width="480">

**Ficheros:** `stl/wall_multicolor_bambu.3mf` · `stl/wall_multicolor.3mf`

**Qué es:** Pared sin agujeros de LEDs, logo marino, azul y gris incrustado a ras.

**Cuándo:** Tienes AMS (o cualquier multimaterial) y no te interesa ver los LEDs de la placa.

**Cómo imprimir:** Cara del logo sobre la cama. AMS: 1 blanco, 2 marino, 3 azul, 4 gris. `_bambu.3mf` para Bambu Studio; el `.3mf` genérico para otros laminadores.

### B · Pared de un color

<img src="img/wall_monocolor.png" alt="B · Pared de un color" width="480">

**Ficheros:** `stl/wall_monocolor.stl`

**Qué es:** La misma pared, con el logo grabado 1 mm en vez de incrustado.

**Cuándo:** No tienes AMS y no necesitas los LEDs. La más sencilla de imprimir.

**Cómo imprimir:** Cara del logo sobre la cama, un solo filamento.

### C · Pared con LEDs, logo en 4 colores

<img src="img/wall_led_multicolor.png" alt="C · Pared con LEDs, logo en 4 colores" width="480">

**Ficheros:** `stl/leds/wall_led_multicolor_bambu.3mf` · `stl/leds/wall_led_multicolor.3mf`

**Qué es:** Un agujero sobre cada uno de los 10 LEDs de la placa de la Pico (VL1–VL4, US1–US5, PWR), con un tubo por dentro hasta el LED, y otro sobre el LED de la propia Pico. Cada boca lleva un chaflán de 0,4 mm.

**Cuándo:** Quieres ver desde fuera qué sensores están activos y tienes AMS.

**Cómo imprimir:** Cara del logo sobre la cama. AMS: 1 blanco, 2 marino, 3 azul, 4 gris. Necesita las lentillas.

### D · Pared con LEDs sin AMS

<img src="img/wall_led_no_ams.png" alt="D · Pared con LEDs sin AMS" width="480">

**Ficheros:** `stl/no_ams/wall_led_no_ams.stl`

**Qué es:** La pared C con el logo en hueco de 1,4 mm, para rellenarlo con piezas impresas aparte. Tubos, lentillas e insertos iguales que en C.

**Cuándo:** Quieres los LEDs y el logo en colores, pero tu impresora no tiene AMS.

**Cómo imprimir:** Blanco, cara del logo sobre la cama. Necesita los 3 rellenos y las lentillas.

### D · Rellenos del logo

<img src="img/inlays.png" alt="D · Rellenos del logo" width="480">

**Ficheros:** `stl/no_ams/inlay_navy.stl` · `stl/no_ams/inlay_blue.stl` · `stl/no_ams/inlay_grey.stl`

**Qué es:** Marino: «ROS». Azul: «2D2» y los 12 puntos. Gris: el marco de los puntos, ensanchado hacia dentro a 1,7 mm (1,2 bajo la fila de abajo) para que se pueda imprimir y manejar. 1,4 mm de grueso (7 capas), 0,3 mm de holgura por lado en el hueco y 0,1 mm menos por lado en cada relleno, a ras de la pared.

**Cuándo:** Solo con la pared D.

**Cómo imprimir:** Una placa por color, cara vista sobre la cama, capas de 0,2 mm, sin borde. Salen en su sitio y en espejo: dales la vuelta, mételos en su hueco y fíjalos con una gota de cianoacrilato.

### E · Pared con LEDs de un color

<img src="img/wall_led_monocolor.png" alt="E · Pared con LEDs de un color" width="480">

**Ficheros:** `stl/leds/wall_led_monocolor.stl`

**Qué es:** La pared C con el logo grabado 1 mm.

**Cuándo:** Quieres los LEDs, no tienes AMS y un solo color te vale.

**Cómo imprimir:** Cara del logo sobre la cama, un solo filamento. Necesita las lentillas.

### Lentillas de los LEDs

<img src="img/led_lenses.png" alt="Lentillas de los LEDs" width="480">

**Ficheros:** `stl/leds/led_lenses.stl`

**Qué es:** 13 discos (11 y 2 de repuesto) que se meten en la boca de cada agujero, a ras de la pared, con 0,15 mm de holgura; su borde lleva el chaflán de la boca. Si alguno baila, una gota de pegamento.

**Cuándo:** Con cualquier pared con LEDs: C, D o E.

**Cómo imprimir:** PLA translúcido (o PETG transparente), discos planos sobre la cama.

### F · Pared con LEDs con cono, logo en 4 colores

<img src="img/wall_led_cone_multicolor.png" alt="F · Pared con LEDs con cono, logo en 4 colores" width="480">

**Ficheros:** `stl/leds/wall_led_cone_multicolor_bambu.3mf` · `stl/leds/wall_led_cone_multicolor.3mf`

**Qué es:** La pared C, pero el fondo del hueco de cada lentilla es un cono a 45° que baja de Ø 4,9 hasta el tubo (Ø 3,4), en vez de un techo plano de 1,25 mm que queda en el aire al imprimir. Por fuera se ve igual.

**Cuándo:** Quieres los LEDs con AMS y que los agujeros salgan limpios sin soportes. Es una propuesta: aún sin imprimir.

**Cómo imprimir:** Como C. Necesita las lentillas de cono, no las planas.

### G · Pared con LEDs con cono de un color

<img src="img/wall_led_cone_monocolor.png" alt="G · Pared con LEDs con cono de un color" width="480">

**Ficheros:** `stl/leds/wall_led_cone_monocolor.stl`

**Qué es:** La pared F con el logo grabado 1 mm.

**Cuándo:** Quieres los LEDs sin soportes, no tienes AMS y un solo color te vale. Propuesta: aún sin imprimir.

**Cómo imprimir:** Cara del logo sobre la cama, un solo filamento. Necesita las lentillas de cono.

### Lentillas de cono

<img src="img/led_lenses_cone.png" alt="Lentillas de cono" width="480">

**Ficheros:** `stl/leds/led_lenses_cone.stl`

**Qué es:** 13 lentillas (11 y 2 de repuesto): el disco a ras de la pared y debajo el mismo cono que el hueco, con 0,1 mm de holgura en el diámetro; se centran solas y llevan la luz del tubo a la cara.

**Cuándo:** Solo con las paredes F y G (no valen para C, D ni E).

**Cómo imprimir:** PLA translúcido, disco sobre la cama y cono hacia arriba.

### H · Pared con LEDs y lentillas, una sola impresión

<img src="img/wall_led_lenses_multicolor.png" alt="H · Pared con LEDs y lentillas, una sola impresión" width="480">

**Ficheros:** `stl/leds/wall_led_lenses_multicolor_bambu.3mf` · `stl/leds/wall_led_lenses_multicolor.3mf`

**Qué es:** La pared C con las 11 lentillas impresas a la vez, a ras y de 0,8 mm. El logo va en dos colores: el marco de los puntos pasa de gris a marino, para que todo quepa en 4 filamentos.

**Cuándo:** Tienes AMS y no quieres meter las lentillas a mano. Ya impresa en PLA, con el medidor puesto.

**Cómo imprimir:** Cara del logo sobre la cama, sin soportes. AMS: 1 blanco, 2 marino, 3 azul, 4 translúcido. Todo del mismo material (todo PLA o todo PETG): el PLA y el PETG se pegan mal entre sí. Crea los 4 filamentos en Bambu Studio antes de abrirla; el aviso de que solo carga la geometría es normal.

## 2 · Piezas comunes (siempre)

Las mismas con cualquier pared.

### Base

<img src="img/base.png" alt="Base" width="480">

**Ficheros:** `stl/base.stl`

**Qué es:** Suelo, frontal estrecha (XT60, interruptor y rejilla), trasera, tabique central (Pi y convertidor) y los rebajes de las orejas.

**Cuándo:** Siempre.

**Cómo imprimir:** Suelo sobre la cama.

### Tapa

<img src="img/shell.png" alt="Tapa" width="480">

**Ficheros:** `stl/shell.stl`

**Qué es:** Techo y lateral en una pieza que baja desde arriba; la frontal se queda con la base.

**Cuándo:** Siempre, salvo que imprimas `shell_fan.stl`.

**Cómo imprimir:** Techo sobre la cama.

### Tapa con hueco para ventilador

<img src="img/shell_fan.png" alt="Tapa con hueco para ventilador" width="480">

**Ficheros:** `stl/shell_fan.stl`

**Qué es:** La misma tapa, con un hueco para un ventilador de 30 × 30 × 7 mm en el lateral, justo encima del procesador de la Pi.

**Cuándo:** En lugar de `shell.stl`, si vas a poner el ventilador o quieres dejarlo previsto.

**Cómo imprimir:** Techo sobre la cama.

### Rejilla para el hueco del ventilador

<img src="img/fan_grille.png" alt="Rejilla para el hueco del ventilador" width="480">

**Ficheros:** `stl/fan_grille.stl`

**Qué es:** Cierra el círculo, los 4 agujeros y la ranura del cable, y deja pasar el aire por sus rendijas. Entra a presión desde fuera, sin tornillos, con el lado que más sobresale hacia arriba. Sobresale 1,6 mm.

**Cuándo:** Si imprimiste `shell_fan.stl` y no pones el ventilador.

**Cómo imprimir:** Cara lisa sobre la cama, sin soportes. Si entra muy dura, lija los 8 nervios del aro; si queda floja, sube `fg_grip` en `fan_grille.scad`.

### Varilla del pulsador DISPLAY

<img src="img/push_rod.png" alt="Varilla del pulsador DISPLAY" width="480">

**Ficheros:** `stl/push_rod.stl`

**Qué es:** Atraviesa la pared y pulsa el botón DISPLAY de la placa de la Pico.

**Cuándo:** Siempre.

**Cómo imprimir:** De pie.

### Oreja de fijación

<img src="img/ear.png" alt="Oreja de fijación" width="480">

**Ficheros:** `stl/ear.stl`

**Qué es:** Pieza en L que va a ras en un rebaje de la frontal o de la trasera con 2 M3 × 8 avellanados; su lengüeta (agujero de 4,3 mm) se atornilla al R2. Sirve para la caja de pie (4 orejas en los rebajes junto al suelo) o tumbada sobre el lateral de la tapa (4 en los rebajes junto a ese lateral).

**Cuándo:** Siempre: 5 (4 y 1 de repuesto).

**Cómo imprimir:** De canto, con el perfil de la L sobre la cama: cada capa lleva la L entera y no se parte por el codo.

### Tapa ciega de oreja

<img src="img/ear_blank.png" alt="Tapa ciega de oreja" width="480">

**Ficheros:** `stl/ear_blank.stl`

**Qué es:** La placa de la oreja sin lengüeta: cierra a ras los 4 rebajes que no usas, con sus 2 tornillos.

**Cuándo:** Siempre: 4 (5 con la base para el R2).

**Cómo imprimir:** Plana, cara vista sobre la cama.

### Tapas de los conectores sin usar

<img src="img/blanks_all.png" alt="Tapas de los conectores sin usar" width="480">

**Ficheros:** `stl/blanks/blank_US1.stl … blank_EXP.stl` · `stl/blanks/blanks_all.stl`

**Qué es:** Solo estética: una por conector de sensor (US1–US5, VL1–VL4, EXP). Se clava en los pines del conector como un Dupont y cierra a ras su franja de la abertura; los conectores con sensor quedan abiertos. Para quitarla, mete la uña en el chaflán de un borde. Si se cae o entra muy dura, ajusta `blank_pin_d` (1,3 mm; la boca lleva un chaflán de entrada) en `params.scad`.

**Cuándo:** Opcional: las de los conectores que no uses (o `blanks_all.stl`, las diez).

**Cómo imprimir:** Cara vista sobre la cama, del color de la pared.

## 3 · Marco trasero (elige uno)

Cierra la ventana de la trasera alrededor de los USB y el Ethernet de la Pi. La Pi 4 y la Pi 5 tienen esos conectores al revés, por eso hay dos.

### Marco para la Pi 4

<img src="img/frame_pi4.png" alt="Marco para la Pi 4" width="480">

**Ficheros:** `stl/frame_pi4.stl`

**Qué es:** Ethernet arriba, USB abajo.

**Cuándo:** Si montas una Raspberry Pi 4.

**Cómo imprimir:** Cara exterior sobre la cama.

### Marco para la Pi 5

<img src="img/frame_pi5.png" alt="Marco para la Pi 5" width="480">

**Ficheros:** `stl/frame_pi5.stl`

**Qué es:** Ethernet abajo, USB arriba.

**Cuándo:** Si montas una Raspberry Pi 5.

**Cómo imprimir:** Cara exterior sobre la cama.

## 4 · Base o bandeja para el R2 (opcional)

En lugar de las orejas de abajo: va atornillada al chasis y la caja entra de pie. O una bandeja con cinta de velcro, sin pestañas. Elige una.

### Base para el R2

<img src="img/cradle.png" alt="Base para el R2" width="480">

**Ficheros:** `stl/cradle.stl` · `stl/cradle_test.stl` · `stl/cradle_drill_template.stl`

**Qué es:** Un marco con tres pestañas que entran en los rebajes de las orejas de abajo, abierto delante del medidor. `cradle_test.stl` es una esquina, para probar el ajuste; `cradle_drill_template.stl` marca los 4 taladros.

**Cuándo:** Si quieres sacar la caja del R2 sin herramientas. Imprime antes la esquina de prueba.

**Cómo imprimir:** Suelo sobre la cama. Al terminar, corta las uniones finas de debajo de cada pestaña.

### Bandeja baja

<img src="img/tray_flat.png" alt="Bandeja baja" width="480">

**Ficheros:** `stl/tray_flat.stl` · `stl/tray_flat_drill_template.stl`

**Qué es:** Una bandeja sin pestañas, atornillada directa al chasis: 1 mm libre por lado, paredes solo en las 4 esquinas y ranuras para una cinta de velcro de 20 mm por encima del techo. La caja entra en cualquiera de los dos sentidos, sin orejas.

**Cuándo:** Si quieres meter y sacar la caja sin forzar nada. 4 M3 × 8 a insertos en el chasis.

**Cómo imprimir:** Tal cual, suelo sobre la cama, sin soportes.

### Bandeja en alto

<img src="img/tray_raised.png" alt="Bandeja en alto" width="480">

**Ficheros:** `stl/tray_raised.stl` · `stl/tray_raised_drill_template.stl`

**Qué es:** Como la baja, pero sobre un pie: 40 mm por encima del suelo del R2 y volada 25 mm para separar la caja de la pared. Deja 3 mm por lado para tiras de espuma.

**Cuándo:** Si abajo estorba algo o la caja queda pegada a una pared. 4 M3 × 12 a insertos en el chasis.

**Cómo imprimir:** De pie, tal cual, sin soportes.

## 5 · HDMI trasero (opcional)

La base ya trae la ventana del HDMI y dos insertos M3. Según lo que pongas ahí:

### Soporte HDMI para kit FPC

<img src="img/hdmi_holder.png" alt="Soporte HDMI para kit FPC" width="480">

**Ficheros:** `stl/hdmi_holder.stl`

**Qué es:** Capucha que sujeta la placa «A hembra» de un kit HDMI FPC (de FPV): clavija micro-HDMI a 90°, cinta plana y placa HDMI A hembra. La cinta entra por la ventana y va bajo la Pi hasta su HDMI 0.

**Cuándo:** Usas el kit HDMI FPC. Mide la placa A hembra antes de imprimir (`fpc_a` en `hdmi_fpc.scad`).

**Cómo imprimir:** Cara exterior sobre la cama, capucha hacia arriba. 2 × M3 × 8 avellanados.

### Tapa HDMI ciega

<img src="img/hdmi_cover.png" alt="Tapa HDMI ciega" width="480">

**Ficheros:** `stl/hdmi_cover.stl`

**Qué es:** Tapa la ventana del HDMI con un tapón que la rellena.

**Cuándo:** No pones HDMI.

**Cómo imprimir:** Cara exterior sobre la cama. 2 × M3 × 8 avellanados.

Si usas un **HDMI hembra de panel con brida y 2 tornillos M3**, no hace falta imprimir nada: se atornilla directamente a los insertos de la base.

## Ficheros que no hay que imprimir sueltos

| Fichero | Para qué está |
|---|---|
| `wall.stl`, `logo_navy.stl`, `logo_blue.stl`, `logo_grey.stl` | Son las 4 partes que van dentro de `wall_multicolor*.3mf`. Úsalas solo para montar tu propio proyecto multicolor en un laminador que no lea el 3MF. |
| `leds/wall_led.stl`, `leds/logo_*_led.stl` | Lo mismo para `wall_led_multicolor*.3mf`. |
| `leds/led_lenses_inlaid.stl` | Las lentillas de dentro de `wall_led_lenses_multicolor*.3mf`. |
| `leds/wall_led_cone.stl` | Lo mismo para `wall_led_cone_multicolor*.3mf` (con los mismos `logo_*_led.stl`). |
