# Open crown: JLC3DP

**Nothing on this sheet has been ordered.** Only for the [crown that stands still](README.md), in place of today's head. After the bench rig has passed stage 0.

- To order: **$307.00** for 6 lines. Shipping, duty and tax are not in these sums.
- Weight of the staff's own parts on this sheet: 680 g, without packing.
- Slowest line: 2-3 weeks.
- Ship to: ____________  Order number: ____________  Date: ____________
- Upload the STL files named below, with the parts of wave 2 that stay. **Choose the material for each: the neck is aluminium 6061, printed in metal, and the others are nylon.** Upload the neck first and look at its price, which is a guess here. What to ream, what to tap and which inserts go in: the crown's [print schedule](../../../manufacturing/crown_print_schedule.csv).

## Parts of the staff

| # | Part ID | Description | Manufacturer | MPN / SKU | Vendor | Qty | Spares | Order | Unit $ | Extended $ | Wave | Lead time | Shipping notes | Substitute | Notes |
| ---: | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | --- |
| 1 | `crown_neck` | Crown neck, aluminium 6061, printed in metal | made to order | [crown_neck.stl](../../../cad/stl/crown_neck.stl) | JLC3DP | 1 | 0 | 1 | 240.00 ᵉ | 240.00 | 2 | 2-3 weeks | Ships from China: duty of 20 to 40% may be added, see the playbook | Craftcloud, AlSi10Mg. Not nylon: it traps the projector's heat | A guess: the quote is free, ask for it first. 16 threads M3 and matt black paint, after printing |
| 2 | `crown_hub` | Crown hub, nylon PA12, MJF, dyed black | made to order | [crown_hub.stl](../../../cad/stl/crown_hub.stl) | JLC3DP | 1 | 0 | 1 | 38.00 ᵉ | 38.00 | 2 | 1-2 weeks | Ships from China: duty of 20 to 40% may be added, see the playbook | Craftcloud, or print it at home in PA12-CF | 8 inserts. After the motor's bolt circle has been measured |
| 3 | `crown_yoke` | Crown yoke, nylon PA12, MJF, dyed black | made to order | [crown_yoke.stl](../../../cad/stl/crown_yoke.stl) | JLC3DP | 1 | 0 | 1 | 12.00 ᵉ | 12.00 | 2 | 1-2 weeks | Ships from China: duty of 20 to 40% may be added, see the playbook | Craftcloud, or print it at home in PA12-CF | After the motor's bolt circle has been measured |
| 4 | `crown_tray` | Crown mirror tray, nylon PA12, MJF, dyed black | made to order | [crown_tray.stl](../../../cad/stl/crown_tray.stl) | JLC3DP | 1 | 0 | 1 | 8.00 ᵉ | 8.00 | 2 | 1-2 weeks | Ships from China: duty of 20 to 40% may be added, see the playbook | Craftcloud, or print it at home in PA12-CF | After the motor's bolt circle has been measured |
| 5 | `crown_shelf` | Crown camera shelf, nylon PA12, MJF, dyed black | made to order | [crown_shelf.stl](../../../cad/stl/crown_shelf.stl) | JLC3DP | 1 | 0 | 1 | 3.00 ᵉ | 3.00 | 2 | 1-2 weeks | Ships from China: duty of 20 to 40% may be added, see the playbook | Craftcloud, or print it at home in PA12-CF | Leave it out with the camera beside the projector |
| 6 | `crown_post` | Deck camera post, nylon PA12, MJF, dyed black | made to order | [crown_post.stl](../../../cad/stl/crown_post.stl) | JLC3DP | 2 | 0 | 2 | 3.00 ᵉ | 6.00 | 2 | 1-2 weeks | Ships from China: duty of 20 to 40% may be added, see the playbook | Craftcloud, or print it at home in PA12-CF | For 25 mm board cameras, which are not on this list |

ᵉ estimated, ᶜ converted from another currency, the rest seen on the seller's page on the date in the [CSV](jlc3dp.csv). **Check every price and stock before paying.** This page is generated from [`crown_bom.csv`](../../crown_bom.csv) by `python3 -m procurement --write`.
