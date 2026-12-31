# Wave 3: JLCPCB

**Nothing on this sheet has been ordered.** Electronics, battery, dock and harness. After the bench rig has passed stage 0.

- To order: **$587.28** for 42 lines. Shipping, duty and tax are not in these sums.
- Weight of the staff's own parts on this sheet: 295 g, without packing.
- Slowest line: 2-3 weeks.
- Ship to: ____________  Order number: ____________  Date: ____________
- **Cannot be ordered yet: the Gerber files do not exist.** Someone has to draw the boards from the [board specification](../../../hardware/electrical/pcb_spec.md), and someone else has to check them. The small parts below are fitted by the board maker from its own stock. Numbers starting with C are those of LCSC, its supplier, and so are the prices.

## Parts of the staff

| # | Part ID | Description | Manufacturer | MPN / SKU | Vendor | Qty | Spares | Order | Unit $ | Extended $ | Wave | Lead time | Shipping notes | Substitute | Notes |
| ---: | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | --- |
| 1 | `pcb_interlock` | Interlock and distribution board, 39 x 100, 4 layers | made to order | [pcb_spec.md](../../../hardware/electrical/pcb_spec.md) | JLCPCB | 1 | 4 | 1 × 5 | 110.00 ᵉ | 110.00 | 3 | 2-3 weeks | Ships from China: duty of 20 to 40% may be added, see the playbook | PCBWay | Bare boards in fives, two of them fitted with parts. Needs Gerber files, which do not exist yet |
| 2 | `pcb_head` | Head interface board, 34 x 40, 2 layers | made to order | [pcb_spec.md](../../../hardware/electrical/pcb_spec.md) | JLCPCB | 1 | 4 | 1 × 5 | 75.00 ᵉ | 75.00 | 3 | 2-3 weeks | Ships from China: duty of 20 to 40% may be added, see the playbook | PCBWay | Bare boards in fives, two of them fitted with parts. Needs Gerber files, which do not exist yet |
| 3 | `pcb_ring` | Ring interface board, 52 x 40, 4 layers | made to order | [pcb_spec.md](../../../hardware/electrical/pcb_spec.md) | JLCPCB | 1 | 4 | 1 × 5 | 110.00 ᵉ | 110.00 | 3 | 2-3 weeks | Ships from China: duty of 20 to 40% may be added, see the playbook | PCBWay | Bare boards in fives, two of them fitted with parts. Needs Gerber files, which do not exist yet |
| 4 | `pcb_dock` | Dock control board, 32 x 45, 2 layers | made to order | [pcb_spec.md](../../../hardware/electrical/pcb_spec.md) | JLCPCB | 1 | 4 | 1 × 5 | 60.00 ᵉ | 60.00 | 3 | 2-3 weeks | Ships from China: duty of 20 to 40% may be added, see the playbook | PCBWay | Bare boards in fives, two of them fitted with parts. Needs Gerber files, which do not exist yet |
| 5 | `board_assembly` | Fees for fitting parts: set-up, stencils, unusual parts | service | [assembly, one side](https://jlcpcb.com/) | JLCPCB | 1 | 0 | 1 | 150.00 ᵉ | 150.00 | 3 | 2-3 weeks | — | PCBWay | — |
| 6 | `tvs_pack` | 17 V standoff 3 kW TVS, SMC | Littelfuse | SMDJ17A | JLCPCB | 1 | 1 | 2 | 0.90 ᵉ | 1.80 | 3 | 2-3 weeks | — | Taiwan Semiconductor SMDJ17A, JLCPCB C3718113. Bourns SMDJ17A | Not the 600 W size: that one lets a spike through to parts that break at 26 V |
| 7 | `tvs_batt` | 18 V standoff 600 W TVS, SMB | Littelfuse | [SMBJ18A / C151256](https://www.lcsc.com/product-image/C151256.html) | JLCPCB | 3 | 3 | 6 | 0.11 | 0.66 | 3 | 2-3 weeks | — | Bourns SMBJ18A, DigiKey | — |
| 8 | `tvs_5v` | 5 V standoff 400 W TVS, SMA | Littelfuse | [SMAJ5.0A / C83329](https://www.lcsc.com/product-image/C83329.html) | JLCPCB | 1 | 1 | 2 | 0.10 ᵉ | 0.20 | 3 | 2-3 weeks | — | Bourns SMAJ5.0A, DigiKey | — |
| 9 | `tvs_coil` | Clamp diode, 12 V, works both ways, SMA | Littelfuse | SMAJ12CA | JLCPCB | 1 | 1 | 2 | 0.10 ᵉ | 0.20 | 3 | 2-3 weeks | — | Any part with the same case and ratings. The one-way SMAJ12A shorts the relay coil | — |
| 10 | `pfet_power` | 40 V P-channel MOSFET SO-8, 15 mOhm at 10 V | Alpha & Omega | [AO4485 / C51499](https://www.lcsc.com/product-detail/C51499.html) | JLCPCB | 3 | 3 | 6 | 0.25 | 1.50 | 3 | 2-3 weeks | — | Vishay SI4401DDY-T1-GE3, DigiKey, $1.34: same pins | — |
| 11 | `nfet_small` | 30 V logic-level N-FET SOT-23 | Alpha & Omega | [AO3400A / C20917](https://www.lcsc.com/product-detail/C20917.html) | JLCPCB | 3 | 3 | 6 | 0.08 | 0.48 | 3 | 2-3 weeks | — | The same part at DigiKey | — |
| 12 | `nfet_40v` | 40 V N-channel MOSFET for the ideal diode, 5x6 SON | Texas Instruments | [CSD18511Q5A / C701747](https://www.lcsc.com/product-detail/C701747.html) | JLCPCB | 1 | 1 | 2 | 0.65 | 1.30 | 3 | 2-3 weeks | — | TI CSD18510Q5B (40 V, under 1 mOhm), DigiKey | — |
| 13 | `ideal_diode` | Ideal diode controller SOT-23-6 | Texas Instruments | [LM74700QDBVRQ1 / C2941042](https://www.lcsc.com/product-detail/C2941042.html) | JLCPCB | 1 | 1 | 2 | 0.80 | 1.60 | 3 | 2-3 weeks | — | Same part at DigiKey | — |
| 14 | `zener_15` | Zener diode, 15 V, SOD-123 | Diodes Inc | BZT52C15-7-F | JLCPCB | 3 | 3 | 6 | 0.05 ᵉ | 0.30 | 3 | 2-3 weeks | — | Any part with the same case and ratings | — |
| 15 | `zener_3v3` | Zener diode, 3.3 V, SOD-123 | Diodes Inc | BZT52C3V3-7-F | JLCPCB | 1 | 1 | 2 | 0.05 ᵉ | 0.10 | 3 | 2-3 weeks | — | Any part with the same case and ratings | — |
| 16 | `bat54c` | Schottky pair, common cathode, SOT-23 | Nexperia | BAT54C,215 | JLCPCB | 1 | 1 | 2 | 0.05 ᵉ | 0.10 | 3 | 2-3 weeks | — | Any part with the same case and ratings | — |
| 17 | `bat54s` | Dual series Schottky SOT-23 | Nexperia | [BAT54S,215 / C47546](https://www.lcsc.com/product-detail/C47546.html) | JLCPCB | 2 | 2 | 4 | 0.05 | 0.20 | 3 | 2-3 weeks | — | Same part at DigiKey, about $0.13 | — |
| 18 | `schottky_40` | Schottky diode, 40 V, 1 A, SMA | onsemi | SS14 | JLCPCB | 2 | 2 | 4 | 0.08 ᵉ | 0.32 | 3 | 2-3 weeks | — | Any part with the same case and ratings | — |
| 19 | `shunt_5m` | 5 mOhm 1% 1 W 2512 shunt | Vishay Dale | [WSL25125L000FEA / C844900](https://www.lcsc.com/product-image/C844900.html) | JLCPCB | 1 | 1 | 2 | 0.50 ᵉ | 1.00 | 3 | 2-3 weeks | — | Another 5 mOhm 1% 2512 metal-strip part (Bourns or Yageo), DigiKey; suffix to be chosen | — |
| 20 | `shunt_20m` | Current shunt, 20 milliohm, 1 W, 2512 | Vishay Dale | WSL2512R0200FEA | JLCPCB | 1 | 1 | 2 | 0.50 ᵉ | 1.00 | 3 | 2-3 weeks | — | Any part with the same case and ratings | — |
| 21 | `smd_fuse_5a` | OMNI-BLOK holder with 5 A very-fast Nano2 451 fuse | Littelfuse | [0154005.DR / C206916](https://www.lcsc.com/product-detail/C206916.html) | JLCPCB | 1 | 1 | 2 | 1.90 | 3.80 | 3 | 2-3 weeks | — | RS US 70519370, $3.00 (seen) | — |
| 22 | `smd_fuse_3a` | OMNI-BLOK holder with 3 A very-fast Nano2 451 fuse | Littelfuse | [0154003.DR](https://www.digikey.com/en/products/result?keywords=0154003.DR) | JLCPCB | 3 | 3 | 6 | 2.50 ᵉ | 15.00 | 3 | 2-3 weeks | — | 0451003.MRL in a separate 154-series block | — |
| 23 | `smd_fuse_1a` | Fuse with holder, 1 A, surface mount | Littelfuse | 0154001.DR | JLCPCB | 1 | 1 | 2 | 2.50 ᵉ | 5.00 | 3 | 2-3 weeks | — | Any part with the same case and ratings | — |
| 24 | `load_switch` | High-side switch, 40 V, 80 mOhm, HTSSOP-14 | Texas Instruments | [TPS27S100APWPR / C2879389](https://www.lcsc.com/product-detail/C2879389.html) | JLCPCB | 1 | 1 | 2 | 2.20 | 4.40 | 3 | 2-3 weeks | — | Same part at Mouser or DigiKey, about $2.11 | Only 29 in stock at LCSC when checked. Version A only: version B has other pins. Not the TPS22810: that one breaks at 20 V |
| 25 | `and_gate` | Single 3-input AND gate SOT-23-6 | Texas Instruments | [SN74LVC1G11DBVR / C22046](https://www.lcsc.com/product-detail/C22046.html) | JLCPCB | 1 | 1 | 2 | 0.14 | 0.28 | 3 | 2-3 weeks | — | Nexperia 74LVC1G11GV,125, DigiKey (not checked) | — |
| 26 | `motion` | 6-axis accelerometer and gyroscope, LGA-14 | STMicroelectronics | [LSM6DSOXTR / C481766](https://www.lcsc.com/product-detail/C481766.html) | JLCPCB | 1 | 1 | 2 | 2.69 ᵉ | 5.38 | 3 | 2-3 weeks | — | The same part at DigiKey | The page shows no price to a program; from a search result |
| 27 | `power_monitor` | Three-channel power monitor | Texas Instruments | INA3221AIRGVR / C181255 | JLCPCB | 1 | 1 | 2 | 1.20 ᵉ | 2.40 | 3 | 2-3 weeks | — | Any part with the same case and ratings | — |
| 28 | `comparator` | Dual push-pull 40 ns comparator, SOIC-8 | Texas Instruments | [TLV3202AIDR / C129325](https://www.lcsc.com/product-detail/C129325.html) | JLCPCB | 1 | 1 | 2 | 0.91 | 1.82 | 3 | 2-3 weeks | — | Same part at DigiKey | — |
| 29 | `window_comparator` | Dual comparator, open collector | Texas Instruments | LM393DR | JLCPCB | 1 | 1 | 2 | 0.12 ᵉ | 0.24 | 3 | 2-3 weeks | — | Any part with the same case and ratings | — |
| 30 | `ldo_5v` | Linear regulator, 5 V, 100 mA | Texas Instruments | UA78L05ACPK | JLCPCB | 1 | 1 | 2 | 0.20 ᵉ | 0.40 | 3 | 2-3 weeks | — | Any part with the same case and ratings | — |
| 31 | `i2c_mux` | 8-channel I2C switch TSSOP-24 | Texas Instruments | [TCA9548APWR / C130026](https://www.lcsc.com/product-detail/C130026.html) | JLCPCB | 1 | 1 | 2 | 0.43 | 0.86 | 3 | 2-3 weeks | — | Same part at DigiKey | — |
| 32 | `ir_driver` | Buck LED driver with PWM/CTRL pin, TSOT-25 | Diodes Inc | [AL8860WT-7 / C125330](https://www.lcsc.com/product-detail/C125330.html) | JLCPCB | 1 | 1 | 2 | 0.25 | 0.50 | 3 | 2-3 weeks | — | Diodes AL8861WT-7 (C581338) | — |
| 33 | `inductor_33u` | Inductor, 33 uH, 1.5 A, 6 mm | Bourns | SRN6045TA-330M | JLCPCB | 1 | 1 | 2 | 0.45 ᵉ | 0.90 | 3 | 2-3 weeks | — | Any part with the same case and ratings | — |
| 34 | `esd_4` | 4-channel ESD array for 3.3 V signals | Texas Instruments | [TPD4E05U06DQAR / C138714](https://www.lcsc.com/product-image/C138714.html) | JLCPCB | 2 | 2 | 4 | 0.07 | 0.28 | 3 | 2-3 weeks | — | TI TPD4E1U06DBVR (SOT-23-6, easier to rework), DigiKey | — |
| 35 | `esd_usb` | USB 2.0 ESD array SOT-23-6 | STMicroelectronics | [USBLC6-2SC6 / C7519](https://www.lcsc.com/product-image/C7519.html) | JLCPCB | 2 | 2 | 4 | 0.13 | 0.52 | 3 | 2-3 weeks | — | Same part at DigiKey | — |
| 36 | `ntc_smd` | Thermistor, 10 k, 0603 | Murata | NCP18XH103F03RB | JLCPCB | 1 | 1 | 2 | 0.10 ᵉ | 0.20 | 3 | 2-3 weeks | — | Any part with the same case and ratings | — |
| 37 | `led_smd` | LED, green, 0603 | any | 0603 green | JLCPCB | 2 | 2 | 4 | 0.02 ᵉ | 0.08 | 3 | 2-3 weeks | — | Any part with the same case and ratings | — |
| 38 | `smd_passives` | Resistors and capacitors, 0603 to 1210, values in pcb_bom.csv | any | see pcb_bom.csv | JLCPCB | 81 | 81 | 162 | 0.03 ᵉ | 4.86 | 3 | 2-3 weeks | — | Any part with the same case and ratings | — |
| 39 | `ffc20_zif` | Ribbon socket, 20 ways, 0.5 mm, bottom contacts | Hirose | FH12-20S-0.5SH(55) | JLCPCB | 4 | 4 | 8 | 0.60 ᵉ | 4.80 | 3 | 2-3 weeks | — | Any part with the same case and ratings | — |
| 40 | `gh_hdr_4` | Socket, JST GH, 4 ways, side entry | JST | SM04B-GHS-TB(LF)(SN) | JLCPCB | 23 | 23 | 46 | 0.30 ᵉ | 13.80 | 3 | 2-3 weeks | — | DigiKey | — |
| 41 | `gh_hdr_6` | Socket, JST GH, 6 ways, side entry | JST | SM06B-GHS-TB(LF)(SN) | JLCPCB | 2 | 2 | 4 | 0.45 ᵉ | 1.80 | 3 | 2-3 weeks | — | LCSC (JST) | — |
| 42 | `gh_hdr_10` | Socket, JST GH, 10 ways, side entry | JST | SM10B-GHS-TB(LF)(SN) | JLCPCB | 3 | 3 | 6 | 0.70 ᵉ | 4.20 | 3 | 2-3 weeks | — | DigiKey BM10B-GHS-TBT | — |

ᵉ estimated, ᶜ converted from another currency, the rest seen on the seller's page on the date in the [CSV](jlcpcb.csv). **Check every price and stock before paying.** This page is generated from [`master_bom.csv`](../../master_bom.csv) by `python3 -m procurement --write`.
