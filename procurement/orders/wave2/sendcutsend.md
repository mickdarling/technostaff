# Wave 2: SendCutSend

**Nothing on this sheet has been ordered.** Mechanical parts. After the bench rig has passed stage 0.

- To order: **$135.00** for 3 lines; optional: $38.00. Shipping, duty and tax are not in these sums.
- Weight of the staff's own parts on this sheet: 682 g, without packing.
- Slowest line: 1-2 weeks.
- Ship to: ____________  Order number: ____________  Date: ____________
- Two orders, both in millimetres. **The crown's fins come first:** upload their DXF files, choose 304 stainless, .074 in, and no other service. The shop does [not countersink](https://sendcutsend.com/services/countersinking/) steel, and it does not sell [2.0 mm](https://sendcutsend.com/stainless-steel). At home: round both long edges, then countersink the two holes that the drawing names. **The spine's blades wait for the measured tube:** [`spine_blade.dxf`](../../../cad/dxf/spine_blade.dxf), bare, without their anodising. They then go to the anodiser with the collars, so that the black matches.

## Parts of the staff

| # | Part ID | Description | Manufacturer | MPN / SKU | Vendor | Qty | Spares | Order | Unit $ | Extended $ | Wave | Lead time | Shipping notes | Substitute | Notes |
| ---: | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | --- |
| 1 | `spine_blade` | Spine blade, 6061-T6, to drawing | made to order | [spine_blade.svg](../../../cad/drawings/spine_blade.svg) | SendCutSend | 16 | 2 | 18 | 4.00 ᵉ | 72.00 | 2 | 1-2 weeks | Order bare. They go to the anodiser with the collars | OSH Cut | Order with the collars, as one anodising lot |
| 2 | `crown_fin` | Crown fin, 304 stainless, .074 in sheet (1.88 mm), laser cut | made to order | [crown_fin.dxf](../../../cad/dxf/crown_fin.dxf) | SendCutSend | 3 | 2 | 5 | 9.00 ᵉ | 45.00 | 2 | 1-2 weeks | — | OSH Cut, or any shop with 2.0 mm 304 | Two are spare: these bend when the staff falls. The weight is for 2.0 mm |
| 3 | `crown_cable_fin` | Crown fin for the cables, 304 stainless, .074 in sheet (1.88 mm), laser cut | made to order | [crown_cable_fin.dxf](../../../cad/dxf/crown_cable_fin.dxf) | SendCutSend | 1 | 1 | 2 | 9.00 ᵉ | 18.00 | 2 | 1-2 weeks | — | OSH Cut, or any shop with 2.0 mm 304 | One is spare. In one order with the other fins |

## Optional

| # | Part ID | Description | Manufacturer | MPN / SKU | Vendor | Qty | Spares | Order | Unit $ | Extended $ | Wave | Lead time | Shipping notes | Substitute | Notes |
| ---: | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | --- |
| 4 | `tripod_strut` | Tripod: strut, 6061-T6 sheet 3 mm | made to order | [tripod_strut.stl](../../../cad/tripod/tripod_strut.stl) | SendCutSend | 6 | 0 | 6 | 4.00 ᵉ | 24.00 | 2 | 1-2 weeks | — | OSH Cut | G1 v1.3-H study. Do not order before a printed model has been tried by foot |
| 5 | `tripod_hook` | Tripod: hook of the catch, 304 stainless sheet 3 mm | made to order | [tripod_hook.stl](../../../cad/tripod/tripod_hook.stl) | SendCutSend | 2 | 0 | 2 | 7.00 ᵉ | 14.00 | 2 | 1-2 weeks | — | OSH Cut | G1 v1.3-H study. Do not order before a printed model has been tried by foot |

ᵉ estimated, ᶜ converted from another currency, the rest seen on the seller's page on the date in the [CSV](sendcutsend.csv). **Check every price and stock before paying.** This page is generated from [`master_bom.csv`](../../master_bom.csv) and [`crown_bom.csv`](../../crown_bom.csv) by `python3 -m procurement --write`.
