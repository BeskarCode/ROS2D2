# Soporte basculante para el RPLIDAR C1

*In English: [README.md](README.md)*

Los STL están también en Thingiverse: <https://www.thingiverse.com/thing:7442514> (todas las piezas de ROS2D2: [colección ROS2D2](https://www.thingiverse.com/Magodcito/collections/44491354/things)).

Un soporte para el RPLIDAR C1, colgado boca abajo del droide, con inclinación ajustable para nivelar
el barrido del lidar o apuntarlo un poco al suelo.

Dónde va en el R2 del autor: bajo el faldón, encima de la pata delantera.

<img src="../../media/lidar-position.jpg" alt="El lidar en R2: bajo el faldón, encima de la pata delantera" width="300">

![El soporte del lidar: las dos piezas, montado, y a +45° y -30°](renders/lidar_mount.png)

Dos piezas impresas:

| Fichero | Pieza | Impresión |
|---|---|---|
| `lidar-base.stl` | La base del lidar (los 4 agujeros M2.5 del C1, 43 x 43 mm) con dos orejas arriba, cada una con una ranura larga en arco | La placa sobre la cama, orejas arriba |
| `lidar-u.stl` | La U: su alma se atornilla al droide (2 x M3 avellanados, a 30 mm), sus alas, también ranuradas, van por fuera de las orejas. 72,6 mm de largo | El alma sobre la cama, ya orientada |
| `lidar-u-short.stl` | La misma U, 1 cm más corta (62,6 mm), para donde la larga no cabe (dentro de la falda) | El alma sobre la cama, ya orientada |
| `lidar-u-short-near.stl` | Del tamaño de la U corta (62,6 mm), con la ranura de las alas 1 cm más cerca del alma: el lidar queda 1 cm más cerca del droide | El alma sobre la cama, ya orientada |

Elige una de las U:

| U | Largo | Inclina hacia arriba | Inclina hacia abajo (el frente al suelo) |
|---|---|---|---|
| `lidar-u.stl` | 72,6 mm (se separa 25 mm de la base) | 45° y más | unos 27° |
| `lidar-u-short.stl` | 62,6 mm (se separa 15 mm de la base) | 45° y más | unos 14° |
| `lidar-u-short-near.stl` | 62,6 mm (se separa 5 mm de la base) | 45° y más | unos 12° atornillada; unos 8° en el colgador near (4° en los otros) |

Las ranuras (4,4 mm de ancho, para el M4) recorren 125° alrededor del eje, 75° de ellos hacia la U, así
que no son lo que limita la inclinación. Al bajar el frente, la parte de abajo del lidar (que va boca
abajo) se acerca al alma de la U y al droide; con la U corta toca antes. Para nivelar el lidar, o
apuntarlo un poco al suelo, vale cualquiera.

Un tornillo M4 con una tuerca de mariposa a cada lado pasa por la ranura de la oreja y la del ala:
afloja, pon el ángulo y aprieta.

## Montaje

1. Atornilla primero la U al droide (las cabezas de los M3 quedan dentro de la U; con la base puesta
   ya no llegas).
2. Atornilla el lidar debajo de la base, boca abajo.
3. Mete la base entre las alas y pon los dos tornillos M4 con sus mariposas.

Tornillería: 4 x M2.5 para el lidar, 2 x M3 avellanados para el droide, 2 x M4 x ~16 mm con tuercas de
mariposa.

## Colgarlo en vez de atornillarlo (opcional)

![El colgador: liso y con el seguro, la U entrando, colgada](renders/lidar_hanger.png)

Para quitar el lidar sin destornillador, atornilla un **colgador** al droide en el sitio de la U (los
mismos 2 x M3, a 30 mm) y deja caer la U dentro. La U y la base son las mismas piezas de arriba: la U
conserva sus agujeros M3, así que se puede seguir atornillando directamente al droide.

El colgador es una ranura abierta por arriba, del grosor del alma de la U más 0,15 mm por cada lado:
el alma baja por ella y se apoya en el fondo, y la parte de atrás, la pared delantera y los dos
extremos no la dejan moverse. Dos versiones, para probar cuál va mejor:

| Fichero | Colgador | Impresión |
|---|---|---|
| `lidar-hanger.stl` | Liso: la pared delantera tan alta como el alma, con dos agujeros de 8,5 mm delante de los tornillos M3 para el destornillador. La U se queda por su peso y sale tirando hacia arriba | Boca abajo (la parte de arriba sobre la cama), ya orientado; sin soportes |
| `lidar-hanger-near.stl`, `lidar-hanger-near-snap.stl` | Para `lidar-u-short-near.stl`: liso y con el seguro, con la pared delantera y la lengüeta de 1,5 mm (3 mm en los otros) para que el lidar, que queda más cerca, aún pueda bajar unos 8°; la lengüeta mide 20 mm de ancho (10) para un clic parecido. También valen para las otras U | Como los otros |
| `lidar-hanger-snap-soft.stl`, `-medium.stl`, `-hard.stl` | Con seguro: la pared delantera y los extremos de solo 14 mm (18 en el duro), así la U entra más fácil, con una hendidura en cada tornillo para que pasen las cabezas de los M3 y el destornillador, y una lengüeta que hace clic sobre el borde de arriba del alma al bajar la U. Para sacarla, empuja hacia delante el tirador de la lengüeta (7 mm) y levanta. Tres clics, para imprimir los tres y quedarte con el que vaya mejor con tu impresora y tu filamento (ver abajo) | Boca abajo, ya orientado, con soportes desde la cama bajo la pared delantera baja y los extremos |

| Clic | Lengüeta (`T_T`) | Diente sobre el alma (`HOOK_D`) |
|---|---|---|
| suave (soft) | 1,8 mm | 1,2 mm |
| medio (medium) | 2,4 mm | 1,6 mm |
| duro (hard) | 3,0 mm | 3,0 mm (pared delantera y extremos de 18 mm) |

1. Atornilla el colgador al droide (2 x M3 avellanados; en el liso, por los agujeros de su pared delantera; en los de seguro, por las hendiduras).
2. Pon el lidar en la base y la base en la U, como arriba.
3. Baja el alma de la U por la ranura (con seguro: hasta que haga clic).

No quita inclinación: el lidar toca el droide antes que el colgador, con cualquiera de las dos U.

## Cambiarlo

`lidar_mount.scad` (OpenSCAD) tiene todas las medidas arriba: alto de las orejas, ancho y ángulo de las
ranuras, la holgura entre oreja y ala, cuánto se separa la U del droide, la distancia entre los M3. Está
hecho sobre `baselidar.stl`, la base del lidar de la que partió.

```
openscad -o lidar-base.stl -D 'part="base"' lidar_mount.scad
openscad -o lidar-u.stl    -D 'part="u"'    lidar_mount.scad
openscad -o lidar-u-short.stl -D 'part="u"' -D 'STANDOFF=15' lidar_mount.scad
openscad -o lidar-u-short-near.stl -D 'part="u"' -D STANDOFF=5 -D SLOT_SHIFT=10 lidar_mount.scad
openscad -o lidar-hanger-near.stl -D 'part="hanger"' -D snap=false -D STANDOFF=5 -D SLOT_SHIFT=10 -D H_FRONT=1.5 lidar_mount.scad
openscad -o lidar-hanger-near-snap.stl -D 'part="hanger"' -D STANDOFF=5 -D SLOT_SHIFT=10 -D H_FRONT=1.5 -D T_T=1.5 -D T_W=20 lidar_mount.scad
openscad -o lidar-hanger.stl      -D 'part="hanger"' -D snap=false lidar_mount.scad
openscad -o lidar-hanger-snap-soft.stl   -D 'part="hanger"' -D T_T=1.8 -D HOOK_D=1.2 lidar_mount.scad
openscad -o lidar-hanger-snap-medium.stl -D 'part="hanger"' lidar_mount.scad
openscad -o lidar-hanger-snap-hard.stl   -D 'part="hanger"' -D T_T=3.0 -D HOOK_D=3.0 -D H_LIP=18 lidar_mount.scad
```

`part="mount"` saca las dos piezas montadas (sin lidar), y `part="assembly"` con un C1 aproximado y
`tilt=<grados>` para comprobar las holguras (`with_hanger=true` añade el colgador, `u_lift=<mm>` saca
la U de él). Las medidas del colgador (holgura, paredes, lengüeta, diente) están en el apartado
«hanger» del fichero; `tests/test_hanger.py` (pytest, necesita OpenSCAD) comprueba que la U entra sin
tocar, que el seguro la sujeta y que el lidar se inclina lo mismo que sin él.

Notas:

- `baselidar.stl` tiene 8 aristas no-manifold que el CGAL de OpenSCAD rechaza, así que la base se
  rehace desde su propio contorno (mismo tamaño y agujeros, su grosor de 1,55 mm); su cara de arriba
  solo variaba 0,06 mm.
- La U larga se separa 25 mm del borde trasero de la base para que el lidar (41,3 mm de alto, boca
  abajo) libre el alma de la U hasta casi -30°; la corta, 15 mm, cambia inclinación hacia abajo por
  1 cm menos.
- Un tornillo por lado significa que el ángulo lo aguantan solo las mariposas. Si los golpes del
  droide lo mueven, el siguiente paso es un segundo tornillo por lado como eje fijo.

La primera versión (ranuras de ±30°) se imprimió y se probó bajo la falda; esta, con las ranuras más
largas, está por imprimir. Falta probarla con R2 en marcha.
