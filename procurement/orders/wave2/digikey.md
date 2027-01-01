# Wave 2: DigiKey

**Nothing on this sheet has been ordered.** Mechanical parts. After the bench rig has passed stage 0.

- To order: **$55.10** for 4 lines. Shipping, duty and tax are not in these sums.
- Weight of the staff's own parts on this sheet: 30 g, without packing.
- Slowest line: 1-3 weeks.
- Ship to: ____________  Order number: ____________  Date: ____________
- The site takes the CSV beside this page: choose *MPN* and *Order units* as columns. Check every match.

## Parts of the staff

| # | Part ID | Description | Manufacturer | MPN / SKU | Vendor | Qty | Spares | Order | Unit $ | Extended $ | Wave | Lead time | Shipping notes | Substitute | Notes |
| ---: | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | --- |
| 1 | `head_bracket` | Right-angle bracket, M3, for the head's circuit board | Ettinger | 14.86.353 | DigiKey | 2 | 1 | 3 | 1.50 ᵉ | 4.50 | 2 | 1-3 weeks | — | Bend one from 1 mm aluminium | Keystone 621 looks the same but is threaded 4-40 |
| 2 | `thermal_epoxy` | Heat-conducting epoxy, 6 ml, for the blades' feet | MG Chemicals | 8329TCM-6ML | DigiKey | 1 | 0 | 1 | 26.60 ᵉ | 26.60 | 2 | 1-2 weeks | Check hazmat surcharge | TestEquity, $24 to $26 | — |
| 3 | `crown_fan` | Quiet 30 mm fan, 5 V, for the neck | Sunon | [MF30100V3-1000U-A99](https://www.digikey.com/en/products/detail/sunon-fans/MF30100V3-1000U-A99/20195663) | DigiKey | 1 | 1 | 2 | 9.00 ᵉ | 18.00 | 2 | 1-2 weeks | If in stock: one seller calls it discontinued and says 32 weeks | Sunon MF30100V2-1000U-A99: the same holes, 21 dB(A) | One is spare, also for the one in the shaft |
| 4 | `ribbon_20_short` | Flat ribbon, 20 ways, 0.5 mm, 200 mm, contacts on one side | Würth Elektronik | 687620200002 | DigiKey | 1 | 1 | 2 | 3.00 ᵉ | 6.00 | 2 | 1-2 weeks | — | Any 20-pin 0.5 mm type A ribbon of 160 to 250 mm | Laser and safety, from the camera collar to the head board above it. Ribbon W, up the fin, is one of the three that wave 1 brings |

ᵉ estimated, ᶜ converted from another currency, the rest seen on the seller's page on the date in the [CSV](digikey.csv). **Check every price and stock before paying.** This page is generated from [`master_bom.csv`](../../master_bom.csv) and [`crown_bom.csv`](../../crown_bom.csv) by `python3 -m procurement --write`.
