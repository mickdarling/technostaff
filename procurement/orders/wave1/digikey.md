# Wave 1: DigiKey

**Nothing on this sheet has been ordered.** Bench rig, laser safety and test gear. Now.

- To order: **$226.97** for 9 lines. Shipping, duty and tax are not in these sums.
- Weight of the staff's own parts on this sheet: 94 g, without packing.
- Slowest line: 1-17 weeks.
- Ship to: ____________  Order number: ____________  Date: ____________
- The site takes the CSV beside this page: choose *MPN* and *Order units* as columns. Check every match.

## Parts of the staff

| # | Part ID | Description | Manufacturer | MPN / SKU | Vendor | Qty | Spares | Order | Unit $ | Extended $ | Wave | Lead time | Shipping notes | Substitute | Notes |
| ---: | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | --- |
| 1 | `motor_driver` | Field-oriented motor driver, 3-phase | STMicroelectronics | [B-G431B-ESC1](https://www.digikey.com/en/products/detail/stmicroelectronics/B-G431B-ESC1/10321670) | DigiKey | 2 | 1 | 3 | 38.75 | 116.25 | 1 | 1-2 weeks | — | Future Electronics or Avnet | Check stock first. The spare is for the first wiring mistake |
| 2 | `safety_mcu` | Safety controller board, STM32G431 | STMicroelectronics | [NUCLEO-G431KB / 497-19489-ND](https://www.digikey.com/en/products/detail/stmicroelectronics/NUCLEO-G431KB/10231583) | DigiKey | 1 | 1 | 2 | 12.78 | 25.56 | 1 | 1-2 weeks | — | Mouser 511-NUCLEO-G431KB, $12.77 | Change seven solder bridges before use |
| 3 | `stop_button` | Emergency stop, two normally closed contacts, 16 mm | DECA (sold as Mean Well) | [E1E19-F620RA-F41](https://www.digikey.com/en/products/detail/mean-well-usa-inc/E1E19-F620RA-F41/22534783) | DigiKey | 1 | 0 | 1 | 12.83 | 12.83 | 1 | 1-17 weeks | — | IDEC XA1E-BV3U02-R, $36 to $42 | Measure the thread before the saddles are ordered |
| 4 | `key_switch` | Key switch, off, run, arm, 16 mm | IDEC | [AS6M-3KT2PG](https://www.digikey.com/en/products/result?keywords=AS6M-3KT2PG) | DigiKey | 1 | 0 | 1 | 26.03 ᵉ | 26.03 | 1 | 1-8 weeks | — | IDEC AS6M-3KT2PA, $34 to $38. Its key comes out in every position | Check the contacts with a meter against the wiring table. Measure the thread |
| 5 | `photodiode` | Silicon photodiode, 7.5 mm2 | Vishay | [BPW34 / 751-1015-ND](https://www.digikey.com/en/products/detail/BPW34/751-1015-ND/1681149) | DigiKey | 2 | 2 | 4 | 1.23 | 4.92 | 1 | 1-2 weeks | — | Osram BPW34 at Mouser | — |
| 6 | `filter_switch` | Reflective light sensor, sees the edge of the filter | Vishay | [TCRT1000](https://www.vishay.com/en/product/83752/) | DigiKey | 1 | 1 | 2 | 1.10 ᵉ | 2.20 | 1 | 1-2 weeks | — | Vishay VCNT2020, smaller, for gaps under 1 mm | — |
| 7 | `reed_switch` | Reed switch, normally open, 10 to 15 AT, glass at most 10.5 x 2.1 mm | Standex-Meder | KSK-1A04 series | DigiKey | 2 | 2 | 4 | 2.00 ᵉ | 8.00 | 1 | 1-2 weeks | — | Any with bare leads, this size and 10 to 15 AT | Littelfuse's MITI-3V1, first choice until 2026-12-30, is no longer made. Try each with the magnet in hand |
| 8 | `thermistor` | Thermistor, 10 k, B 3977, for the battery | Vishay | [NTCLE100E3103JB0 / BC2301-ND](https://www.digikey.com/en/products/detail/vishay-beyschlag-draloric-bc-components/NTCLE100E3103JB0/769411) | DigiKey | 1 | 1 | 2 | 0.59 ᵉ | 1.18 | 1 | 1-2 weeks | — | LCSC C141588 | — |

## Test and safety gear

| # | Part ID | Description | Manufacturer | MPN / SKU | Vendor | Qty | Spares | Order | Unit $ | Extended $ | Wave | Lead time | Shipping notes | Substitute | Notes |
| ---: | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | --- |
| 9 | `bench_wiring` | Perfboard, wires, small transistors and resistors, 27 ohm 10 W resistor | any | assortment | DigiKey | 1 | 0 | 1 | 30.00 ᵉ | 30.00 | 1 | 1-2 weeks | — | A drawer of parts | The bench interlock, and the dummy load of stage 2 |

ᵉ estimated, ᶜ converted from another currency, the rest seen on the seller's page on the date in the [CSV](digikey.csv). **Check every price and stock before paying.** This page is generated from [`master_bom.csv`](../../master_bom.csv) and [`crown_bom.csv`](../../crown_bom.csv) by `python3 -m procurement --write`.
