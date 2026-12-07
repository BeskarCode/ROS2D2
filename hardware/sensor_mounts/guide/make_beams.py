# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The sensor placement guide's drawings (SVG), to scale, from the same numbers ROS2D2 uses.

    python hardware/sensor_mounts/guide/make_beams.py
        -> hardware/sensor_mounts/img/guia_*.svg (castellano) and guide_*.svg (English)

VL53L0X: 25 deg, 3 cm - 1.2 m. HC-SR04: 30 deg, 2 cm - 3 m (r2_sensors/config.py TYPES, firmware
Measure.h). Floor sensor: pitch > 30 deg, floor distance = z / sin(pitch) (r2_nav/nav_core.py).
"""
import math
import os
import re

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "img")
TOF = {"name": "VL53L0X", "fov": 25.0, "max": 1.2, "fill": "#a371f7", "line": "#7d4fd6"}
SONAR = {"name": "HC-SR04", "fov": 30.0, "max": 3.0, "fill": "#f0b429", "line": "#b7830c"}
LIDAR = {"fill": "#3fb950", "line": "#238636"}
TEXT, MUTED, GRID, FLOOR, BODY = "#1f2328", "#59636e", "#d0d7de", "#8c959f", "#e6e9ee"
FONT = "font-family='Segoe UI, Helvetica, Arial, sans-serif'"


class Svg:
    def __init__(self, w, h, title):
        self.w, self.h, self.items = w, h, []
        self.title = title

    def add(self, s):
        self.items.append(s)

    def text(self, x, y, s, size=13, colour=TEXT, anchor="start", weight="normal"):
        self.add(f"<text x='{x:.1f}' y='{y:.1f}' {FONT} font-size='{size}' fill='{colour}' "
                 f"text-anchor='{anchor}' font-weight='{weight}'>{s}</text>")

    def line(self, x1, y1, x2, y2, colour=GRID, width=1, dash=None):
        d = f" stroke-dasharray='{dash}'" if dash else ""
        self.add(f"<line x1='{x1:.1f}' y1='{y1:.1f}' x2='{x2:.1f}' y2='{y2:.1f}' stroke='{colour}' "
                 f"stroke-width='{width}'{d}/>")

    def poly(self, pts, fill, stroke, opacity=0.35, width=1.5):
        p = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        self.add(f"<polygon points='{p}' fill='{fill}' fill-opacity='{opacity}' stroke='{stroke}' "
                 f"stroke-width='{width}' stroke-linejoin='round'/>")

    def path(self, d, fill, stroke, opacity=0.35, width=1.5):
        self.add(f"<path d='{d}' fill='{fill}' fill-opacity='{opacity}' stroke='{stroke}' stroke-width='{width}'/>")

    def circle(self, x, y, r, fill, stroke="none", width=1):
        self.add(f"<circle cx='{x:.1f}' cy='{y:.1f}' r='{r:.1f}' fill='{fill}' stroke='{stroke}' stroke-width='{width}'/>")

    def rect(self, x, y, w, h, fill, stroke="none", rx=0):
        self.add(f"<rect x='{x:.1f}' y='{y:.1f}' width='{w:.1f}' height='{h:.1f}' rx='{rx}' fill='{fill}' stroke='{stroke}'/>")

    def save(self, name):
        body = "\n".join(self.items)
        svg = (f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {self.w} {self.h}' width='{self.w}' "
               f"height='{self.h}'>\n<title>{self.title}</title>\n"
               f"<rect width='100%' height='100%' fill='#ffffff'/>\n{body}\n</svg>\n")
        os.makedirs(OUT, exist_ok=True)
        for fname, text in ((name, svg), (EN_NAMES[name], english(svg))):
            with open(os.path.join(OUT, fname), "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
            print("wrote", fname)


EN_NAMES = {"guia_conos_arriba.svg": "guide_cones_top.svg", "guia_suelo_lado.svg": "guide_floor_side.svg",
            "guia_sensor_suelo.svg": "guide_floor_sensor.svg", "guia_separacion.svg": "guide_spacing.svg",
            "guia_propuesta_r2.svg": "guide_proposal_r2.svg", "guia_alturas_lado.svg": "guide_heights_side.svg"}
# The drawings are made in Spanish; the English copy swaps every text (and 0,5 -> 0.5)
EN = {
    "Los conos del VL53L0X y del HC-SR04 vistos desde arriba, a escala": "The VL53L0X and HC-SR04 cones seen from above, to scale",
    "Vistos desde arriba, a escala": "Seen from above, to scale",
    "Los dos sensores en el mismo punto, mirando a la derecha. Cada cono llega hasta donde ROS2D2 corta su alcance.":
        "Both sensors at the same point, looking right. Each cone reaches as far as ROS2D2 cuts its range.",
    "VL53L0X: 25°, hasta 1,2 m": "VL53L0X: 25°, up to 1.2 m",
    "HC-SR04: ~30°, hasta 3 m": "HC-SR04: ~30°, up to 3 m",
    "Una propuesta de colocación en R2, vista desde arriba": "A placement proposal for R2, seen from above",
    "Una propuesta para R2, desde arriba": "A proposal for R2, from above",
    "Frente hacia arriba, a escala. Cada sensor en el contorno de R2, mirando hacia fuera.":
        "Front up, to scale. Each sensor on R2's outline, looking straight out.",
    "Los HC-SR04 se dibujan hasta 2 m (llegan a 3 m) y el lidar, hasta 2,4 m (llega a 12 m).":
        "The HC-SR04 are drawn to 2 m (they reach 3 m) and the lidar to 2.4 m (it reaches 12 m).",
    "Al frente, en el centro: un HC-SR04 (cristal),": "Ahead, in the centre: one HC-SR04 (glass),",
    "un VL53L0X hacia arriba (mesas) y uno al suelo (escalones)": "a VL53L0X looking up (tables) and one at the floor (steps)",
    "2 HC-SR04 detrás, mirando a ±170°: se cruzan a 70 cm": "2 HC-SR04 at the back, looking at ±170°: they cross at 70 cm",
    "(la parte de atrás de los foot al girar y el paso corto atrás)": "(the back of the feet when turning, and the short step back)",
    "lado: HC-SR04 a 60 cm": "side: HC-SR04 at 60 cm",
    "y VL53L0X abajo": "and VL53L0X down low",
    "Las alturas de los sensores, vistas de lado": "The sensors' heights, seen from the side",
    "De lado: a qué altura va cada sensor": "From the side: how high each sensor goes",
    "Cada sensor ve algo que el lidar no ve: por encima de su plano, el suelo, los lados o detrás. Medidas de R2 aproximadas.":
        "Each sensor sees something the lidar does not: above its plane, the floor, the sides or behind. R2's sizes are approximate.",
    "mesa, 73 cm": "table, 73 cm",
    "plano del lidar (24 cm)": "the lidar's plane (24 cm)",
    "VL53L0X de suelo: 26 cm, 40° abajo": "floor VL53L0X: 26 cm, 40° down",
    "HC-SR04: 28 cm, +10°": "HC-SR04: 28 cm, +10°",
    "VL53L0X hacia arriba: 30 cm, +30° (mesas)": "VL53L0X looking up: 30 cm, +30° (tables)",
    "HC-SR04 de detrás: 25 cm, +10°": "back HC-SR04: 25 cm, +10°",
    "HC-SR04 laterales: 60 cm (miran a los lados)": "side HC-SR04: 60 cm (looking sideways)",
    "VL53L0X laterales: 20 cm, +5° (miran a los lados)": "side VL53L0X: 20 cm, +5° (looking sideways)",
    "lidar (en el plano de su altura)": "lidar (in the plane at its height)",
    "Los lados del cuerpo y los foot quedan fuera del lidar.": "The body's sides and the foot are outside the lidar's view.",
    "El sensor de suelo: un VL53L0X inclinado hacia abajo": "The floor sensor: a VL53L0X tilted down",
    "El sensor de suelo (escalones y cosas bajas)": "The floor sensor (steps and low things)",
    "Un VL53L0X inclinado más de 30° hacia abajo. Ejemplo: a 10 cm del suelo e inclinado 45°.":
        "A VL53L0X tilted more than 30° down. Example: 10 cm above the floor, tilted 45°.",
    "escalón": "step",
    "VL53L0X, 45° hacia abajo": "VL53L0X, 45° down",
    "mira 10 cm por delante": "looks 10 cm ahead",
    "lee 14 cm en suelo plano": "reads 14 cm on a flat floor",
    "Lo que hace la navegación:": "What the navigation does:",
    "• lee menos del 80 % (11 cm): algo bajo delante → para": "• reads under 80 % (11 cm): something low ahead → stops",
    "• lee más del 140 % (20 cm) o nada: escalón o agujero → para": "• reads over 140 % (20 cm) or nothing: a step or a hole → stops",
    "Mira por delante = altura ÷ tan(inclinación)": "Looks ahead = height ÷ tan(tilt)",
    "Lee en suelo plano = altura ÷ sen(inclinación)": "Reads on a flat floor = height ÷ sin(tilt)",
    "Tiene que mirar más lejos de lo que R2 tarda en frenar.": "It must look further ahead than R2 needs to stop.",
    "Separación entre dos sensores: sin hueco y con hueco": "Spacing between two sensors: no gap and a gap",
    "Separación entre sensores": "Spacing between sensors",
    "Dos VL53L0X en el mismo punto, vistos desde arriba. Separados como mucho el ancho del cono, no queda hueco.":
        "Two VL53L0X at the same point, seen from above. Spaced at most one cone width apart, there is no gap.",
    "25° entre ellos: sin hueco": "25° apart: no gap",
    "50° entre ellos: hueco en el medio": "50° apart: a gap in the middle",
    "no lo ve": "neither",
    "ninguno": "sees it",
    "Dónde toca el suelo el cono de cada sensor, según su altura": "Where each sensor's cone meets the floor, by its height",
    "De lado: dónde toca el suelo cada cono": "From the side: where each cone meets the floor",
    "Sensor mirando al frente; se dibuja la mitad de abajo del cono (línea discontinua: su eje). Desde el punto rojo lee el suelo como un obstáculo.":
        "Sensor looking straight ahead; the lower half of the cone is drawn (dashed line: its axis). From the red dot on it reads the floor as an obstacle.",
    "suelo": "floor",
    "Punto rojo: donde el borde de abajo del cono toca el suelo (altura ÷ tan(medio cono)). Sin punto: no llega a tocarlo dentro de su alcance.":
        "Red dot: where the cone's lower edge meets the floor (height ÷ tan(half cone)). No dot: it does not reach it within its range.",
}
EN_PATTERNS = [(re.compile(r"^(\d+) cm de ancho$"), r"\1 cm wide"), (re.compile(r"^alcance (.+)$"), r"range \1")]


def english(svg):
    def tr(m):
        text = m.group(2)
        out = EN.get(text, text)
        for pat, rep in EN_PATTERNS:
            out = pat.sub(rep, out)
        out = re.sub(r"(\d),(\d)", r"\1.\2", out)
        return m.group(1) + out + m.group(3)
    return re.sub(r"(<(?:text|title)[^>]*>)([^<]*)(</)", tr, svg)


def sector(cx, cy, heading_deg, fov_deg, r, steps=24):
    """Points of a cone seen from above: apex, then the arc. Heading 0 = up (to the right of the page
    is +90), angles clockwise as on paper."""
    pts = [(cx, cy)]
    a0, a1 = heading_deg - fov_deg / 2, heading_deg + fov_deg / 2
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        pts.append((cx + r * math.sin(a), cy - r * math.cos(a)))
    return pts


# ---------- 1. the two cones from above, to scale ----------
def beams_top():
    s = Svg(900, 470, "Los conos del VL53L0X y del HC-SR04 vistos desde arriba, a escala")
    scale = 240                                   # px per metre
    x0, y0 = 70, 235                              # the sensors' position (both), pointing right
    s.text(20, 28, "Vistos desde arriba, a escala", 17, weight="bold")
    s.text(20, 50, "Los dos sensores en el mismo punto, mirando a la derecha. Cada cono llega hasta donde ROS2D2 corta su alcance.",
           13, MUTED)
    for d in (0.5, 1.0, 1.5, 2.0, 2.5, 3.0):
        x = x0 + d * scale
        s.line(x, 70, x, 430, GRID, 1, "4 4")
        s.text(x, 450, f"{d:g} m".replace(".", ","), 12, MUTED, "middle")
    for sens, label_y in ((SONAR, 0), (TOF, 0)):
        pts = sector(x0, y0, 90, sens["fov"], sens["max"] * scale)
        s.poly(pts, sens["fill"], sens["line"], 0.28 if sens is SONAR else 0.45)
    # widths
    for sens, ds, side in ((TOF, (0.5, 1.0), -1), (SONAR, (1.0, 2.0, 3.0), 1)):
        for d in ds:
            half = d * math.tan(math.radians(sens["fov"] / 2)) * scale
            x = x0 + d * scale
            s.line(x, y0 - half, x, y0 + half, sens["line"], 2)
            w_cm = 2 * d * math.tan(math.radians(sens["fov"] / 2)) * 100
            right = x + 4 + 110 < s.w
            y = y0 - half - 8 if side < 0 else (y0 + half + 18 if right else y0 + half - 8)
            s.text(x + 4 if right else x - 6, y, f"{w_cm:.0f} cm de ancho", 12, sens["line"],
                   "start" if right else "end", "bold")
    s.circle(x0, y0, 6, TEXT)
    s.text(x0 - 10, y0 + 4, "sensor", 12, TEXT, "end")
    # legend
    s.rect(560, 82, 16, 16, TOF["fill"], TOF["line"])
    s.text(584, 95, "VL53L0X: 25°, hasta 1,2 m", 13)
    s.rect(560, 106, 16, 16, SONAR["fill"], SONAR["line"])
    s.text(584, 119, "HC-SR04: ~30°, hasta 3 m", 13)
    s.save("guia_conos_arriba.svg")


# ---------- 2. from the side: where each cone meets the floor ----------
def floor_side():
    s = Svg(900, 520, "Dónde toca el suelo el cono de cada sensor, según su altura")
    scale = 260
    s.text(20, 28, "De lado: dónde toca el suelo cada cono", 17, weight="bold")
    s.text(20, 50, "Sensor mirando al frente; se dibuja la mitad de abajo del cono (línea discontinua: su eje). "
                   "Desde el punto rojo lee el suelo como un obstáculo.", 13, MUTED)
    panels = ((TOF, 85, (0.10, 0.20, 0.27)), (SONAR, 300, (0.10, 0.20, 0.40)))
    for sens, top, heights in panels:
        floor_y = top + 165
        x0 = 90
        s.text(20, top + 6, sens["name"], 15, sens["line"], weight="bold")
        s.line(x0 - 20, floor_y, 880, floor_y, FLOOR, 2)
        s.text(875, floor_y + 16, "suelo", 12, MUTED, "end")
        for d in (0.5, 1.0, 1.5, 2.0, 2.5, 3.0):
            x = x0 + d * scale / 1.0 * (1 if sens is TOF else 1)
            if x > 870:
                continue
        half = math.radians(sens["fov"] / 2)
        for i, h in enumerate(heights):
            y = floor_y - h * scale
            reach = sens["max"] * scale
            hit = h / math.tan(half)                   # metres ahead where the lower edge meets the floor
            low_end = (x0 + min(hit, sens["max"]) * scale,
                       y + min(hit, sens["max"]) * math.tan(half) * scale)
            mid_end = (x0 + reach, y)
            s.line(x0, y, x0 + reach, y, sens["line"], 1, "5 4")
            pts = [(x0, y), mid_end]
            if hit < sens["max"]:
                pts += [(x0 + reach, floor_y), low_end]
            else:
                pts += [(x0 + reach, y + reach * math.tan(half))]
            s.poly(pts, sens["fill"], sens["line"], 0.18 + 0.08 * i, 1)
            s.circle(x0, y, 4, TEXT)
            s.text(x0 - 8, y + 4, f"{h * 100:.0f} cm", 12, TEXT, "end")
            if hit < sens["max"]:
                hx = x0 + hit * scale
                s.circle(hx, floor_y, 5, "#cf222e")
                s.text(hx, floor_y + 22 + 0 * i, f"{hit:.2f} m".replace(".", ","), 12, "#cf222e", "middle", "bold")
        s.text(x0 + sens["max"] * scale - 4, top + 6, f"alcance {sens['max']:g} m".replace(".", ","), 12, MUTED, "end")
    s.text(20, 505, "Punto rojo: donde el borde de abajo del cono toca el suelo (altura ÷ tan(medio cono)). "
                    "Sin punto: no llega a tocarlo dentro de su alcance.", 12, MUTED)
    s.save("guia_suelo_lado.svg")


# ---------- 3. the floor sensor ----------
def floor_sensor():
    s = Svg(900, 360, "El sensor de suelo: un VL53L0X inclinado hacia abajo")
    scale = 900
    s.text(20, 28, "El sensor de suelo (escalones y cosas bajas)", 17, weight="bold")
    s.text(20, 50, "Un VL53L0X inclinado más de 30° hacia abajo. Ejemplo: a 10 cm del suelo e inclinado 45°.", 13, MUTED)
    floor_y, x0 = 300, 150
    h, pitch = 0.10, 45.0
    y0 = floor_y - h * scale
    s.rect(30, floor_y - 0.32 * scale + 40, x0 - 30, 0.32 * scale - 40, BODY, "#afb8c1", 6)
    s.text(40, floor_y - 30, "R2", 12, MUTED)
    s.line(10, floor_y, 600, floor_y, FLOOR, 2)
    # the step down
    step_x = x0 + 0.17 * scale
    s.line(step_x, floor_y, step_x, floor_y + 40, FLOOR, 2)
    s.line(step_x, floor_y + 40, 880, floor_y + 40, FLOOR, 2)
    s.text(step_x + 8, floor_y + 34, "escalón", 12, MUTED)
    half = math.radians(TOF["fov"] / 2)
    p = math.radians(pitch)
    ahead = h / math.tan(p)
    read = h / math.sin(p)
    for sgn in (-1, 1):
        a = p + sgn * half
        pass
    a_hi, a_lo = p - half, p + half
    pts = [(x0, y0), (x0 + h / math.tan(a_hi) * scale, floor_y), (x0 + h / math.tan(a_lo) * scale, floor_y)]
    s.poly(pts, TOF["fill"], TOF["line"], 0.4)
    s.line(x0, y0, x0 + ahead * scale, floor_y, TOF["line"], 2, "5 4")
    s.circle(x0, y0, 5, TEXT)
    s.text(x0 + 10, y0 - 8, "VL53L0X, 45° hacia abajo", 12, TEXT)
    s.line(x0 - 12, y0, x0 - 12, floor_y, TEXT, 1)
    s.text(x0 - 16, (y0 + floor_y) / 2 + 4, "10 cm", 12, TEXT, "end")
    s.line(x0, floor_y + 14, x0 + ahead * scale, floor_y + 14, "#0969da", 2)
    s.text(x0 + ahead * scale / 2, floor_y + 30, f"mira {ahead * 100:.0f} cm por delante", 12, "#0969da", "middle", "bold")
    s.text(x0 + 0.19 * scale, y0 + 10, f"lee {read * 100:.0f} cm en suelo plano", 12, TOF["line"], "start", "bold")
    x = 520
    s.text(x, 100, "Lo que hace la navegación:", 13, TEXT, weight="bold")
    s.text(x, 122, f"• lee menos del 80 % ({read * 0.8 * 100:.0f} cm): algo bajo delante → para", 12)
    s.text(x, 142, f"• lee más del 140 % ({read * 1.4 * 100:.0f} cm) o nada: escalón o agujero → para", 12)
    s.text(x, 170, "Mira por delante = altura ÷ tan(inclinación)", 12, MUTED)
    s.text(x, 188, "Lee en suelo plano = altura ÷ sen(inclinación)", 12, MUTED)
    s.text(x, 206, "Tiene que mirar más lejos de lo que R2 tarda en frenar.", 12, MUTED)
    s.save("guia_sensor_suelo.svg")


# ---------- 4. spacing: no gap vs a gap ----------
def spacing():
    s = Svg(900, 330, "Separación entre dos sensores: sin hueco y con hueco")
    scale = 230
    s.text(20, 28, "Separación entre sensores", 17, weight="bold")
    s.text(20, 50, "Dos VL53L0X en el mismo punto, vistos desde arriba. Separados como mucho el ancho del cono, no queda hueco.",
           13, MUTED)
    for cx, sep, title, colour in ((230, 25, "25° entre ellos: sin hueco", "#1a7f37"),
                                   (670, 50, "50° entre ellos: hueco en el medio", "#cf222e")):
        cy, r = 310, 205
        for sgn in (-1, 1):
            s.poly(sector(cx, cy, sgn * sep / 2, TOF["fov"], r), TOF["fill"], TOF["line"], 0.4)
        s.circle(cx, cy, 5, TEXT)
        s.text(cx, 78, title, 14, colour, "middle", "bold")
        if sep > TOF["fov"]:
            gap = sector(cx, cy, 0, sep - TOF["fov"], r)
            s.poly(gap, "#cf222e", "#cf222e", 0.12, 1)
            s.text(cx, 150, "no lo ve", 12, "#cf222e", "middle")
            s.text(cx, 166, "ninguno", 12, "#cf222e", "middle")
    s.save("guia_separacion.svg")


# ---------- 5. the proposal on R2, from above ----------
R2_SENSORS = [   # (type, x forward m, y left m, yaw deg + = left, how far it is drawn m): all 9, symmetric,
    # each one only where the lidar does not look (the lidar has the front)
    (TOF, 0.22, 0.0, 0.0, 1.2),                                             # ahead, skirt (30 cm, 30 deg up): tables
    (TOF, 0.23, 0.0, 0.0, 0.24),                                            # floor (skirt, 26 cm, 40 deg down): steps
    (SONAR, 0.23, 0.0, 0.0, 2.0),                                           # ahead (skirt, 28 cm, 10 deg up): glass
    (SONAR, -0.04, 0.42, 90.0, 2.0), (SONAR, -0.04, -0.42, -90.0, 2.0),     # sides, high (60 cm, boosters)
    (TOF, 0.10, 0.375, 90.0, 1.2), (TOF, 0.10, -0.375, -90.0, 1.2),         # sides, low (20 cm, outside the feet)
    (SONAR, -0.222, 0.060, 170.0, 2.0), (SONAR, -0.222, -0.060, -170.0, 2.0),   # behind (25 cm, 10 deg up), crossing
]
LIDAR_Z = 0.24     # the lidar's height on the front leg


def layout_top():
    s = Svg(900, 900, "Una propuesta de colocación en R2, vista desde arriba")
    scale = 140
    cx, cy = 450, 440                     # R2's centre; forward = up
    reach = 2.0                           # the HC-SR04 drawn to 2 m (they reach 3 m)
    s.text(20, 28, "Una propuesta para R2, desde arriba", 17, weight="bold")
    s.text(20, 50, "Frente hacia arriba, a escala. Cada sensor en el contorno de R2, mirando hacia fuera.", 13, MUTED)
    s.text(20, 68, "Los HC-SR04 se dibujan hasta 2 m (llegan a 3 m) y el lidar, hasta 2,4 m (llega a 12 m).", 13, MUTED)

    def at(x, y):                          # R2 metres (x forward, y left) -> page
        return cx - y * scale, cy - x * scale
    lx, ly = at(0.17, 0.0)
    s.poly(sector(lx, ly, 0, 200, 2.4 * scale, 60), LIDAR["fill"], LIDAR["line"], 0.10, 1)
    for sens, x, y, yaw, drawn in R2_SENSORS:
        px, py = at(x, y)
        r = min(drawn, reach) * scale
        s.poly(sector(px, py, -yaw, sens["fov"], r), sens["fill"], sens["line"], 0.30 if sens is SONAR else 0.45)
    s.circle(cx, cy, 0.23 * scale, BODY, "#8c959f", 1.5)
    # the feet as the console draws them (sensormath.js R2.feet): outer feet at x -0.04, y +-0.30,
    # 15 cm wide and 34 cm long; the centre foot AHEAD (three-leg stance), at x 0.14, 12 x 20 cm
    for x, y, w, l in ((-0.04, 0.30, 0.15, 0.34), (-0.04, -0.30, 0.15, 0.34), (0.14, 0.0, 0.12, 0.20)):
        fx, fyy = at(x + l / 2, y + w / 2)
        s.rect(fx, fyy, w * scale, l * scale, "#d0d7de", "#8c959f", 4)
    for side in (1, -1):                    # the boosters, on the outside of each leg (60 cm up)
        bx, by = at(0.03, 0.42 if side > 0 else -0.375)
        s.rect(bx, by, 0.045 * scale, 0.14 * scale, "#e6d3a3", "#b08800", 3)
        tx, ty = at(-0.20, side * 0.40)
        s.text(tx, ty, "booster", 10, "#7d5e00", "middle")
    s.text(cx, cy + 5, "R2", 15, TEXT, "middle", "bold")
    for sens, x, y, yaw, drawn in R2_SENSORS:
        px, py = at(x, y)
        s.circle(px, py, 4, sens["line"])
    # labels, in the empty spaces
    s.text(cx + 1.95 * scale, cy - 1.72 * scale, "lidar: 200°, 12 m", 13, LIDAR["line"], "middle", "bold")
    s.text(cx + 0.55 * scale, cy - 2.05 * scale, "Al frente, en el centro: un HC-SR04 (cristal),", 12, SONAR["line"],
           "start", "bold")
    s.text(cx + 0.55 * scale, cy - 1.92 * scale, "un VL53L0X hacia arriba (mesas) y uno al suelo (escalones)", 12, TOF["line"],
           "start")
    s.text(cx, cy + 2.38 * scale, "2 HC-SR04 detrás, mirando a ±170°: se cruzan a 70 cm", 12, SONAR["line"], "middle", "bold")
    s.text(cx, cy + 2.51 * scale, "(la parte de atrás de los foot al girar y el paso corto atrás)", 12, SONAR["line"], "middle")
    for side in (-1, 1):
        s.text(cx + side * 1.6 * scale, cy - 0.75 * scale, "lado: HC-SR04 a 60 cm", 12, MUTED, "middle", "bold")
        s.text(cx + side * 1.6 * scale, cy - 0.62 * scale, "y VL53L0X abajo", 12, MUTED, "middle")
    y = 840
    s.rect(30, y, 16, 16, TOF["fill"], TOF["line"])
    s.text(54, y + 13, "VL53L0X", 13)
    s.rect(30, y + 26, 16, 16, SONAR["fill"], SONAR["line"])
    s.text(54, y + 39, "HC-SR04", 13)
    s.rect(500, y, 16, 16, LIDAR["fill"], LIDAR["line"])
    s.text(524, y + 13, "lidar (en el plano de su altura)", 13)
    s.text(500, y + 39, "Los lados del cuerpo y los foot quedan fuera del lidar.", 12, MUTED)
    s.save("guia_propuesta_r2.svg")


SIDE = [   # (type, x m, z m, elevation deg + = up, or None: it looks sideways (no cone here), label)
    (TOF, 0.23, 0.26, -40.0, "VL53L0X de suelo: 26 cm, 40° abajo"),
    (SONAR, 0.23, 0.28, 10.0, "HC-SR04: 28 cm, +10°"),
    (TOF, 0.23, 0.30, 30.0, "VL53L0X hacia arriba: 30 cm, +30° (mesas)"),
    (SONAR, -0.23, 0.25, 170.0, "HC-SR04 de detrás: 25 cm, +10°"),
    (SONAR, 0.0, 0.60, None, "HC-SR04 laterales: 60 cm (miran a los lados)"),
    (TOF, 0.0, 0.20, None, "VL53L0X laterales: 20 cm, +5° (miran a los lados)"),
]


def side_heights():
    s = Svg(900, 560, "Las alturas de los sensores, vistas de lado")
    scale = 250
    ox, floor_y = 330, 440                 # R2's centre on the floor
    x_min, x_max = -1.1, 2.25
    s.text(20, 28, "De lado: a qué altura va cada sensor", 17, weight="bold")
    s.text(20, 50, "Cada sensor ve algo que el lidar no ve: por encima de su plano, el suelo, los lados o detrás. Medidas de R2 aproximadas.",
           13, MUTED)

    def at(x, z):
        return ox + x * scale, floor_y - z * scale

    # the floor, with a step down ahead
    step = 0.62
    s.line(*at(x_min, 0), *at(step, 0), FLOOR, 2)
    s.line(*at(step, 0), *at(step, -0.12), FLOOR, 2)
    s.line(*at(step, -0.12), *at(x_max, -0.12), FLOOR, 2)
    sx, sy = at(step + 0.04, -0.12)
    s.text(sx, sy - 6, "escalón", 12, MUTED)
    # a table ahead
    tx0, tx1, tz = 1.05, 1.95, 0.73
    x0, y0 = at(tx0, tz)
    x1, _ = at(tx1, tz)
    s.rect(x0, y0, x1 - x0, 6, "#c9b18a", "#8a6d3b", 1)
    for lx in (tx0 + 0.04, tx1 - 0.06):
        px, py = at(lx, tz)
        s.rect(px, py, 6, 0.73 * scale - 0.12 * scale, "#c9b18a", "#8a6d3b")
    s.text((x0 + x1) / 2, y0 - 8, "mesa, 73 cm", 12, "#8a6d3b", "middle")
    # the lidar's plane
    lx, ly = at(0.17, LIDAR_Z)
    ex, _ = at(x_max, LIDAR_Z)
    s.line(lx, ly, ex, ly, LIDAR["line"], 2, "8 5")
    s.text(ex - 4, ly - 6, "plano del lidar (24 cm)", 12, LIDAR["line"], "end", "bold")
    # the cones, cut by the floor (and by the step)
    for sens, x, z, elev, label in SIDE:
        if elev is None:
            continue
        half = sens["fov"] / 2
        reach = min(sens["max"], 2.0)
        pts = [at(x, z)]
        for i in range(41):
            a = math.radians(elev - half + sens["fov"] * i / 40)
            dx, dz = math.cos(a), math.sin(a)
            t = reach
            if dz < 0:
                # the floor ahead of the step is at 0, past it at -0.12
                t_floor = z / -dz
                if x + dx * t_floor > step and dx > 0:
                    t_floor = (z + 0.12) / -dz
                t = min(t, t_floor)
            ex_, ez_ = x + dx * t, z + dz * t
            ex_ = max(x_min, min(x_max, ex_))
            pts.append(at(ex_, ez_))
        s.poly(pts, sens["fill"], sens["line"], 0.35 if sens is TOF else 0.22, 1.2)
    # R2, on top of the cones
    bx, by = at(-0.23, 0.88)
    s.rect(bx, by, 0.46 * scale, 0.76 * scale, BODY, "#8c959f", 6)
    dx_, dy_ = at(0.0, 0.88)
    s.path(f"M {dx_ - 0.23 * scale:.1f} {dy_:.1f} A {0.23 * scale:.1f} {0.2 * scale:.1f} 0 0 1 {dx_ + 0.23 * scale:.1f} {dy_:.1f} Z",
           "#dfe3e8", "#8c959f", 1, 1.2)
    fx, fy = at(0.12, 0.35)
    s.rect(fx, fy, 0.12 * scale, 0.35 * scale, "#d0d7de", "#8c959f", 3)
    s.text(*at(-0.02, 0.76), "R2", 15, TEXT, "middle", "bold")
    for sens, x, z, elev, label in SIDE:
        px, py = at(x, z)
        s.circle(px, py, 4, sens["line"])
    # labels, beside each sensor
    for (sens, x, z, elev, label), (lx_, lz_, anchor) in zip(SIDE, ((0.33, 0.13, "start"), (1.15, 0.42, "start"),
                                                                (0.32, 1.02, "start"), (-0.30, 1.22, "end"),
                                                                (-1.25, -0.22, "start"), (-1.25, -0.30, "start"))):
        px, py = at(lx_, lz_)
        s.text(px, py, label, 12, sens["line"], anchor, "bold")
    s.save("guia_alturas_lado.svg")


if __name__ == "__main__":
    beams_top()
    floor_side()
    floor_sensor()
    spacing()
    layout_top()
    side_heights()
