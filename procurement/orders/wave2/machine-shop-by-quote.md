# Wave 2: Machine shop, by quote

**Nothing on this sheet has been ordered.** Mechanical parts. After the bench rig has passed stage 0.

- To order: **$1,155.00** for 9 lines; optional: $295.00. Shipping, duty and tax are not in these sums.
- Weight of the staff's own parts on this sheet: 1,321 g, without packing.
- Slowest line: 3-5 weeks.
- Ship to: ____________  Order number: ____________  Date: ____________
- Ask three shops. Send the [machining package](../../../manufacturing/cnc_rfq_package.md), its schedules for the [shaft](../../../manufacturing/cnc_parts_schedule.csv) and the [crown](../../../manufacturing/crown_cnc_schedule.csv), the drawings named below and the part's file from [`cad/step`](../../../cad/step). **Check first which parts wait for a measurement**: the schedules' column *order* says so. The crown's cradle waits until the projector has been measured.

## Parts of the staff

| # | Part ID | Description | Manufacturer | MPN / SKU | Vendor | Qty | Spares | Order | Unit $ | Extended $ | Wave | Lead time | Shipping notes | Substitute | Notes |
| ---: | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | --- |
| 1 | `trunnion_pin` | Trunnion pin, 6061-T6, to drawing | made to order | [trunnion_pin.svg](../../../cad/drawings/trunnion_pin.svg) | Machine shop, by quote | 1 | 1 | 2 | 35.00 ᵉ | 70.00 | 2 | 2-4 weeks | — | Turn it on any small lathe | Order as soon as stage 0 has passed |
| 2 | `switch_saddle` | Switch saddle, 6061-T6, to drawing | made to order | [switch_saddle.svg](../../../cad/drawings/switch_saddle.svg) | Machine shop, by quote | 2 | 0 | 2 | 30.00 ᵉ | 60.00 | 2 | 2-4 weeks | — | A US shop: two to three times the price | Order after both switches have been measured |
| 3 | `spine_shoe` | Spine heat shoe, 6061-T6, to drawing | made to order | [spine_shoe.svg](../../../cad/drawings/spine_shoe.svg) | Machine shop, by quote | 1 | 0 | 1 | 75.00 ᵉ | 75.00 | 2 | 2-4 weeks | — | A US shop: two to three times the price | Order after the carbon tube has been measured |
| 4 | `thermal_spine_collar` | Thermal spine collar, 6061-T6, to drawing | made to order | [thermal_spine_collar.svg](../../../cad/drawings/thermal_spine_collar.svg) | Machine shop, by quote | 2 | 0 | 2 | 225.00 ᵉ | 450.00 | 2 | 3-5 weeks | — | Local wire-cutting shop with 200 mm of travel | Order after the carbon tube has been measured |
| 5 | `ferrule` | Ferrule, 6061-T6, to drawing | made to order | [ferrule.svg](../../../cad/drawings/ferrule.svg) | Machine shop, by quote | 1 | 0 | 1 | 70.00 ᵉ | 70.00 | 2 | 2-4 weeks | — | A US shop: two to three times the price | Order after the carbon tube has been measured |
| 6 | `dock_socket` | Dock socket, 6061-T6, to drawing | made to order | [dock_socket.svg](../../../cad/drawings/dock_socket.svg) | Machine shop, by quote | 1 | 0 | 1 | 110.00 ᵉ | 110.00 | 2 | 2-4 weeks | — | A US shop: two to three times the price | Order after the carbon tube has been measured |
| 7 | `finishing` | Hard anodising, one lot: collars, blades, shoe, saddles | service | Type III, 50 um, black, sealed | Machine shop, by quote | 1 | 0 | 1 | 100.00 ᵉ | 100.00 | 2 | 1-2 weeks | — | Any anodiser near you | One lot, so that the black matches. Mask as in the schedule |
| 8 | `crown_cradle` | Crown projector cradle, 6061-T6, to drawing | made to order | [crown_cradle.svg](../../../cad/drawings/crown_cradle.svg) | Machine shop, by quote | 1 | 0 | 1 | 150.00 ᵉ | 150.00 | 2 | 2-4 weeks | — | A US shop: two to three times the price | After the projector has been measured |
| 9 | `crown_deck` | Crown sensor deck, 6061-T6, to drawing | made to order | [crown_deck.svg](../../../cad/drawings/crown_deck.svg) | Machine shop, by quote | 1 | 0 | 1 | 70.00 ᵉ | 70.00 | 2 | 2-4 weeks | — | A US shop: two to three times the price | With the cradle, in one order |

## Optional

| # | Part ID | Description | Manufacturer | MPN / SKU | Vendor | Qty | Spares | Order | Unit $ | Extended $ | Wave | Lead time | Shipping notes | Substitute | Notes |
| ---: | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | --- |
| 10 | `tripod_collar` | Tripod: collar with the hinges, 6061-T6 | made to order | [tripod_collar.stl](../../../cad/tripod/tripod_collar.stl) | Machine shop, by quote | 1 | 0 | 1 | 160.00 ᵉ | 160.00 | 2 | 3-5 weeks | — | Print it in PA12-CF for the first model | G1 v1.3-H study. Do not order before a printed model has been tried by foot |
| 11 | `tripod_fork` | Tripod: fork at the inner end of a leg, 6061-T6 | made to order | [tripod_fork.stl](../../../cad/tripod/tripod_fork.stl) | Machine shop, by quote | 3 | 0 | 3 | 45.00 ᵉ | 135.00 | 2 | 3-5 weeks | — | Print it in PA12-CF for the first model | G1 v1.3-H study. Do not order before a printed model has been tried by foot |

ᵉ estimated, ᶜ converted from another currency, the rest seen on the seller's page on the date in the [CSV](machine-shop-by-quote.csv). **Check every price and stock before paying.** This page is generated from [`master_bom.csv`](../../master_bom.csv) and [`crown_bom.csv`](../../crown_bom.csv) by `python3 -m procurement --write`.
