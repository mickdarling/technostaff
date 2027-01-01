# Printed parts: what to send to a nylon printing service

**Fourteen different parts, sixteen pieces.** Eleven of them go to a service as MJF or SLS nylon. The filter holder is printed at home in black ASA. The shroud and the camera ring can go either way.

Every part, with its print position, inserts and reaming: [`print_parts_schedule.csv`](print_parts_schedule.csv). Files: [`cad/stl`](../cad/stl), in millimetres, closed bodies, already lying the way they print.

**Order the camera ring last.** Its socket has to fit the carbon tube, whose outside may be half a millimetre off.

## What to order

| | |
|---|---|
| Process | MJF PA12, or SLS PA12 |
| Finish | Bead blasted, dyed black |
| Tolerance to ask for | ±0.3 mm up to 100 mm, ±0.3% above ([JLC3DP](https://jlc3dp.com/help/article/212-3D-Printing-Design-Guideline), [Materialise](https://reseller.materialise.com/en/manufacturing/materials/pa-12-mjf/design-guidelines)) |
| Thinnest wall drawn | 2.4 mm, along the edges of the safety sled. Webs are 3 mm. Ask the service to point out anything thinner |
| Powder | Ask for full removal from the camera core and the battery sleds: both have deep pockets |
| Estimate | $110 for the set, one to two weeks |

**Glass- or carbon-filled nylon is not needed.** It is stiffer, but it is harder on taps and bearings. Carbon-filled nylon also conducts a little: keep it away from the cells.

## Printing at home instead

The drawings assume this. Material, infill and position are in the schedule, and nozzle settings are in [DRAWINGS.md](../docs/DRAWINGS.md#4-printing). The weights in the parts list are for home printing at the infill given. Solid nylon from a service comes to the same for the eleven parts, within 10 g. A nylon camera ring is about 30 g heavier than the ASA one, high up on the staff.

## Why the filter holder stays at home

It is a safety part: no light may leave it except through the glass. Dyed nylon is black only on its skin, and white where it is reamed. ASA is black all through. Print it solid, then hold a bright lamp inside it in a dark room. Any glow means print it again.

## Heat-set inserts

<!-- inserts -->
| Insert | Where | Count | Hole drawn, mm | Hole for this insert |
|---|---|---:|---:|---|
| M3 × 5.7, 4.6 over the knurl | Crown shroud, shroud to base | 4 | 4.0 | 4.0, or 4.2 if your printer runs small |
| The same | Camera ring, pan housing to ring | 4 | 4.0 | The same |
| The same | Yoke arms, two each | 4 | 4.0 | The same |
<!-- end -->

- [CNC Kitchen](https://www.cnckitchen.com/blog/are-our-heat-set-insert-datasheets-wrong) measured 4.0 mm as the best hole for this insert. Its tests were in PLA.
- Tapered inserts from McMaster need another hole. Do not mix them.
- Nylon needs a hotter iron than ASA. Try one on a scrap first, and pull it.
- Set each insert 0.2 mm below the surface.

## After printing

| Part | Do this |
|---|---|
| Pan housing | Ream or bore both bearing seats: 52 and 58, +0.05/0. As printed they are out by up to 0.3 |
| Yoke arm, bearing side | Ream the seat to 16 +0.03/0 |
| Mirror carrier | Ream the spigot hole to 8 H7. Check the cheeks: parallel within 0.2 |
| Camera ring | Open the socket to the tube's measured outside plus 0.3 |
| Sleds | Slide each through the shaft before anything is mounted. File the rims if they catch |
| Self-tapping holes | Drill 1.7 for M2, 2.1 for M2.5, 2.5 for M3 |

## The crown that stands still

An option. Seven other prints take the place of the shroud, the bearing cap, the pan housing, the mirror carrier, both yoke arms and the camera bracket. Six are plastic and one, the neck, is aluminium. The filter holder is still needed on the bench. Position, inserts and reaming: [`crown_print_schedule.csv`](crown_print_schedule.csv). What to order: [the crown's sheets](../procurement/orders/crown/README.md).

- **The neck is printed in metal,** because it has to take the projector's heat away ([why](../docs/UNIFIED_FIN_CROWN_THERMAL.md)). Choose 6061 and not AlSi10Mg if the shop has both: it conducts better. Threads are not printed. Tap sixteen M3 by hand, and bore the inside true.
- **Neck and hub carry the deck.** The hub is nylon and gives a little: [how much](../docs/OPEN_CROWN.md#2-what-a-fin-looks-like). If the deck shakes, have it machined.
- **The lid is a safety part,** like the filter holder: black ASA, solid, checked with a lamp.

## Not verified

- Nothing has been printed. Nylon warps on long flat parts: the 200 mm compute sled is the one to watch.
- The strength of a nylon thread under the bearing cap and the camera core.
- Whether a service's black dye leaves a film on the bearing seats.
