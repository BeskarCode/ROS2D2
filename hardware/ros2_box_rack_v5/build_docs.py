# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Assembly guide of the rack box, IKEA style, Spanish and English, with its BOM.

    python -I hardware/ros2_box_rack_v5/build_docs.py [--no-images]

The generator is docs_core.py; this file only gives it the
rack box's views, steps, parts and texts. BOM and step hardware come from this box's fasteners.scad.
"""
import copy
import importlib.util
import pathlib
import shutil
import sys

HERE = pathlib.Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("docs_ros2", HERE / "docs_core.py")
g = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(g)

g.HERE = HERE
g.IMG = HERE / "assembly" / "img"
g.VIEWS = {
    "assembled": ('scene="assembled"', 62, 320),
    "assembled_back": ('scene="assembled_back"', 58, 140),
    "assembled_led": ('scene="assembled";leds=true', 75, 270),
    "interior": ('scene="abierta"', 55, 40),
    "exploded": ('scene="exploded"', 60, 330),
    "step1": ('scene="step";step=1', 55, 330),
    "step1_pi": ('scene="step";step=1', 55, 60),        # Pi side: the M2.5 inserts
    "step2": ('scene="step";step=2', 55, 40),
    "step3": ('scene="step";step=3', 55, 40),
    "step4": ('scene="step";step=4', 60, 300),
    "step5": ('scene="step";step=5', 55, 60),
    "step6": ('scene="step";step=6', 60, 320),
    "meter_wiring": ('scene="meter_wiring"', 62, 250),   # the main face left out: the battery meter's wires
    "step7": ('scene="step";step=7', 55, 40),
    "step8": ('scene="step";step=8', 55, 140),
    "step9": ('scene="step";step=9', 55, 60),          # the IMU's two places in the base
    "shell_fan": ('scene="shell_fan"', 60, 230),
    "fan_grille": ('scene="fan_grille"', 65, 35),        # the grille about to go in, from outside
    "cradle": ('scene="cradle"', 58, 140),               # the box in its cradle, from the back
}
g.PRINTED = [
    ("wall_multicolor_bambu.3mf", "Pared principal con el logo en 4 colores (AMS: blanco, marino, azul, gris)",
     "Main face with the logo in 4 colours (AMS: white, navy, blue, grey)"),
    ("wall_monocolor.stl", "o bien: pared principal de un color, logo grabado", "or: single-colour main face, engraved logo"),
    ("leds/wall_led_multicolor_bambu.3mf", "o bien: pared con un agujero sobre cada LED de la placa de la Pico y otro "
     "sobre el de la Pico (AMS: blanco, marino, azul, gris)", "or: main face with a hole over each LED of the Pico "
     "board and one over the Pico's own (AMS: white, navy, blue, grey)"),
    ("leds/wall_led_lenses_multicolor_bambu.3mf", "o bien: la pared con LEDs y sus lentillas en una sola impresión (AMS: blanco, marino, azul, translúcido)", "or: the LED face and its lenses in one print (AMS: white, navy, blue, translucent)"),
    ("leds/wall_led_monocolor.stl", "o bien: la pared con LEDs de un color, logo grabado",
     "or: the LED face in one colour, logo engraved"),
    ("no_ams/wall_led_no_ams.stl", "o bien: la pared con LEDs sin AMS, logo en hueco de 1,4 mm, con "
     "sus 3 rellenos (no_ams/inlay_navy.stl, inlay_blue.stl, inlay_grey.stl) impresos aparte y pegados",
     "or: the LED face without AMS, logo as 1.4 mm pockets, with its 3 fillings "
     "(no_ams/inlay_navy.stl, inlay_blue.stl, inlay_grey.stl) printed apart and glued in"),
    ("leds/led_lenses.stl", "Lentillas de los LEDs (solo con la pared con LEDs): 13 discos de PLA translúcido (o PETG "
     "transparente), 11 y 2 de repuesto, planos sobre la cama", "LED lenses (only with the LED face): 13 discs in "
     "translucent PLA (or clear PETG), 11 and 2 spares, flat on the bed"),
    ("base.stl", "Base: suelo, frontal (XT60, interruptor), trasera, tabique central y rebajes de las orejas",
     "Base: floor, front (XT60, switch), back, central divider and the ear pockets"),
    ("shell.stl", "Tapa (techo + lateral)", "Shell (roof + side)"),
    ("ear.stl", "5 orejas de fijación (4 y 1 de repuesto), de canto", "5 mounting ears (4 and 1 spare), on edge"),
    ("ear_blank.stl", "5 tapas ciegas para los rebajes sin oreja (4, o 5 con la base)", "5 blanks for the pockets without an ear (4, or 5 with the cradle)"),
    ("frame_pi4.stl", "Marco trasero para la Pi 4 (Ethernet arriba)", "Back frame for the Pi 4 (Ethernet at the top)"),
    ("frame_pi5.stl", "o bien: marco trasero para la Pi 5 (Ethernet abajo)", "or: back frame for the Pi 5 (Ethernet at the bottom)"),
    ("cradle.stl", "Opcional, en lugar de las orejas de abajo: la base que va atornillada al R2 (la caja entra de pie y la sujetan 3 pestañas)",
     "Optional, instead of the lower ears: the cradle screwed to the R2 (the box drops in standing, held by 3 tabs)"),
    ("cradle_test.stl", "Opcional: probeta de una esquina de la base, para probar el ajuste antes",
     "Optional: one corner of the cradle, to tune the fit first"),
    ("meter_test.stl", "Opcional: solo la ventana del medidor de batería, para probar el tuyo antes de imprimir la pared",
     "Optional: only the battery meter's window, to try yours before printing the main face"),
    ("cradle_drill_template.stl", "Opcional: plantilla para marcar los 4 taladros de la base en el chasis",
     "Optional: template to mark the cradle's 4 holes on the chassis"),
    ("tray_flat.stl", "Opcional, en lugar de la base y las orejas: bandeja baja, sin pestañas, con cinta de velcro (plantilla: `tray_flat_drill_template.stl`)",
     "Optional, instead of the cradle and the ears: low tray, no tabs, with a velcro strap (template: `tray_flat_drill_template.stl`)"),
    ("tray_raised.stl", "Opcional: la misma idea, 40 mm en alto y separada 25 mm de la pared (plantilla: `tray_raised_drill_template.stl`)",
     "Optional: the same idea, 40 mm up and 25 mm off the wall (template: `tray_raised_drill_template.stl`)"),
    ("push_rod.stl", "Varilla del pulsador DISPLAY", "DISPLAY push rod"),
    ("shell_fan.stl", "Opcional, en lugar de `shell.stl`: la tapa con hueco para un ventilador de 30 mm sobre la Pi (paso 9)",
     "Optional, instead of `shell.stl`: the shell with an opening for a 30 mm fan over the Pi (step 9)"),
    ("fan_grille.stl", "Opcional, solo con `shell_fan.stl` y sin ventilador: rejilla a presión que cierra su hueco (paso 9)",
     "Optional, only with `shell_fan.stl` and no fan: push-in grille that closes its opening (step 9)"),
]
g.STEPS = [
    {"n": 1, "extra_views": ["step1_pi"],
     "es": {"title": "Insertos térmicos", "text": "Con el soldador a unos 220 °C mete los insertos rectos y a ras. Hay "
            "dos tamaños y no se cambian entre sí: 34 M3 (5,7 mm de largo, agujero de 4,0 mm) y 4 M2,5 (5 mm de largo, "
            "agujero de 3,6 mm), que son los pequeños. En el dibujo, los M3 en dorado y los M2,5 en rojo.",
            "list": ["**M3** · pared principal, por dentro (8): 4 en las columnas de la placa de la Pico, 2 en las "
                     "pestañas de abajo y 2 en las de arriba.",
                     "**M3** · base, por dentro (6): 2 en lo alto del tabique, 2 en el tabique para el convertidor y 2 "
                     "en los bloques del suelo.",
                     "**M3** · trasera de la base, por fuera (4): 2 del marco de la Pi y 2 del HDMI.",
                     "**M3** · rebajes de las orejas, por fuera (16): 2 en cada uno de los 8 rebajes, 4 en la frontal y "
                     "4 en la trasera.",
                     "**M2,5** · base (4): las 4 columnas de la Pi. Son los únicos M2,5 de la caja."]},
     "en": {"title": "Heat-set inserts", "text": "With the iron at about 220 °C press the inserts in straight and flush. "
            "There are two sizes and they don't swap: 34 M3 (5.7 mm long, 4.0 mm hole) and 4 M2.5 (5 mm long, 3.6 mm "
            "hole), the small ones. In the picture, M3 in gold and M2.5 in red.",
            "list": ["**M3** · main face, inside (8): 4 in the Pico board's columns, 2 in the bottom tabs and 2 in the "
                     "top ones.",
                     "**M3** · base, inside (6): 2 on top of the divider, 2 in the divider for the converter and 2 in "
                     "the floor blocks.",
                     "**M3** · back of the base, outside (4): 2 for the Pi's frame and 2 for the HDMI.",
                     "**M3** · ear pockets, outside (16): 2 in each of the 8 pockets, 4 on the front and 4 on the back.",
                     "**M2.5** · base (4): the Pi's 4 standoffs. They are the box's only M2.5."]}},
    {"n": 2,
     "es": {"title": "Convertidor al tabique, arriba", "text": "De pie, arriba del todo, con la base contra el tabique, las "
            "aletas hacia fuera y los cables hacia delante: van por el hueco de arriba del tabique al lado de la Pico. "
            "Así su calor sube y sale por el techo sin pasar por la Pi. Comprueba antes con el calibre sus agujeros "
            "(`conv_holes`)."},
     "en": {"title": "Converter onto the divider, high", "text": "On edge, at the very top, its base plate against the "
            "divider, fins outwards, wires to the front: they go through the top pass in the divider to the Pico side. "
            "Its heat rises out of the roof without passing the Pi. Check its holes (`conv_holes`) with a caliper first."}},
    {"n": 3,
     "es": {"title": "Raspberry Pi, marco y HDMI", "text": "Pi 4 o Pi 5 sobre sus 4 columnas, abajo, con los USB y el "
            "Ethernet en la ventana de la trasera y el USB-C abajo. Pincha el USB-C **recto** (5 V del convertidor: su "
            "cable sale hacia delante por debajo de la Pi y sube por la frontal) y la cabeza **recta** del kit FPC en el "
            "HDMI 0: su cinta se dobla hacia el lado de la tapa y va por debajo de la Pi, a unos 2 cm del suelo (por encima "
            "de la IMU del suelo y apartada de la del tabique), hasta la trasera, y sube al conector de panel. Ninguno es acodado: debajo "
            "de la Pi hay 30 mm. Atornilla desde fuera el marco de tu Pi (`frame_pi4` o `frame_pi5`) y el conector HDMI de panel."},
     "en": {"title": "Raspberry Pi, frame and HDMI", "text": "Pi 4 or Pi 5 on its 4 standoffs, low down, USB and Ethernet "
            "in the back window, USB-C at the bottom. Plug in the **straight** USB-C (5 V from the converter: its cable leaves "
            "forwards under the Pi and goes up by the front) and the FPC kit's **straight** head into HDMI 0: its ribbon "
            "folds towards the shell side and runs under the Pi, about 2 cm off the floor (over the floor IMU, clear of the "
            "divider one), to the back, then up to the panel jack. Neither is angled: there are 30 mm under the Pi. "
            "Screw on, from outside, the frame for your Pi (`frame_pi4` or `frame_pi5`) and the HDMI panel jack."}},
    {"n": 4,
     "es": {"title": "XT60 e interruptor en la frontal", "text": "En la frontal estrecha, que es parte de la base, en el lado "
            "de la Pi: el XT60 macho, justo encima de la Pi, desde dentro, con su frontal asomando por el hueco y la brida "
            "contra la frontal. Pon los 2 tornillos M3 desde fuera, por los agujeros pasantes y la brida, hasta las tuercas "
            "de detrás. El interruptor va arriba en el **lado de la Pico**, encima de su placa, donde no hay nada detrás "
            "(en el lado de la Pi sus terminales tocaban el convertidor): entra a presión desde fuera. Suelda y aísla "
            "antes los cables del XT60 y del interruptor; los que van del uno al otro cruzan por el hueco de arriba del "
            "tabique."},
     "en": {"title": "XT60 and switch on the front", "text": "On the narrow front, which is part of the base, on the Pi's "
            "side: the male XT60, just above the Pi, from inside, its front showing through the opening and its flange "
            "against the front. Fit the 2 M3 screws from outside, through the holes and the flange, into the nuts behind. "
            "The switch goes high on the **Pico side**, over its board, where nothing is behind it (on the Pi side its "
            "terminals met the converter): it snaps in from outside. Solder and insulate the XT60's and the switch's "
            "wires first; the ones between them cross through the divider's top pass."}},
    {"n": 5,
     "es": {"title": "Varilla y placa de la Pico", "text": "Con la pared con LEDs, mete desde fuera una lentilla en cada "
            "uno de los 11 agujeros (el de arriba, junto al USB, es el LED de la propia Pico y no lleva tubo), el tetón "
            "dentro, hasta que quede a ras; si alguna baila, una gota de pegamento. Mete la "
            "varilla desde dentro por su guía. Antes de atornillar, presenta la placa sin tornillos sobre las 4 columnas, "
            "componentes hacia la pared: debe asentar en las cuatro sin balancearse; si se balancea, algún tubo toca "
            "su LED: lija la punta. Luego atorníllala. Si algún día usas J4 (EXP), su cable rodea el tubo PWR. Aprieta los 5 V en el borne J1 y pincha el micro-USB recto en "
            "la Pico: sube recto y se dobla bajo el techo hacia la trasera. Los sensores se conectan después, desde fuera, "
            "por las bahías de la cara."},
     "en": {"title": "Push rod and Pico board", "text": "With the LED face, press a lens into each of the 11 holes "
            "from outside (the top one, by the USB, is the Pico's own LED and has no tube), its stem in, until it sits flush; if one is loose, a drop of glue. Slide the "
            "rod into its guide from inside. Before screwing, offer the board up without screws onto the 4 columns, parts "
            "towards the wall: it must sit on all four without rocking; if it rocks, a tube touches its LED: sand its "
            "tip. Then screw it on. If you ever "
            "use J4 (EXP), its cable goes round the PWR tube. Tighten the 5 V in terminal J1 and plug the straight micro-USB into the "
            "Pico: it goes straight up and bends under the roof towards the back. The sensors plug in later, from outside, "
            "through the face's bays."}},
    {"n": 6, "extra_views": ["meter_wiring"],
     "es": {"title": "Pared principal a la base", "text": "Los 24 V van del XT60 (lado de la Pi) al interruptor (lado de "
            "la Pico) y vuelven al convertidor por el hueco de arriba del tabique, junto a la frontal; los 5 V al borne J1 cruzan por el hueco de arriba del tabique y por encima de "
            "la placa. El medidor de batería entra a presión desde fuera, bajo la OLED: su positivo va con el cable de IN+ del convertidor (el que viene del interruptor) y su negativo con el de IN−, así se apaga con la caja. Pasa sus dos cables por el hueco de arriba del tabique y bájalos por delante de la placa de la Pico, junto a la frontal. Atornilla la pared desde debajo del suelo."},
     "en": {"title": "Main face onto the base", "text": "The 24 V go from the XT60 (Pi side) to the switch (Pico side) and "
            "back to the converter through the divider's top pass, by the front; the 5 V to terminal J1 cross through the divider's top pass and over the board. The battery meter clips in from outside, under the OLED: its positive joins the converter's IN+ wire (the one from the switch) and its negative the IN− one, so it goes off with the box. Take its two wires through the divider's top pass and down in front of the Pico board, by the fixed front. Screw the face on from under the floor."}},
    {"n": 7,
     "es": {"title": "Tapa", "text": "Es el techo y el lateral: la frontal se queda con la base. Bájala "
            "desde arriba y pon los 4 tornillos del techo y los 2 del lateral. El aire "
            "entra por las rejillas de abajo (frontal y lateral, junto a la Pi) y sale por las de arriba y el techo."},
     "en": {"title": "Shell", "text": "It is the roof and the side: the front stays with the base. Lower "
            "it from above and fit the 4 roof screws and the 2 side screws. Air comes in "
            "through the low vents (front and side, by the Pi) and leaves through the high ones and the roof."}},
    {"n": 8, "extra_views": ["cradle"],
     "es": {"title": "USB, orejas y fijación al R2", "text": "Saca el micro-USB por la muesca de la trasera, bájalo por fuera y enchufa su USB-A en un USB "
            "de la Pi: es el conector que se ve fuera de la caja en el dibujo (no está suelto). Por él la Pi recibe los sensores y flashea el firmware de la Pico. "
            "Elige cómo va la caja: de pie, con las 4 orejas en los rebajes junto al suelo, o tumbada sobre el lateral de "
            "la tapa, con las 4 en los rebajes junto a ese lateral. Cada oreja va a ras en su rebaje con 2 M3 × 8 "
            "avellanados; en los otros 4 rebajes, una tapa ciega con sus 2 tornillos. Luego atornilla la caja al R2 por "
            "las 4 lengüetas. **Con la base (opcional, de pie):** en lugar de las orejas de abajo, la caja entra en "
            "`cradle.stl`, atornillada al chasis. No pongas orejas en los 4 rebajes junto al suelo: déjalos vacíos, menos el "
            "de atrás junto a la Pi, que lleva tapa ciega; los 4 rebajes junto al lateral de la tapa llevan también tapa ciega "
            "(5 en total, cada una con 2 M3 × 8 avellanados; valen los de las orejas). Al sacar la base de la impresora, corta "
            "con un cúter los 2 puntos que unen cada una de las 3 pestañas a la base. Pon `cradle_drill_template.stl` en el "
            "chasis con la flecha hacia el frontal (XT60) y marca los 4 centros por sus agujeritos de 2 mm. Los 4 insertos M3 van "
            "en el chasis: taládralo a 4,0 mm (unos 6 de fondo) y mételos a ras. Atornilla la base desde arriba con 4 M3 × 12 por "
            "los agujeros pasantes de sus 4 resaltes (solo delante y detrás: por los lados no sobresale nada). Imprime antes `cradle_test.stl` y prueba con la caja: si "
            "entra muy dura o floja, cambia `cradle_gap` en `params.scad` (0,4 mm de holgura por lado); si la pestaña no hace clic, "
            "`cradle_tooth` (1,5 mm); si cuesta mucho sacarla o sale sola, `cradle_tooth_release` (35°). Baja la caja recta "
            "hasta el clic; para sacarla, tira de ella hacia arriba con fuerza (o abre las pestañas con el dedo). "
            "**Con una bandeja (opcional, de pie):** `tray_flat.stl` va directa al chasis, con 4 M3 × 8 y 1 mm libre por lado; "
            "`tray_raised.stl` levanta la caja 40 mm y la separa 25 mm de la pared, con 4 M3 × 12 y sitio para 3 mm de espuma por lado. "
            "Marca los 4 taladros con su plantilla y pon los insertos M3 en el chasis, como con la base. Atorníllala con la caja fuera, "
            "pasa una cinta de velcro de 20 mm por las ranuras de delante y de detrás, mete la caja sin orejas (con tapas ciegas en los "
            "8 rebajes), en cualquiera de los dos sentidos, y cierra la cinta por encima del techo."},
     "en": {"title": "USB, ears and onto the R2", "text": "Bring the micro-USB out of the notch in the back, down the outside, and plug its USB-A into a Pi "
            "USB port: it is the plug you see outside the box in the picture (it is not loose). Through it the Pi gets the sensor data and flashes the Pico firmware. "
            "Choose how the box sits: standing, with the 4 ears in the pockets by the floor, or lying on the shell's "
            "side, with the 4 in the pockets by that side. Each ear sits flush in its pocket with 2 M3 × 8 countersunk; "
            "the other 4 pockets take a blank with its 2 screws. Then screw the box to the R2 through the 4 lugs. **With the cradle (optional, standing):** instead of the "
            "lower ears, the box drops into `cradle.stl`, screwed to the chassis. Leave the 4 pockets by the floor without "
            "ears and empty, but the back one by the Pi, which takes a blank; the 4 pockets by the shell's side take blanks "
            "too (5 in all, each with 2 M3 × 8 countersunk; the ears' screws do). Once the cradle is off the printer, cut "
            "with a knife the 2 ties that join each of the 3 tabs to it. Lay `cradle_drill_template.stl` on the chassis with "
            "the arrow towards the front (XT60) and mark the 4 centres through its 2 mm holes. The 4 M3 inserts go in the "
            "chassis: drill it 4.0 mm (about 6 deep) and set them flush. Screw the cradle down from above with 4 M3 × 12 "
            "through the through holes of its 4 bosses (front and back only: nothing sticks out past the sides). Print `cradle_test.stl` first and try it with the box: if it "
            "goes in too hard or too loose, change `cradle_gap` in `params.scad` (0.4 mm free per side); if the tab does not click, "
            "`cradle_tooth` (1.5 mm); if the box is too hard to pull out or comes out by itself, `cradle_tooth_release` "
            "(35°). Lower the box straight in until it clicks; to take it out, pull it up firmly (or open the tabs with a finger). "
            "**With a tray (optional, standing):** `tray_flat.stl` goes right on the chassis, with 4 M3 × 8 and 1 mm free per side; "
            "`tray_raised.stl` lifts the box 40 mm and keeps it 25 mm off the wall, with 4 M3 × 12 and room for 3 mm of foam per side. "
            "Mark the 4 holes with its template and set the M3 inserts in the chassis, as with the cradle. Screw it down with the box out, "
            "pass a 20 mm velcro strap through the slots at the front and the back, put the box in without ears (blanks in the 8 pockets), "
            "either way round, and close the strap over the roof."}},
]
g.STEPS.append(
    {"n": 9, "extra_views": ["shell_fan", "fan_grille", "oled_imu"],
     "es": {"title": "Opcional: ventilador e IMU",
            "hw": ["4× M3 × 12", "4× tuerca M3", "4× M2.5 × 6"],
            "text": "Con `shell_fan.stl` en lugar de `shell.stl`, el ventilador de 30 mm va en el lateral justo encima del "
            "procesador de la Pi, por dentro (soplando hacia la Pi, tornillo desde fuera y tuerca del lado del ventilador) "
            "o por fuera (sobresale 7 mm; su cable entra por la ranura que sale del círculo hacia arriba). Rojo al pin 4 "
            "(5 V) de la Pi y negro al pin 6 (GND). Con la caja tumbada sobre ese lateral queda tapado: úsalo con la caja "
            "de pie. **Si no pones el ventilador**, cierra el hueco con `fan_grille.stl`: entra a presión desde fuera, sin "
            "tornillos, con el lado que más sobresale hacia arriba. La IMU BNO085 va en la base, bajo la mitad de atrás de la Pi, con 4 M2.5 × 6, directos al plástico, en el sitio que "
            "quede plano: **en el suelo** con la caja de pie, **en el tabique** con la caja tumbada; su cable va a "
            "la Pi. Hazlo antes del paso 3: con la Pi puesta no se llega bien. Boca abajo o unos grados torcida da "
            "igual: se pone a cero desde la consola. **Comprobarla:** con R2 quieto en suelo plano, en la consola "
            "**Setup → IMU** pulsa **Level here** (si R2 oscila, no guarda nada y te pide repetirlo con **Level "
            "again**). Luego pulsa DISPLAY hasta pasar US5: la página **IMU** de la pantalla (firmware de la Pico "
            "0.4.0) debe decir *levelled* y marcar unos 0° (izquierda en la imagen). Si dice NOT CONNECTED "
            "(derecha), la Pi no recibe nada de la IMU: revisa el cable y el puerto en Setup → IMU."},
     "en": {"title": "Optional: fan and IMU",
            "hw": ["4× M3 × 12", "4× M3 nut", "4× M2.5 × 6"],
            "text": "With `shell_fan.stl` instead of `shell.stl`, the 30 mm fan goes on the side right over the Pi's "
            "processor, inside (blowing onto the Pi, screw from outside and the nut on the fan's side) or outside (it "
            "sticks out 7 mm; its wire goes in through the slot running up from the circle). Red to the Pi's pin 4 "
            "(5 V), black to pin 6 (GND). With the box lying on that side it is covered: use it with the box standing. "
            "**If you don't fit the fan**, close the opening with `fan_grille.stl`: it pushes in from outside, without "
            "screws, its longer side up. The BNO085 IMU goes in the base, under the Pi's back half, with 4 M2.5 × 6, straight into the plastic, where it "
            "lies flat: **on the floor** with the box standing, **on the divider** with the box lying; its wire goes "
            "to the Pi. Do it before step 3: with the Pi in place it is hard to reach. Upside down or a few degrees "
            "off does not matter: it is zeroed from the console. **Check it:** with R2 still on a flat floor, press "
            "**Level here** in the console's **Setup → IMU** (if R2 sways it saves nothing and asks you to **Level "
            "again**). Then press DISPLAY past US5: the display's **IMU** page (Pico firmware 0.4.0) should say "
            "*levelled* and read about 0° (left in the picture). If it says NOT CONNECTED (right), the Pi gets "
            "nothing from the IMU: check the wire and the port in Setup → IMU."}})
g.NAMES = dict(g.NAMES, ins_m25=("Inserto térmico M2,5 (5 mm de largo, agujero de 3,6 mm)", "M2.5 heat-set insert (5 mm long, 3.6 mm hole)"),
               m25x6=("Tornillo M2.5 × 6", "M2.5 × 6 screw"))
g.SHORT = dict(g.SHORT, ins_m25="inserto M2,5")
g.SHORT_EN = dict(g.SHORT_EN, ins_m25="M2.5 insert")
g.OTHER = [o for o in g.OTHER if "USB-C" not in o[1] and "micro-USB" not in o[1] and "Pasacables" not in o[1]] + [
    ("1", "Cable micro-USB 2.0 a USB-A con clavija recta, unos 30 cm (ver «Conectores»)",
     "micro-USB 2.0 to USB-A cable with a straight plug, about 30 cm (see «Plugs»)"),
    ("1", "Cable USB-C macho recto a cable pelado (5 V a la Pi), 15–20 cm; 3 A para la Pi 4, 5 A para la Pi 5 (mide su clavija: `usbc_straight`)",
     "Straight USB-C male to bare wires (5 V to the Pi), 15–20 cm; 3 A for a Pi 4, 5 A for a Pi 5 (measure its plug: `usbc_straight`)"),
    ("1", "Kit FPC de HDMI: cabeza micro-HDMI recta, cinta plana y placa HDMI A hembra (`hdmi_holder.stl` la sujeta en la trasera)",
     "FPC HDMI kit: straight micro-HDMI head, flat ribbon and HDMI A female board (`hdmi_holder.stl` holds it on the back)"),
    ("1", "Opcional (paso 9): ventilador de 30 × 30 × 7 mm a 5 V (LD3007MS o similar)", "Optional (step 9): 30 × 30 × 7 mm 5 V fan (LD3007MS or similar)"),
    ("1", "Medidor de batería de panel, marco de hasta 61 × 33 mm (Supnova o similar) que admita la tensión de tu batería", "Panel battery meter, bezel up to 61 × 33 mm (Supnova or similar), rated for your battery's voltage"),
    ("1", "Opcional (paso 9): IMU Adafruit BNO085 (ref. 4754), 4 tornillos M2.5 × 6", "Optional (step 9): Adafruit BNO085 IMU (product 4754), 4 M2.5 × 6 screws"),
]
g.TXT = copy.deepcopy(g.TXT)
g.TXT["es"].update(title="Caja ROS2 rack · Instrucciones de montaje", intro=
    "Caja tipo rack, v5: la placa de la Pico, la Pi y el convertidor van de pie, en paralelo. 64 × 95 × 160 mm "
    "(0,97 L), sin ningún conector acodado: bajo la Pi hay sitio para un USB-C y un micro-HDMI rectos. La Pi va abajo y el convertidor arriba, para que su calor no suba hacia la Pi. Vale para la Pi 4 y la "
    "Pi 5: solo cambia el marco de la trasera. La OLED, el logo y las bahías de los sensores están en la pared "
    "principal; el XT60 y el interruptor (este en el lado de la Pico), en la frontal fija; los USB de la Pi y un HDMI de panel, detrás. Se fija al "
    "R2 de pie o tumbada con orejas desmontables. Los tornillos van a insertos, menos los del XT60 (tuerca) y los de la IMU (directos al plástico). Antes de imprimir mide lo que indica "
    "el README.")
g.TXT["en"].update(title="ROS2 rack box · Assembly instructions", intro=
    "Rack box, v5: the Pico board, the Pi and the converter stand on edge, side by side. 64 × 95 × 160 mm "
    "(0.97 L), with no angled plug at all: under the Pi there is room for a straight USB-C and micro-HDMI. The Pi sits low and the converter high, so its heat does not rise into the Pi. It takes a Pi 4 or a "
    "Pi 5: only the back frame changes. OLED, logo and the sensors' bays are on the main face; XT60 and switch (this "
    "one on the Pico side) on the fixed front; the Pi's USB and an HDMI panel jack at the back. It mounts on the R2 standing or lying down, with "
    "removable ears. The screws go into inserts, except the XT60's (a nut) and the IMU's (straight into the plastic). Before printing, measure what the README lists.")
g.BOX_DIMS = (64, 95, 160)
g.WIRING = copy.deepcopy(g.WIRING)
g.WIRING["es"].update(meter="Medidor de batería", imu_p="pines 1·9·29·17", slot="bahías de la cara", back="frontal", pi="Pi 4 / Pi 5",
                      micro="micro-USB recto: sale por la muesca trasera y entra en un USB de la Pi")
g.WIRING["en"].update(meter="Battery meter", imu_p="pins 1·9·29·17", slot="face bays", back="front", pi="Pi 4 / Pi 5",
                      micro="straight micro-USB: out of the back notch into a Pi USB port")
g.TXT["es"].update(angled="Conectores: hacia dónde sale cada cable")
g.TXT["en"].update(angled="Plugs: which way each cable goes")

STEPS, bom, fastener_table, write_guide, wiring_svg = g.STEPS, g.bom, g.fastener_table, g.write_guide, g.wiring_svg


def main(images=True):
    g.IMG.mkdir(parents=True, exist_ok=True)
    g.main(images)


if __name__ == "__main__":
    main(images="--no-images" not in sys.argv)
