# Base de la batería

Una base atornillada al chasis del R2 en la que la batería (60 × 130 mm, tumbada) se deja caer y queda sujeta por las
propias paredes, sin tornillos para meterla o sacarla. Los cables salen por arriba. Misma idea que la base de la caja
de ROS2D2 (`../ros2_box_rack_v4`, `cradle.stl`).

![](img/battery_cradle.png)

## Piezas (en `stl/`, ya orientadas para imprimir, PLA+, sin soportes)

| Archivo | Qué es |
|---|---|
| `battery_cradle.stl` | La base: marco de 15 mm, pestaña de apoyo con el centro abierto, 2 muescas para el dedo, 4 resaltes con agujero pasante solo en los extremos (no sobresale por los lados largos) |
| `battery_cradle_test.stl` | Probeta: el contorno completo de la base, 5 mm de alto, para comprobar el ajuste antes |
| `battery_cradle_drill_template.stl` | Plantilla para marcar los 4 taladros en el chasis |

## Montaje

1. Imprime primero `battery_cradle_test.stl` y mete la batería en el anillo. Debe caer dentro sin forzar y sin bailar.
   Si va dura o floja, cambia `bat_gap` en `params.scad` (0,3 mm por lado) y vuelve a generar con
   `python -I hardware/battery_cradle/build.py`.
2. Pon `battery_cradle_drill_template.stl` sobre el chasis donde va la base y marca los 4 centros por sus agujeritos
   de 2 mm. Taladra el chasis para 4 insertos térmicos M3 (agujero de 4,0 mm, unos 6 de fondo) y mételos a ras.
3. Atornilla la base desde arriba con 4 tornillos M3 × 12 por los agujeros pasantes de los resaltes (7 mm de resalte +
   5 mm en el inserto; como mucho, chasis + 5 mm si el chasis es fino).
4. Deja caer la batería con los cables hacia arriba. Para sacarla, cógela por las muescas.

Medidas en `params.scad`; los tests (`python -m pytest hardware/battery_cradle/tests`) comprueban que la batería
entra sin tocar el marco, que los agujeros de los tornillos atraviesan y quedan solo en los extremos y que las muescas dejan pared debajo.
