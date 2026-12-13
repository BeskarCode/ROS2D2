# R2 servo hub

*En castellano: [README_es.md](README_es.md)*

Distribution board for the **16 dome servos** (MG90S or similar) with their **own 5-6 V
supply**. The signals still come from the BetterDuino, but the servos' current no longer goes
through it: when several start at once, the peak no longer pulls down the logic supply or resets
the boards. It is a passive board, with no firmware and nothing to configure.

![Assembled](renders/3d.png)

![Top](renders/top.png)

- 92.4 × 18.7 mm, 2 layers, 1 oz copper, 4 M3 holes in the corners.
- Meant to be ordered **factory assembled**, connectors included.
- On the back: the round Astromech Spain logo, **R2 Servo Hub v1** and **by NandoMadrid**
  ([`renders/bottom.png`](renders/bottom.png)).
- Schematic: [`renders/schematic.pdf`](renders/schematic.pdf).

## Connectors

| Connector | Pins | For |
|---|---|---|
| **S IN** (J1, 1×16 header, top) | S1 … S16, left to right | Only the **signal** wire of each BetterDuino servo output. No GND |
| **S1 … S16** (J2-J17, bottom) | top to bottom: **S · + · −** (− next to the edge) | One servo per column: orange at the top, red in the middle, brown at the bottom |
| **5-6V IN** (J18, terminal block) | **+** on the right, **−** on the left (it is marked) | The servos' supply. The wire entry faces the top edge |

**All the pins are aligned:** pin k of S IN is right above servo k, in the same column, and the
signal goes straight down. The servo you plug in under "S5" is driven by the wire you plug into
S IN above "S5".

## Wiring

1. **Power:** a 5-6 V supply **only for the servos**, separate from the one that powers the
   BetterDuino and the rest. If they share a supply, the peaks reach the logic again.
2. **Signals:** from each BetterDuino servo output, only the signal wire to its S IN pin. The +
   and − of those outputs are not connected.
3. **Common ground:** S IN has no GND, so the BetterDuino's ground and the board's must be joined
   for the signals to arrive. In the droid they already are if both supplies share the negative.
   If not, join the terminal block's **−** to a BetterDuino GND with a wire.
4. **Servos:** each in its column, with the brown wire towards the board's edge.

## Power and protections

- **Input:** 5 to 6 V. The MG90S takes up to 6 V, so do not go higher.
- **Current:** about 6 A continuous with all 16 servos moving and peaks of about 10 A at start.
  The supply must give at least those 6 A.
- **Power-up:** when the terminal block is connected the 4400 µF of reserve charge and there is a
  current peak that is not limited. Normal switching supplies handle it. A bench supply with a
  very low current limit may cut out.
- **Reverse polarity:** a P MOSFET (Q1) on the + blocks the input if the wires are swapped.
  Nothing breaks and the LED stays off.
- **Resettable fuse** (F1): holds 9 A and trips at 18 A. When it trips, it cuts the power for a
  few seconds and comes back by itself.
- **TVS** (D2) on the bus: absorbs the spikes the servos send back when they brake.
- **Reserve:** 2 × 2200 µF polymer (one at each end of the servo row) and four 10 µF ceramics.
- **Green "SERVO 6V" LED**: the servo bus has voltage.

## Ordering it

> **Not made or tested yet** (December 2026).

The files to make it (Gerber, BOM, placement and the board design) are not published in this repo.
The schematic ([`renders/schematic.pdf`](renders/schematic.pdf)) and the renders are here so you can
see how it is wired.
