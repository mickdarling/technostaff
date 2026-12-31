# Open crown: Machine shop, by quote

**Nothing on this sheet has been ordered.** Only for the [crown that stands still](README.md), in place of today's head. After the bench rig has passed stage 0.

- To order: **$220.00** for 2 lines. Shipping, duty and tax are not in these sums.
- Weight of the staff's own parts on this sheet: 237 g, without packing.
- Slowest line: 2-4 weeks.
- Ship to: ____________  Order number: ____________  Date: ____________
- Ask the shops that quote for wave 2. Send the [machining package](../../../manufacturing/cnc_rfq_package.md#the-crown-that-stands-still), the crown's [schedule](../../../manufacturing/crown_cnc_schedule.csv), the drawings named below and the part's file from [`cad/step`](../../../cad/step). **The cradle waits until the projector has been measured.**

## Parts of the staff

| # | Part ID | Description | Manufacturer | MPN / SKU | Vendor | Qty | Spares | Order | Unit $ | Extended $ | Wave | Lead time | Shipping notes | Substitute | Notes |
| ---: | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | --- |
| 1 | `crown_cradle` | Crown projector cradle, 6061-T6, to drawing | made to order | [crown_cradle.svg](../../../cad/drawings/crown_cradle.svg) | Machine shop, by quote | 1 | 0 | 1 | 150.00 ᵉ | 150.00 | 2 | 2-4 weeks | — | A US shop: two to three times the price | After the projector has been measured |
| 2 | `crown_deck` | Crown sensor deck, 6061-T6, to drawing | made to order | [crown_deck.svg](../../../cad/drawings/crown_deck.svg) | Machine shop, by quote | 1 | 0 | 1 | 70.00 ᵉ | 70.00 | 2 | 2-4 weeks | — | A US shop: two to three times the price | With the cradle, in one order |

ᵉ estimated, ᶜ converted from another currency, the rest seen on the seller's page on the date in the [CSV](machine-shop-by-quote.csv). **Check every price and stock before paying.** This page is generated from [`crown_bom.csv`](../../crown_bom.csv) by `python3 -m procurement --write`.
