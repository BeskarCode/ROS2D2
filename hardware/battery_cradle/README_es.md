# Base de la batería

Una base atornillada al chasis del R2 en la que la batería (60 × 130 mm, tumbada) se deja caer y queda sujeta por las
propias paredes, sin tornillos para meterla o sacarla. Los cables salen por arriba. Misma idea que la base de la caja
de ROS2D2 (`../ros2_box_rack_v4`, `cradle.stl`).

![](img/battery_cradle.png)

## Piezas (en `stl/`, ya orientadas para imprimir, PLA+, sin soportes)

| Archivo | Qué es |
|---|---|
| `battery_cradle.stl` | La base: marco de 15 mm, pestaña de apoyo con el centro abierto, 2 muescas para el dedo |
| `battery_cradle_test.stl` | Probeta: una esquina de la base, para comprobar el ajuste antes |
| `battery_cradle_drill_template.stl` | Plantilla para marcar los 4 taladros en el chasis |

## Montaje

1. Imprime primero `battery_cradle_test.stl` y prueba con la esquina de la batería. Debe entrar justa, sin forzar. Si
   va dura o floja, cambia `bat_gap` en `params.scad` (0,15 mm por lado) y vuelve a generar con
   `python -I hardware/battery_cradle/build.py`.
2. Pon `battery_cradle_drill_template.stl` sobre el chasis donde va la base, marca los 4 agujeros y taládralos a 3,4 mm.
3. Mete 4 insertos térmicos M3 (agujero de 4,0 mm, 6 de fondo) por la cara que apoya en el chasis, medio milímetro por
   debajo de esa cara (si sobresalen, la base cojea).
4. Atornilla la base desde abajo con 4 tornillos M3 de largo = grosor del chasis + 5 mm.
5. Deja caer la batería con los cables hacia arriba. Para sacarla, cógela por las muescas.

Medidas en `params.scad`; los tests (`python -m pytest hardware/battery_cradle/tests`) comprueban que la batería
entra sin tocar el marco, que los insertos quedan fuera y tapados y que las muescas dejan pared debajo.
