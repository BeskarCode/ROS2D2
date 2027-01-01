# Soportes de la cámara del dome

*In English: [README.md](README.md)*

Para la cámara OV5647 (Raspberry Pi Camera (B) Rev 2.0) y su placa Waveshare ESP32-P4-WIFI6. Son tres soportes:

| Base plana, orientable | Radar eye | Placa |
|---|---|---|
| ![Base plana](renders/flat_photo.png) | ![Radar eye](renders/eye_photo.png) | ![Placa](renders/board_photo.png) |

## Base plana

Se atornilla a cualquier superficie lisa con 2 tornillos M3. Aflojándolos, la cámara gira 30° a cada lado. Con los 2 tornillos de las orejas se inclina hasta 40° a cada lado, en saltos de 10°.

## Radar eye

Para una bola transparente de 10 cm de diámetro. El anillo va **pegado por dentro**, así que ningún tornillo atraviesa la bola. La cámara se atornilla por detrás a los 4 apoyos del anillo, por sus propios agujeros, y se puede desmontar cuando haga falta.

<p align="center"><img src="img/plano_ojo_radar.svg" alt="Cómo va la cámara dentro del radar eye" width="860"></p>

![Las piezas del radar eye](renders/eye_exploded.png)

1. Haz un agujero de **14,8 mm** en la bola, donde tiene que mirar la cámara.
2. Pon los 4 insertos M2 en los apoyos del anillo.
3. Pega el anillo por dentro, centrado con el agujero. Usa epoxi: el cianocrilato deja velo blanco en el plástico transparente. Deja los apoyos nivelados, dos arriba y dos abajo, para que la imagen quede derecha.
4. Enfoca la cámara y conecta el cable plano.
5. Atornilla la cámara a los apoyos con 4 tornillos M2 × 6. La lente queda a ras de la bola.

**Si tu objetivo es más largo** y asoma, pon separadores entre los apoyos y la cámara (los hay de 0,5, 1 y 2 mm) y tornillos igual de más largos: con 2 mm de separadores, M2 × 8.

El anillo está hecho para una bola con pared de 0,7 mm y un objetivo de 14 mm de ancho que sobresale 21 mm de la placa. Si lo tuyo es distinto, cambia `ball_d`, `ball_t`, `lens_d` y `lens_h` en `camera_mount.scad` y vuelve a generarlo.

## Placa

Entra por el lado del USB y baja hasta que hace clic, sin tornillos. Debajo hay sitio para los pines soldados. El soporte se fija con 2 tornillos M3 avellanados.

## Qué imprimir

Todas las piezas salen sin soportes, tal como vienen en el STL.

| STL | Soporte |
|---|---|
| `stl/flat_base.stl`, `stl/flat_cradle.stl` | Base plana |
| `stl/eye_ring.stl` | Radar eye |
| `stl/eye_spacers.stl` | Separadores del radar eye, solo si hacen falta |
| `stl/board_holder.stl` | Placa |

## Tornillos

| Soporte | Tornillos | Insertos |
|---|---|---|
| Base plana | 4 M2 × 6 (cámara), 2 M3 × 10 avellanados (orejas), 2 M3 para la superficie | 2 M3 × 5,7 |
| Radar eye | 4 M2 × 6 | 4 M2 × 4, de 3,2 a 3,5 mm de diámetro |
| Placa | 2 M3 avellanados | Ninguno |
