"""Draws img/plano_ojo_radar.svg (Spanish) and img/plan_radar_eye.svg (English): how the camera sits in the radar eye.
The numbers are the ones of camera_mount.scad: change them in both."""
import math
from pathlib import Path

R, WALL, GLUE, HOLE, BORE = 50, 0.7, 0.2, 14.8, 15.4
LENS_H, RING_R, POCKET = 21, 27, 13.5
Q = math.sqrt(2)                     # the cut goes along the diagonal: it meets 2 screws
FRONT = math.sqrt(R ** 2 - (HOLE / 2) ** 2)
FOOT = FRONT - LENS_H
CAM = FOOT - 1.6
PZ = FOOT + 12.5 + 0.9
SCREW = 14 * Q
S = 8
CX, CY = 150, 530           # section: the front of the ball (z = 50) is at x = CX

T = {
    'es': dict(title='Cámara en el radar eye', sub='Corte en diagonal, por dos de los tornillos. Medidas en mm.', back='Vista por detrás',
               ball='Bola transparente, Ø100', hole='Agujero de la bola: Ø14,8', flush='La lente queda a ras del borde del agujero',
               ring='Anillo, pegado por dentro de la bola', insert='Inserto M2, uno en cada apoyo del anillo', cam='Cámara OV5647, apoyada en el anillo',
               screw='4 tornillos M2 × 6, por los agujeros de la cámara', front='DELANTE', screws='4 × M2 × 6', ribbon='Cable plano', up='ARRIBA'),
    'en': dict(title='Camera in the radar eye', sub='Cut along the diagonal, through two of the screws. Sizes in mm.', back='Seen from behind',
               ball='Clear ball, Ø100', hole='Hole in the ball: Ø14.8', flush='The lens sits flush with the edge of the hole',
               ring='Ring, glued to the inside of the ball', insert='M2 insert, one in each foot of the ring', cam='OV5647 camera, resting on the ring',
               screw='4 M2 × 6 screws, through the holes of the camera', front='FRONT', screws='4 × M2 × 6', ribbon='Ribbon cable', up='UP'),
}


def draw(t, comma):
    o = []
    X = lambda z: CX + (R - z) * S
    Y = lambda y: CY - y * S
    num = lambda v: f'{v:.1f}'.replace('.', ',') if comma else f'{v:.1f}'
    poly = lambda pts, c: o.append(f'<polygon class="{c}" points="' + ' '.join(f'{X(z):.1f},{Y(y):.1f}' for z, y in pts) + '"/>')
    box = lambda z0, z1, y0, y1, c: poly([(z0, y0), (z1, y0), (z1, y1), (z0, y1)], c)
    text = lambda x, y, s, c='t', a='start': o.append(f'<text class="{c}" x="{x:.1f}" y="{y:.1f}" text-anchor="{a}">{s}</text>')
    line = lambda x0, y0, x1, y1, c: o.append(f'<line class="{c}" x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}"/>')

    def arc(r, y0, y1, n=60):
        a0, a1 = math.asin(y0 / r), math.asin(y1 / r)
        return [(r * math.cos(a0 + (a1 - a0) * k / n), r * math.sin(a0 + (a1 - a0) * k / n)) for k in range(n + 1)]

    def note(s, x, y, z, yy):                     # label at the right, with its line to (z, yy)
        o.append(f'<path class="lead" d="M{x - 8},{y - 5} L{X(z):.1f},{Y(yy):.1f}"/><circle class="dot" cx="{X(z):.1f}" cy="{Y(yy):.1f}" r="3.5"/>')
        text(x, y, s)

    def dim_v(x, y0, y1, s):
        for y in (y0, y1):
            line(x - 6, Y(y), x + 6, Y(y), 'dim')
        line(x, Y(y0), x, Y(y1), 'dim')
        text(x - 10, Y((y0 + y1) / 2) + 5, s, 'd', 'end')

    def dim_h(z0, z1, y, s):
        for z in (z0, z1):
            line(X(z), y - 6, X(z), y + 6, 'dim')
        line(X(z0), y, X(z1), y, 'dim')
        text((X(z0) + X(z1)) / 2, y + 20, s, 'd', 'middle')

    ri = R - WALL - GLUE
    for s in (1, -1):
        m = lambda pts: [(z, s * y) for z, y in pts]
        poly(m(arc(R, HOLE / 2, R) + arc(R - WALL, HOLE / 2, R - WALL)[::-1]), 'ball')
        poly(m([(FOOT, RING_R)] + arc(ri, BORE / 2, RING_R)[::-1]
               + [(PZ + POCKET - BORE / 2, BORE / 2), (PZ, POCKET), (FOOT + 5, POCKET), (FOOT + 3.2, 16.2), (FOOT, 16.2)]), 'ring')
        box(FOOT, FOOT + 11, s * SCREW - 1.2, s * SCREW + 1.2, 'hole')
        box(FOOT, FOOT + 4, s * SCREW - 1.7, s * SCREW + 1.7, 'ins')
    box(CAM, FOOT, -16 * Q, 16 * Q, 'pcb')
    box(FOOT, FOOT + 12.5, -11, 11, 'lens')
    box(FOOT, FRONT - 6, -6, 6, 'lens')
    box(FRONT - 6, FRONT, -7, 7, 'lens')
    for s in (1, -1):
        box(CAM, CAM + 6, s * SCREW - 0.95, s * SCREW + 0.95, 'scr')
        box(CAM - 1.4, CAM, s * SCREW - 1.9, s * SCREW + 1.9, 'scr')
    line(X(53), Y(0), X(CAM - 8), Y(0), 'axis')
    line(X(FRONT), Y(-13), X(FRONT), Y(13), 'axis')

    dim_v(X(54), -HOLE / 2, HOLE / 2, 'Ø' + num(HOLE))
    dim_h(FRONT, FOOT, Y(-57), str(LENS_H))
    dim_h(R, 0, Y(-64), '50')
    line(X(FOOT), Y(-17 * Q), X(FOOT), Y(-56), 'ext')
    line(X(FRONT), Y(-9), X(FRONT), Y(-56), 'ext')
    text(X(60), Y(18), t['front'], 'd', 'middle')
    o.append(f'<path class="arrow" d="M{X(56):.1f},{Y(15.5):.1f} h-50 m10,-6 l-10,6 l10,6"/>')

    nx = 690
    note(t['ball'], nx, 150, 22, math.sqrt(49.65 ** 2 - 22 ** 2))
    note(t['ring'], nx, 205, 39.5, 24.5)
    note(t['insert'], nx, 260, FOOT + 2.5, SCREW + 1.2)
    note(t['cam'], nx, 315, CAM + 0.8, 13)
    note(t['screw'], nx, 370, CAM - 0.8, SCREW - 0.6)
    text(60, 1115, t['hole'] + '. ' + t['flush'] + '.')

    # seen from behind
    bx, by, k = 1010, 850, 4.4
    bar = lambda x0, x1, y0, y1, c: o.append(f'<rect class="{c}" x="{bx + x0 * k:.1f}" y="{by - y1 * k:.1f}" width="{(x1 - x0) * k:.1f}" height="{(y1 - y0) * k:.1f}"/>')
    text(bx, by - R * k - 40, t['back'], 'h2', 'middle')
    o.append(f'<circle class="ballf" cx="{bx}" cy="{by}" r="{R * k}"/><circle class="ring" cx="{bx}" cy="{by}" r="{RING_R * k}"/>')
    bar(-8, 8, -34, -15, 'ribf')
    bar(-16, 16, -16, 16, 'pcb')
    for u in (-14, 14):
        for v in (-14, 14):
            o.append(f'<circle class="scr" cx="{bx + u * k:.1f}" cy="{by + v * k:.1f}" r="{1.9 * k:.1f}"/>')
    ex = bx + R * k + 16
    o.append(f'<path class="lead" d="M{ex},{by - 110} L{bx + 14 * k:.1f},{by - 14 * k:.1f}"/><path class="lead" d="M{ex},{by + 130} L{bx + 6 * k:.1f},{by + 30 * k:.1f}"/>')
    text(ex + 6, by - 105, t['screws'])
    text(ex + 6, by + 135, t['ribbon'])
    text(bx, by - R * k - 12, '↑ ' + t['up'], 'd', 'middle')

    css = '''text{font-family:Segoe UI,Arial,sans-serif;fill:#1c2733}.h1{font-size:30px;font-weight:700}.h2{font-size:20px;font-weight:700}
.t{font-size:17px}.d{font-size:17px;font-weight:600;fill:#0b5cad}.ball{fill:#bfe0f5;stroke:#4a8fbd}.ballf{fill:#e6f3fb;stroke:#4a8fbd;stroke-width:2}
.ring{fill:#e8e8e4;stroke:#555}.hole{fill:#fff;stroke:#555}.ins{fill:#d9a441;stroke:#8a6114}
.pcb{fill:#2a9351;stroke:#145c2f}.lens{fill:#2b2d31;stroke:#000}
.scr{fill:#aab2ba;stroke:#4d565e}.ribf{fill:#e0a04a;stroke:#a5530c}
.dim{stroke:#0b5cad;stroke-width:1.6}.ext{stroke:#0b5cad;stroke-width:1;stroke-dasharray:3 4}.axis{stroke:#c0392b;stroke-width:1.3;stroke-dasharray:12 5 3 5}
.lead{fill:none;stroke:#6b7680;stroke-width:1.2}.dot{fill:#1c2733}.arrow{fill:none;stroke:#0b5cad;stroke-width:2.5}'''
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1380 1140"><style>{css}</style><rect width="1380" height="1140" fill="#fff"/>'
            f'<text class="h1" x="60" y="52">{t["title"]}</text><text class="t" x="60" y="80">{t["sub"]}</text>' + '\n'.join(o) + '</svg>\n')


if __name__ == '__main__':
    d = Path(__file__).parent / 'img'
    (d / 'plano_ojo_radar.svg').write_text(draw(T['es'], True), encoding='utf-8', newline='\n')
    (d / 'plan_radar_eye.svg').write_text(draw(T['en'], False), encoding='utf-8', newline='\n')
