# Wave 4: Machine shop, by quote

**Nothing on this sheet has been ordered.** Gen 2, optional. Not before Gen 1 works.

- To order: **$0.00** for 0 lines; optional: $750.00. Shipping, duty and tax are not in these sums.
- Slowest line: 6-10 weeks.
- Ship to: ____________  Order number: ____________  Date: ____________
- Ask three shops. Send the [machining package](../../../manufacturing/cnc_rfq_package.md), its schedules for the [shaft](../../../manufacturing/cnc_parts_schedule.csv) and the [crown](../../../manufacturing/crown_cnc_schedule.csv), the drawings named below and the part's file from [`cad/step`](../../../cad/step). **Check first which parts wait for a measurement**: the schedules' column *order* says so. The crown's cradle waits until the projector has been measured.

## Optional

| # | Part ID | Description | Manufacturer | MPN / SKU | Vendor | Qty | Spares | Order | Unit $ | Extended $ | Wave | Lead time | Shipping notes | Substitute | Notes |
| ---: | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | --- |
| 1 | `gen2_pan_stage` | Pan stage and slip ring for the heavier head | made to order | not designed | Machine shop, by quote | 1 | 0 | 1 | 450.00 ᵉ | 450.00 | 4 | 6-10 weeks | — | Not studied | OPTIONAL, FUTURE. Do not order before Gen 1 works and one of these projectors has passed the bench tests in HOLODECK_HIRES.md |
| 2 | `gen2_crown` | Crown shell, frame and air path | made to order | not designed | Machine shop, by quote | 1 | 0 | 1 | 300.00 ᵉ | 300.00 | 4 | 6-10 weeks | — | Not studied | OPTIONAL, FUTURE. Do not order before Gen 1 works and one of these projectors has passed the bench tests in HOLODECK_HIRES.md |

ᵉ estimated, ᶜ converted from another currency, the rest seen on the seller's page on the date in the [CSV](machine-shop-by-quote.csv). **Check every price and stock before paying.** This page is generated from [`master_bom.csv`](../../master_bom.csv) and [`crown_bom.csv`](../../crown_bom.csv) by `python3 -m procurement --write`.
