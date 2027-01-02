# Ordering playbook

**Nothing has been ordered, and nothing should be until you decide to.** This page says what to buy, in what order, and when to stop.

**In short:** spend about $4,000 on wave 1, the bench rig and its laser safety gear. Test for a month. Only if the rig passes its gate, [issue #6](https://github.com/mickdarling/technostaff/issues/6), release waves 2 and 3, about $8,100 more. If it fails, you have lost wave 1, and you can sell the meter and the oscilloscope.

<!-- table: waves -->
| Wave | What | Parts of the staff, $ | Test gear, $ | Shipping, duty, tax, $ | Reserve, $ | **Budget, $** | Tools if you have none, $ | Optional, $ | Slowest line |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| [**1**](orders/README.md#wave-1-bench-rig-laser-safety-and-test-gear) | Bench rig, laser safety and test gear | 1,015 | 1,779 | 560 | 420 | **3,770** | 729 | 302 | 1-17 weeks |
| [**2**](orders/README.md#wave-2-mechanical-parts) | Mechanical parts | 2,924 | 147 | 610 | 610 | **4,290** | 250 | 441 | 3-6 weeks |
| [**3**](orders/README.md#wave-3-electronics-battery-dock-and-harness) | Electronics, battery, dock and harness | 2,654 | 35 | 540 | 540 | **3,770** | 137 | 458 | 1-9 weeks |
|  | **Together** | **6,593** | **1,961** | **1,710** | **1,570** | **11,830** | **1,116** | **1,201** |  |
<!-- end -->

Each number leads to the order sheets of that wave, one for each seller. *Shipping, duty, tax* is a guess of 20%: sales tax of about 8%, 20 to 40% duty on what comes from China, and about $10 a parcel. *Reserve* is 15% for wave 1 and 20% for the others, because most prices of made-to-order parts are estimates without a quote.

**This is twice what the earlier pages said.** They left out the laser meter and goggles, the circuit boards, real quotes for prints and plugs, anodising, glue and spares. The staff has not grown: the list has.

**Only want to see it on a wall first?** The [living-room demo](TIERS_SML.md) needs no staff: $807, a webcam and an afternoon.

## Before wave 1: two tests for $45

Do these first. They cost almost nothing, and either one can end the project.

1. **Is a wall with a window in it worth having?** Tests R16 and R17: any borrowed projector, a phone on a tripod, one evening.
2. **Would you carry it?** Test R18: a pipe filled to the staff's weight and balance, for an hour. Parts are on the [Home Depot sheet](orders/wave1/home-depot.md).

Send these questions on the same day. The answers take weeks and cost nothing.

| Ask | What | Why |
|---|---|---|
| Ultimems ([letter below](#a-letter-to-the-projectors-maker)) | FDA accession number for the HD309. Is the 35 °C limit for the air or for the metal? Beam width at the scanner. How fast the light goes out when the scan fails. Does the board show a picture by itself at power-on? | Without the first, customs may stop it. The second says how warm the room may be ([#24](https://github.com/mickdarling/technostaff/issues/24)). No order waits for it. The rest decides the safety case |
| A customs broker or the carrier | Which declaration on form 2877 fits | See [the projector's import](#the-projectors-import) |
| Global Test Equipment, Aumictech | A week's rent for a calibrated silicon meter, 5 mW or less, 7 mm or wider opening | Could save most of $997 |
| Arducam | Does the B0267 kit run on a Compute Module 5 with the CM5-NANO-B, two lanes, over HDMI adapters? | Nobody has reported it working. It is $309 |
| BesTech Power | Trip current and delay of LTN4S16A16A001 | It has to trip before the wires suffer |
| DragonPlate, Rock West | Sixteen slots in a 2 in tube, position within 0.2 mm | The scarcest service in the build |

### A letter to the projector's maker

Ready to send. Put your name under it. I found no e-mail address for Ultimems. [CB Insights](https://www.cbinsights.com/company/ultimems) lists an address and a telephone number in New Taipei City, which I have not checked. Or ask the shop that sells the module, Akizuki Denshi, to pass it on.

> **Subject: HD309D1-H1: temperature limit and laser questions before I buy one**
>
> Hello,
>
> I am building one portable projector for my own use, as a hobby, and would like to buy your HD309D1-H1, the version with the HDMI board. It will sit in a closed aluminium housing with cooling ribs and a small quiet fan. Before I order, could you help me with these questions?
>
> 1. **Temperature.** The manual of the HD309D1-C1, the only one I could find, gives an operating environment of 0 to 35 °C. Is that the air next to the module, or the module's own case? How warm may the case get, and where should I measure it?
> 2. **Air a little warmer than that.** In my housing I expect air of about 28 °C and a case of about 35 °C in a room at 22 °C, and each about 6 °C more in a room at 28 °C. Is that acceptable for two hours at a time? If not, what suffers first?
> 3. **Heat.** How much power does the module draw with a black picture, an average picture and a full white one?
> 4. **US import.** What is the FDA (CDRH) accession number of the HD309?
> 5. **Beam.** What are the beam's diameter at the scanning mirror and its divergence?
> 6. **Scan failure.** If the mirror stops or slows, how quickly do the lasers go dark?
> 7. **Power-on.** Does the HDMI board show a picture of its own before it receives a signal?
> 8. **Timing.** Is there a frame-sync output, and how much delay does the module add to the video?
> 9. **Optics.** Do you see any problem with a grey filter and a turning flat mirror in front of the module?
>
> The first and the fourth matter most to me. If you can only answer those now, that already helps.
>
> Thank you,

The neck need not wait for the answer, because [its fan](../docs/UNIFIED_FIN_CROWN_THERMAL.md#the-fan) is drawn now. What it changes:

- **If the limit is for the air:** nothing. The staff's program already dims by the air.
- **If it is for the case, and that may reach 45 °C:** the program may wait longer before it dims.
- **If the case has to stay below 35 °C:** a room at 22 °C is the warmest for a full picture, and the program has to dim earlier.

## Wave 1

**Release: when you decide to start.** Budget and slowest line are in the table above.

<!-- table: sheets 1 -->
| Seller | Lines | To order, $ | Tools and options, $ | Slowest line |
| --- | ---: | ---: | ---: | --- |
| [Thorlabs](orders/wave1/thorlabs.md) | 5 | 1,198.68 | 65.00 | 3-4 weeks |
| [Akizuki Denshi](orders/wave1/akizuki-denshi.md) | 2 | 301.44 | — | 2-4 weeks |
| [DigiKey](orders/wave1/digikey.md) | 9 | 226.97 | — | 1-17 weeks |
| [NoIR LaserShields](orders/wave1/noir-lasershields.md) | 1 | 181.50 | — | 1-2 weeks |
| [Edmund Optics](orders/wave1/edmund-optics.md) | 3 | 167.00 | 53.00 | 1-2 weeks |
| [Home Depot](orders/wave1/home-depot.md) | 4 | 155.00 | — | 1 day |
| [Amazon](orders/wave1/amazon.md) | 13 | 139.50 | 394.00 | 2-4 weeks |
| [Newark](orders/wave1/newark.md) | 1 | 83.52 | — | 1-2 weeks |
| [Waveshare](orders/wave1/waveshare.md) | 2 | 77.97 | — | 1-2 weeks |
| [MyHeatSinks](orders/wave1/myheatsinks.md) | 1 | 75.00 | — | 2-3 weeks |
| [iFlight](orders/wave1/iflight.md) | 2 | 65.89 | — | 1-3 weeks |
| [Laser Institute of America](orders/wave1/laser-institute-of-america.md) | 1 | 29.00 | — | 1-2 weeks |
| [eBay](orders/wave1/ebay.md) | 1 | 27.64 | — | 1-4 weeks |
| [Pololu](orders/wave1/pololu.md) | 1 | 22.95 | — | 1-2 weeks |
| [Adafruit](orders/wave1/adafruit.md) | 1 | 19.95 | — | 1-2 weeks |
| [TestEquity](orders/wave1/testequity.md) | 1 | 12.56 | — | 1 week |
| [CDW](orders/wave1/cdw.md) | 1 | 8.99 | — | 1 week |
| [Andover](orders/wave1/andover.md) | 1 | 0.00 | 140.00 | 1-2 weeks |
| [Printed at home](orders/wave1/printed-at-home.md) | 1 | 0.00 | — | 2 days |
| [Saelig](orders/wave1/saelig.md) | 1 | 0.00 | 379.00 | 1-2 weeks |
| **Sum** | **52** | **2,793.56** | **1,031.00** |  |
<!-- end -->

1. **First day:** the projector, the meter and the two panel switches. They take longest.
2. **Same week:** everything else on the sheets. Leave out *tools* you have or can borrow, and *optional* lines unless you want tests R13 and R14, which hold up nothing.
3. **The meter is a third of this wave.** Rent one if the answer comes in time, or buy the Coherent LaserCheck, $556 to $672. Do not use a hobby meter: their error is larger than the margin that is being checked.
4. **On arrival, before power:** measure the projector's locating holes, the filter's thickness, both switches' threads and the motors' bolt patterns. These numbers release parts of wave 2.

**Gate.** `python3 -m runtime bench-protocol` says that stage 1 is open. That needs every stage 0 test marked *yes*, measured on real hardware. The one that matters most: 1.00 mW or less through 7 mm with the filter in, at every distance.

**Stop if** the projector ever shows a standing beam (R7), if the filtered light is over the mark (R4), or if you would not hang the picture on your own wall (R17).

## Wave 2

**Release: after the gate, in this order.** The later lots depend on measurements.

| Step | Order | Waits for |
|---|---|---|
| a | [Tube with slotting](orders/wave2/dragonplate.md), [crown fins](orders/wave2/sendcutsend.md), trunnion pin, [dock base](orders/wave2/osh-cut.md), bearings, screws | The gate |
| a | [Mirror](orders/wave2/first-surface-mirror.md), 80 × 60 mm with two corners off | The gate, and the glass cutter's answer |
| b | Crown's cradle and deck, switch saddles | Measured projector and switches |
| c | [Crown's neck, in aluminium, and the nylon parts](orders/wave2/jlc3dp.md), in one order | A quote for the neck, two hours of warming up the projector on the bench, measured motors |
| c | Crown's lid, [printed at home](orders/wave2/printed-at-home.md) | The filter's measured thickness |
| d | Spine shoe, collars, ferrule, dock socket, [blades](orders/wave2/sendcutsend.md), then all of them to the anodiser | **Measured tube.** Two makers' tubes differ by more than the glue line |
| e | Epoxy, solder paste | Collars back from the anodiser. Both have a shelf life |

<!-- table: sheets 2 -->
| Seller | Lines | To order, $ | Tools and options, $ | Slowest line |
| --- | ---: | ---: | ---: | --- |
| [Machine shop, by quote](orders/wave2/machine-shop-by-quote.md) | 11 | 1,155.00 | 295.00 | 3-5 weeks |
| [DragonPlate](orders/wave2/dragonplate.md) | 3 | 653.26 | — | 3-6 weeks |
| [JLC3DP](orders/wave2/jlc3dp.md) | 12 | 369.86 | — | 2-3 weeks |
| [McMaster-Carr](orders/wave2/mcmaster-carr.md) | 28 | 198.00 | 38.00 | 1 week |
| [SendCutSend](orders/wave2/sendcutsend.md) | 5 | 135.00 | 38.00 | 1-2 weeks |
| [OSH Cut](orders/wave2/osh-cut.md) | 1 | 95.00 | — | 1-2 weeks |
| [Amazon](orders/wave2/amazon.md) | 15 | 85.00 | 259.00 | 1-2 weeks |
| [Ellsworth Adhesives](orders/wave2/ellsworth-adhesives.md) | 1 | 59.98 | — | 1 week |
| [DigiKey](orders/wave2/digikey.md) | 4 | 55.10 | — | 1-3 weeks |
| [Zoro](orders/wave2/zoro.md) | 5 | 52.92 | 31.79 | 1-2 weeks |
| [First Surface Mirror](orders/wave2/first-surface-mirror.md) | 1 | 45.00 | — | 1-3 weeks |
| [Thorlabs](orders/wave2/thorlabs.md) | 1 | 37.40 | — | 1-2 weeks |
| [TestEquity](orders/wave2/testequity.md) | 1 | 32.95 | — | 1-4 weeks |
| [Aircraft Spruce](orders/wave2/aircraft-spruce.md) | 2 | 20.50 | — | 1 week |
| [Target](orders/wave2/target.md) | 1 | 18.99 | — | 1 week |
| [Home Depot](orders/wave2/home-depot.md) | 1 | 12.00 | — | 1 day |
| [Rock West Composites](orders/wave2/rock-west-composites.md) | 1 | 11.99 | — | 1 week |
| [Prusa Research](orders/wave2/prusa-research.md) | 1 | 10.99 | — | 1-2 weeks |
| [CDW](orders/wave2/cdw.md) | 1 | 10.00 | — | 1 week |
| [US Plastic](orders/wave2/us-plastic.md) | 1 | 6.08 | — | 1-2 weeks |
| [Waveshare](orders/wave2/waveshare.md) | 1 | 5.78 | — | 1-2 weeks |
| [MW Components](orders/wave2/mw-components.md) | 1 | 0.00 | 24.00 | 1-2 weeks |
| [Printed at home](orders/wave2/printed-at-home.md) | 5 | 0.00 | 5.00 | 2 days |
| **Sum** | **103** | **3,070.80** | **690.79** |  |
<!-- end -->

Get three quotes for the machined parts. The estimates are for a shop in China; one in the US asks two to three times as much. The [machining package](../manufacturing/cnc_rfq_package.md) has everything they need, with a STEP file for every part. Look at one yourself before you send any.

### The head

The waves buy the [open crown](../docs/OPEN_CROWN.md), with its four fins and one turning mirror: Mick's choice of 2027-01-01. The closed head, which turns as a whole, is [on none of the sheets](orders/closed_head/README.md).

<!-- table: crown -->
|  | $ |
| --- | ---: |
| **Waves 1 to 3, with the open crown** | **8,553.65** |
| The crown's own 29 lines | −825.78 |
| [The closed head's](orders/closed_head/README.md), 15 lines | 574.92 |
| Waves 1 to 3, with the closed head that turns | 8,302.79 |
<!-- end -->

**The dearest part of it is a guess.** The neck is printed in aluminium, and nobody has quoted for it: $240 here. Upload its [STL file](../cad/stl/crown_neck.stl) to the shop first. A quote costs nothing. Shipping, duty and tax are not in this table.

## Wave 3

**Release: after the gate, together with wave 2.** Nothing here waits for metal, but see the boards.

<!-- table: sheets 3 -->
| Seller | Lines | To order, $ | Tools and options, $ | Slowest line |
| --- | ---: | ---: | ---: | --- |
| [JLCPCB](orders/wave3/jlcpcb.md) | 45 | 657.94 | — | 2-3 weeks |
| [RobotShop](orders/wave3/robotshop.md) | 1 | 309.12 | — | 2-6 weeks |
| [Pololu](orders/wave3/pololu.md) | 4 | 306.35 | — | 1-2 weeks |
| [Commonlands](orders/wave3/commonlands.md) | 1 | 236.00 | — | 1-2 weeks |
| [Amazon](orders/wave3/amazon.md) | 20 | 232.47 | 136.53 | 1-2 weeks |
| [PiShop.us](orders/wave3/pishop-us.md) | 2 | 193.95 | — | 1-9 weeks |
| [Waveshare](orders/wave3/waveshare.md) | 3 | 192.87 | — | 1-2 weeks |
| [PCBWay](orders/wave3/pcbway.md) | 1 | 120.00 | — | 2-3 weeks |
| [Battery Junction](orders/wave3/battery-junction.md) | 1 | 113.50 | — | 1-2 weeks |
| [DigiKey](orders/wave3/digikey.md) | 17 | 110.22 | — | 1-3 weeks |
| [Newark](orders/wave3/newark.md) | 3 | 110.18 | — | 1-4 weeks |
| [Home Depot](orders/wave3/home-depot.md) | 1 | 35.00 | — | 1 day |
| [BesTech Power](orders/wave3/bestech-power.md) | 1 | 30.00 | — | 2-3 weeks |
| [Jameco](orders/wave3/jameco.md) | 1 | 12.95 | — | 1-2 weeks |
| [CDW](orders/wave3/cdw.md) | 1 | 11.00 | — | 1 week |
| [Data Alliance](orders/wave3/data-alliance.md) | 1 | 10.00 | — | 1-2 weeks |
| [Adafruit](orders/wave3/adafruit.md) | 1 | 6.25 | — | 1-2 weeks |
| [IMR Batteries](orders/wave3/imr-batteries.md) | 1 | 1.49 | — | 1-2 weeks |
| [Akizuki Denshi](orders/wave3/akizuki-denshi.md) | 1 | 0.00 | 301.44 | 2-4 weeks |
| [Thorlabs](orders/wave3/thorlabs.md) | 1 | 0.00 | 157.02 | 1-2 weeks |
| **Sum** | **107** | **2,689.29** | **594.99** |  |
<!-- end -->

1. **First:** compute module, ring cameras, charger. They run out of stock. When this was checked, the compute module had.
2. **Boards last.** There are no Gerber files. Someone has to lay the boards out from the [specification](../hardware/electrical/pcb_spec.md), and **a second person who designs boards has to check them** before money is spent. Allow weeks for that.
3. **Cells after the protection board has arrived** and its trip current is known. Cells age on the shelf.
4. **The spare projector** is optional and worth it: one maker, one shop, and the whole head is built around it.

## Wave 4: Gen 2, optional

**Do not release.** It is here so that the price of the next step is known: about $5,470 for three 4K projectors and what they need, on top of a working Gen 1. Head and computer are not designed yet. The first $999 of it, one projector for bench tests, is the only part that makes sense before Gen 1 is finished. See [HOLODECK_HIRES.md](../docs/HOLODECK_HIRES.md).

<!-- table: sheets 4 -->
| Seller | Lines | To order, $ | Tools and options, $ | Slowest line |
| --- | ---: | ---: | ---: | --- |
| [Amazon](orders/wave4/amazon.md) | 1 | 0.00 | 350.00 | 1-2 weeks |
| [B&H](orders/wave4/b-h.md) | 1 | 0.00 | 2,997.00 | 1-2 weeks |
| [DigiKey](orders/wave4/digikey.md) | 1 | 0.00 | 100.00 | 1-2 weeks |
| [Machine shop, by quote](orders/wave4/machine-shop-by-quote.md) | 2 | 0.00 | 750.00 | 6-10 weeks |
| [Newegg](orders/wave4/newegg.md) | 2 | 0.00 | 1,272.00 | 1-2 weeks |
| **Sum** | **7** | **0.00** | **5,469.00** |  |
<!-- end -->

## When things arrive

| Week | What happens |
|---|---|
| 0 | Two free tests, questions sent, then wave 1 ordered |
| 2 to 5 | Bench parts arrive; the meter and the projector are last |
| 5 to 9 | Stage 0, four weekends. **Gate** |
| 9 | Waves 2a and 3 ordered. Board layout and its review begin |
| 11 to 13 | Tube, head base and projector measured. Lots 2b, 2c and 2d ordered |
| 15 to 18 | Collars back from the anodiser. Boards arrive, if the layout went well |
| 18 to 24 | Stages 1 to 4 of the [build manual](../docs/BUILD_AND_COMMISSIONING_MANUAL.md) |

These are sums of the sellers' lead times and guesses about weekends. No part of them has been tried.

**Slow lines:**

<!-- table: slow -->
| Wave | Part | Seller | Lead time | If it is too slow |
| ---: | --- | --- | --- | --- |
| 1 | Emergency stop, two normally closed contacts, 16 mm | DigiKey | 1-17 weeks | IDEC XA1E-BV3U02-R, $36 to $42 |
| 1 | Key switch, off, run, arm, 16 mm | DigiKey | 1-8 weeks | IDEC AS6M-3KT2PA, $34 to $38. Its key comes out in every position |
| 1 | Laser projector module with HDMI board, 720p, 34 lm | Akizuki Denshi | 2-4 weeks | HD309D1-C1 with a USB-C board, Akizuki 129535, about $323. No second maker |
| 1 | Buying service, postage and duty for the projector | Akizuki Denshi | 2-4 weeks | A friend in Japan |
| 1 | 21-bit magnetic encoder module, with magnet | eBay | 1-4 weeks | ams AS5047P adapter board, 14 bit, $19.40 at DigiKey: the safer buy |
| 1 | Flat ribbon, 20 ways, 0.5 mm, 800 mm, contacts on one side | Amazon | 2-4 weeks | Any 20-pin 0.5 mm type A ribbon of this length |
| 1 | Laser power meter, silicon, 500 pW to 5 mW, 9.5 mm opening | Thorlabs | 3-4 weeks | Coherent LaserCheck 1098293, $556 to $672, or rent: ask Global Test Equipment and Aumictech |
| 2 | Sixteen slots and ten holes in the carbon tube, to drawing | DragonPlate | 3-6 weeks | Rock West Composites, or by hand with a jig and a diamond burr |
| 2 | Thermal spine collar, 6061-T6, to drawing | Machine shop, by quote | 3-5 weeks | Local wire-cutting shop with 200 mm of travel |
| 2 | Trunnion pin, 6061-T6, to drawing | Machine shop, by quote | 2-4 weeks | Turn it on any small lathe |
| 2 | Switch saddle, 6061-T6, to drawing | Machine shop, by quote | 2-4 weeks | A US shop: two to three times the price |
| 2 | Spine heat shoe, 6061-T6, to drawing | Machine shop, by quote | 2-4 weeks | A US shop: two to three times the price |
| 2 | Ferrule, 6061-T6, to drawing | Machine shop, by quote | 2-4 weeks | A US shop: two to three times the price |
| 2 | Dock socket, 6061-T6, to drawing | Machine shop, by quote | 2-4 weeks | A US shop: two to three times the price |
| 2 | Solder paste, melts at 138 °C, for heat pipes and shoe | TestEquity | 1-4 weeks | Chip Quik SMDLTLFP (15 g syringe); Digi-Key |
| 2 | Short length of the same tube, slotted, to break and to soak | DragonPlate | 2-4 weeks | The 20 in left over from the long tube |
| 2 | Crown projector cradle, 6061-T6, to drawing | Machine shop, by quote | 2-4 weeks | A US shop: two to three times the price |
| 2 | Crown sensor deck, 6061-T6, to drawing | Machine shop, by quote | 2-4 weeks | A US shop: two to three times the price |
| 3 | Compute module 5, 8 GB, wireless, no storage | PiShop.us | 1-9 weeks | TME US or Newark, the same part |
| 3 | Four synchronised global-shutter cameras with hub board | RobotShop | 2-6 weeks | Arducam B0331, the same in colour |
| 3 | Charger, 16.8 V, 2 A | Newark | 1-4 weeks | Tenergy TLP3000, 1.5 A, $29.99 |
<!-- end -->

## Shipping and customs

Checked on 29 December 2026. This is not legal advice.

<!-- table: careful -->
| Wave | Part | Seller | What to mind |
| ---: | --- | --- | --- |
| 1 | Laser projector module with HDMI board, 720p, 34 lm | Akizuki Denshi | Laser product. Import needs FDA form 2877, and no declaration on it fits cleanly without the maker's accession number: ask the broker first. The shop does not ship to the US: use a buying service |
| 1 | Isopropyl alcohol, 99.9%, 1 litre | TestEquity | Flammable liquid: ground only, not by air |
| 3 | Infrared emitter, 850 nm | DigiKey | Infrared eye safety: 35% of the limit at 10 cm if stuck on. That is calculated. Measure it in step E19 |
| 3 | Lithium-ion cell 21700, 5 Ah | Battery Junction | LITHIUM CELLS, UN3480, 18 Wh each. Ground only. Not by air, not by ordinary post |
| 4 | Floor battery, 600 Wh | Amazon | LITHIUM BATTERY, UN3480, over 100 Wh: ground freight only |
<!-- end -->

### The projector's import

The module is a laser product, Class 3R by itself, made in Taiwan and sold by a shop in Japan that does not ship abroad.

- A buying service with an address in Japan forwards it. Some refuse lasers: ask first.
- [FDA form 2877](https://www.fda.gov/media/72236/download) has to be filed at entry. **No declaration on it clearly fits a working laser module bought by a private person** without the maker's accession number. A false declaration is an offence. Ask the broker, and ask FDA if the broker does not know.
- Duty on goods from Japan has been 12.5% since July 2026, and there is no longer a duty-free limit for small parcels. With the broker's fee that is about $30 to $55.
- It can be held or sent back. That is why it is ordered first and alone.

### Lithium cells

- Eight cells of 18 Wh: a dealer may ship them by ground as small cells, marked as forbidden on aircraft. Alaska, Hawaii and other countries may be impossible.
- Do not let them stand in a mailbox in summer or in frost.
- **The finished pack is not a tested battery.** It holds 144 Wh and has not been through UN 38.3. It cannot go by post, and carriers may refuse it on the ground as well. Carry it yourself, by car.
- In an aircraft, 101 to 160 Wh needs the airline's approval, in the cabin only. Whether an airline accepts a home-made pack inside a staff is unknown: ask before you book.
- Have a metal bin with dry sand outside the door before the first cell arrives.

### From China

Boards, nylon parts, motors, the accelerator and some cables. Duty was 20 to 40% when this was checked and has changed twice this year. DHL and FedEx collect it at the door, with a fee of about $17. Bundle orders: every parcel pays that fee.

### Long and heavy parcels

The tube is 1.83 m long, over the size that parcel services take without a surcharge. The dock's base is 7.6 kg of steel. Buy both near home.

## Checklist for every order

1. Price and stock checked today. The sheets are from December 2026, and lines marked ᵉ were never seen at that seller.
2. The manufacturer's number compared with the description, digit by digit.
3. Is it waiting for a measurement? See the notes on the sheet.
4. Spares included? They are already in the column *Order*.
5. Ground shipping for cells, alcohol and anything marked in the table above.
6. Order number and date written on the sheet.
7. On arrival: counted, measured, labelled with its part ID.

**What the spares cost:**

<!-- table: spares -->
| Spare | How many | $ |
| --- | ---: | ---: |
| Absorptive filter, OD 0.5, 25 mm, 2.0 mm thick | 1 | 51.50 |
| Safety relay, force-guided contacts, 2a2b, 5 V coil | 1 | 41.76 |
| Field-oriented motor driver, 3-phase | 1 | 38.75 |
| Trunnion pin, 6061-T6, to drawing | 1 | 35.00 |
| Step-down regulator, 5 V, 2.5 A, for the projector | 1 | 31.95 |
| Heat pipe, 6 x 600 mm, round, copper and water, sintered wick | 1 | 25.00 |
| Time-of-flight distance sensor, 8 x 8 zones, the other seven | 1 | 22.95 |
| Lithium-ion cell 21700, 5 Ah | 2 | 22.70 |
| Flat ribbon, 20 ways, 0.5 mm, 800 mm, contacts on one side | 2 | 18.00 |
| Crown fin, 304 stainless, .074 in sheet (1.88 mm), laser cut | 2 | 18.00 |
| Protection board, 4S, with balancing, 68 x 37 x 5 mm | 1 | 15.00 |
| 21-bit magnetic encoder module, with magnet | 1 | 13.82 |
| Safety controller board, STM32G431 | 1 | 12.78 |
| Crown fin for the cables, 304 stainless, .074 in sheet (1.88 mm), laser cut | 1 | 9.00 |
| Quiet 30 mm fan, 5 V, for the neck | 1 | 9.00 |
| Spine blade, 6061-T6, to drawing | 2 | 8.00 |
| Spring pin, 8.8 A, 3 mm of travel | 4 | 8.00 |
| OMNI-BLOK holder with 3 A very-fast Nano2 451 fuse | 3 | 7.50 |
| Step-down regulator, 5 V, 0.6 A, for the safety board | 1 | 6.95 |
| JST GH contact, 26 to 30 AWG | 91 | 5.46 |
| U.FL extension lead, 36 in | 1 | 5.00 |
| **All spares, with the small ones** |  | **502.09** |
<!-- end -->

## How this is kept right

[`master_bom.csv`](master_bom.csv) is the only list. Everything else here is made from it.

```
python3 -m procurement            checks it against the CAD, the wiring tables, docs/bom.csv and the sheets
python3 -m procurement --write    rebuilds the sheets, these tables, and prices and weights in docs/bom.csv
```

It proves that nothing is missing or ordered twice, that counts of screws, plugs, wire and board parts match the design, and that dollars and grams agree to the last digit. **It cannot prove that a price or a part number is right.** Only the seller's page can.
