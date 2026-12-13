# R2 servo hub

*In English: [README.md](README.md)*

Placa de reparto para los **16 servos del dome** (MG90S o similares) con su **propia
alimentación de 5-6 V**. Las señales siguen saliendo del BetterDuino, pero la corriente de los
servos ya no pasa por él: cuando arrancan varios a la vez, el pico ya no hunde la alimentación de
la lógica ni reinicia las placas. Es una placa pasiva, sin firmware ni nada que configurar.

![Montada](renders/3d.png)

![Arriba](renders/top.png)

- 92,4 × 18,7 mm, 2 capas, cobre de 1 oz, 4 agujeros M3 en las esquinas.
- Pensada para pedirla **montada de fábrica**, conectores incluidos.
- Detrás: el logo redondo de Astromech Spain, **R2 Servo Hub v1** y **by NandoMadrid**
  ([`renders/bottom.png`](renders/bottom.png)).
- Esquema: [`renders/schematic.pdf`](renders/schematic.pdf).

## Conectores

| Conector | Pines | Para |
|---|---|---|
| **S IN** (J1, tira 1×16, arriba) | S1 … S16, de izquierda a derecha | Solo el cable de **señal** de cada salida de servo del BetterDuino. No lleva GND |
| **S1 … S16** (J2-J17, abajo) | de arriba abajo: **S · + · −** (el − junto al borde) | Un servo en cada columna: naranja arriba, rojo en medio, marrón abajo |
| **5-6V IN** (J18, borna) | **+** a la derecha, **−** a la izquierda (está rotulado) | La fuente de los servos. La entrada del cable mira al borde de arriba |

**Todos los pines están alineados:** el pin k de S IN está justo encima del servo k, en la misma
columna, y la señal baja recta. El servo que conectas debajo de "S5" es el que manda el cable que
pinchas en S IN encima de "S5".

## Cableado

1. **Alimentación:** una fuente de 5-6 V **solo para los servos**, distinta de la que alimenta al
   BetterDuino y al resto. Si comparten fuente, los picos vuelven a llegar a la lógica.
2. **Señales:** de cada salida de servo del BetterDuino, solo el hilo de señal hasta su pin de
   S IN. El + y el − de esas salidas no se conectan.
3. **Masa común:** S IN no lleva GND, así que la masa del BetterDuino y la de la placa tienen que
   estar unidas para que las señales lleguen. En el droid ya lo están si las dos fuentes comparten
   el negativo. Si no, une con un cable el **−** de la borna con un GND del BetterDuino.
4. **Servos:** cada uno en su columna, con el marrón hacia el borde de la placa.

## Alimentación y protecciones

- **Entrada:** 5 a 6 V. El MG90S admite hasta 6 V, así que no subas de ahí.
- **Consumo:** unos 6 A continuos con los 16 servos moviéndose y picos de unos 10 A al arrancar.
  La fuente tiene que dar al menos esos 6 A.
- **Arranque:** al conectar la borna se cargan los 4400 µF de reserva y hay un pico de corriente
  que no se limita. Las fuentes conmutadas normales lo aguantan. Una de laboratorio con el límite
  de corriente muy bajo puede cortar.
- **Polaridad invertida:** un MOSFET P (Q1) en el + bloquea la entrada si los cables están al
  revés. No se rompe nada y el LED no se enciende.
- **Fusible rearmable** (F1): mantiene 9 A y corta a 18 A. Cuando dispara, quita la alimentación
  unos segundos y vuelve solo.
- **TVS** (D2) en el bus: absorbe los picos que devuelven los servos al frenar.
- **Reserva:** 2 × 2200 µF de polímero (uno a cada extremo de la fila de servos) y cuatro de 10 µF
  cerámicos.
- **LED verde "SERVO 6V"**: hay tensión en el bus de los servos.

## Pedirla

> **Todavía sin fabricar ni probar** (diciembre de 2026).

Los ficheros para fabricarla (Gerber, BOM, colocación y el diseño de la placa) no se publican en este
repositorio. El esquema ([`renders/schematic.pdf`](renders/schematic.pdf)) y los renders están aquí
para que veas cómo va conectada.
