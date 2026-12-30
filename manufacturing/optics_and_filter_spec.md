# Optics: the filter that makes the light safe, the mirror and the window

**The OD 0.5 filter is the most important part of the staff.** Without it the projector is Class 3R by the scanned-beam rules. With it the picture is Class 2 *by calculation*. Nobody has measured either. Until someone has, with a calibrated power meter, nobody stands in the light.

The reasons and the sums are in [ARCHITECTURE.md, section 3](../docs/ARCHITECTURE.md#3-eye-safety). This page says what to buy, how to fit it and how to prove it.

## 1. What to buy

| Part | Specification | First choice | Second source |
|---|---|---|---|
| Filter, two | OD 0.5 at 450 to 640 nm, absorptive glass, 25 mm across, 2.0 mm thick, both faces polished | [Edmund 48-089](https://www.edmundoptics.com/p/05-od-25mm-dia-absorptive-nd-filter/8290/), about $52 | [Thorlabs NE05B](https://www.thorlabs.com/item/NE05B), $44. Check its thickness |
| Tilt mirror | First surface, enhanced aluminium, 95% or more at 45°, 75 × 75 × 3 mm, 4 to 6 waves | [Edmund 48-452](https://www.edmundoptics.com/p/75-x-75mm-enhanced-aluminum-4-6lambda-mirror/8698/), about $55 | A dielectric mirror of the same size, cut to order |
| Window | Anti-reflection picture glass, under 1% reflected, 2.0 mm, cut to 95 × 186 mm, edges seamed | [UltraVue UV70](https://www.framedestination.com/prod/sh/ultravue-uv70-picture-frame-glass.html), 8 × 10 in, about $25 | Any anti-reflection picture glass, from a framer |
| Black flock | Self-adhesive, for the inside of the head | Thorlabs BFP1, about $37 | Edmund 54-585 |

**Why absorptive and not reflective.** A reflective filter sends two thirds of the laser back at the scanner, or into the room.

**Why fixed, and only one.** Two thin filters can lose one of the pair and still give a picture. One filter missing changes the picture's brightness three times, which the photodiodes see.

**Not in the first order:** the hot mirror for an eye-tracking camera that looks along the beam. See [section 6](#6-hot-mirror-later).

## 2. How dark it has to be

Exposure divided by the Class 2 limit, at the worst distance. Under 1 is inside the class. The width of the projector's beam is not published, so three are shown.

<!-- table: strengths -->
| Filter | Lets through | Lumens left | 0.6 mm beam | 0.8 mm beam | 1.0 mm beam | Verdict |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| none | 100% | 34.0 | 2.36 | 1.77 | 1.39 | Fails |
| OD 0.3 | 50% | 17.0 | 1.18 | 0.89 | 0.70 | Depends on the beam |
| OD 0.4 | 40% | 13.5 | 0.94 | 0.70 | 0.56 | Passes, with nothing to spare |
| **OD 0.5** | **32%** | **10.8** | **0.75** | **0.56** | **0.44** | **Passes at every width** |
| OD 0.6 | 25% | 8.5 | 0.59 | 0.44 | 0.35 | Passes at every width |
<!-- end -->

- **OD 0.5 is the lightest filter that passes at every width and leaves room for error.** OD 0.6 would cost another 2 lumens.
- **The filter is rated as an average over the visible range.** No figures for 450, 520 and 640 nm were found. If it is weaker in one colour, white shifts and the sums change. Gate R5 catches a total outside 2.8 to 3.6 times.
- **The glass may be 2 or 3 mm thick.** Two catalogues disagree. The pocket is drawn for 2.0 mm. Measure the glass, set `filter_t` in [`params.scad`](../cad/scad/params.scad), then print the holder.
- **Heat is no concern.** The glass absorbs about 0.1 W.
- **No damage figure was found for a beam that stands still.** Look at the glass for a burn or a crack each time the head is open.

## 3. Fitting the filter

1. Clean the glass with isopropyl and lens tissue. Look through it at a lamp: no scratch, no chip at the edge.
2. Drop it into its pocket in the [filter holder](../cad/drawings/filter_holder.svg). It lies 5° out of square, so that its reflection misses the scanner.
3. Bond it all round with black neutral-cure silicone. No silicone on the clear middle, 21 mm across.
4. Push the two 2 mm pins in over the glass. They hold it even if the glue lets go.
5. Fit the two photodiodes and the filter sensor. Their leads are potted in the same black silicone.
6. Let it cure for a day. Hold a bright lamp inside in a dark room. **Light may come out only through the glass.**
7. Keep the spare filter in the box it came in, with the date of its own R5 reading.

**The filter is not a spare part to be changed in passing.** After any change, repeat R4, R5 and L3.

## 4. The power test

This test decides whether the staff may be used at all. It comes twice: on the bench before any metal is ordered (R3 to R6), and again through the finished head at every tilt (L3 and L4).

**Meter.** Silicon head, 400 to 700 nm, calibrated within a year, opening of more than 7 mm, reads 10 µW to 5 mW. [Thorlabs PM16-130](https://www.thorlabs.com/item/PM16-130), about $1,000, or the Coherent LaserCheck, $560 to $670. **No price for renting one was found: ask Global Test Equipment and Aumictech.** A hobby meter such as the Sanwa LP10 is a cross-check, not proof.

**Opening.** A 7.0 mm hole drilled in 1 mm aluminium, deburred, painted matt black, measured with a pin or calipers. An error of 0.05 mm changes the reading by 1.4%. It sits directly in front of the meter, and the meter sees nothing else.

**Method.**

1. Goggles on, room closed, one person. Full white picture.
2. Measure the distance from the *scanning mirror*, along the light's path. The mirror is 10.5 mm below the module's exit edge.
3. Move the opening slowly over the picture. Keep the highest steady reading.
4. A scanned spot hits the meter in short flashes. The head may saturate and read low. Repeat one reading with the meter's own attenuator, or with the spare filter in front. The two have to agree within 10%.
5. Set the meter's wavelength to 520 nm for white. Then repeat at 100 mm with plain red, green and blue pictures, each at its own setting, and add the three.

<!-- table: gate -->
| Distance from the scanning mirror, mm | Expected without the filter, mW | Expected with it, mW | Pass at or below, mW |
| ---: | ---: | ---: | ---: |
| 100 | 2.16 | 0.68 | **1.00** |
| 125 | 1.38 | 0.44 | **0.74** |
| 160 | 0.84 | 0.27 | **0.85** |
| 200 | 0.54 | 0.17 | **0.55** |
| 400 | 0.14 | 0.04 | **0.14** |
<!-- end -->

The marks are 90% of what the class allows for a beam 0.8 mm wide, and never more than 1 mW, the familiar Class 2 number.

**If R6 finds a beam narrower than 0.8 mm, these marks are too generous.** Stop, put the measured width into `sim/eyesafety.py` and work them out again.

**A low average is necessary, not sufficient.** The rules also limit single pulses. That part rests on the sums and on the scan running as described, which R7 and the photodiodes check. For a formal class, a test house has to measure it against IEC 60825-1.

## 5. Mirror, window and stray light

**Mirror.** Silvered face down on a clean lens tissue over a flat plate. Three dots of neutral-cure silicone, 10 mm across and 0.3 mm thick, in a triangle. A continuous film would bend the glass as it cures. Never touch the silvered face: clean it with an air bulb, or by drawing one drop of isopropyl across it on tissue.

**Window.** Any framer can cut it. Ask for 95 × 186 mm, +0/−0.5, edges seamed. Bond it on the 0.2 mm step all round with clear neutral-cure silicone. Picture glass is neither toughened nor laminated: a fall can break it into sharp pieces. **Do the final power test through the window that stays.**

**Black.** Flock the inside of the shroud, the yoke arms and the face of the head base that the beam can reach. Paint no black on the mirror carrier's clamping faces. Black plastic and dyes can shine in infrared: look at every surface with the staff's own infrared camera before gluing it in.

**Reflections back into the projector.** The maker says not to point the beam at a mirror. The tilt mirror never faces the scanner squarely within its stops, and the filter's 5° throws its own reflection aside. R9 shows whether the projector minds.

## 6. Hot mirror, later

Not part of the first build. It lets one infrared camera look exactly along the beam ([EYETAP_COAXIAL.md](../docs/EYETAP_COAXIAL.md#7-gen-1-inside-the-140-mm-crown)). R13 and R14 test it on the bench, without holding up anything else. On the staff it also needs a new filter holder ([issue #50](https://github.com/mickdarling/technostaff/issues/50)).

| | Specification | Part |
|---|---|---|
| For the staff | Short-pass dichroic, 25.2 × 35.6 × 1.1 mm, at 45°. Lets through 85% or more from 450 to 640 nm, reflects 90% or more at 850 nm. **Parallel faces**, no wedge | Thorlabs DMSP805R, $636 when last seen, not the $200 of the first estimate |
| For the bench | Hot mirror for 45°, 25 mm across. Its corners cut the camera's view | [Thorlabs M254H45](https://www.thorlabs.com/item/M254H45), $193, or Edmund 43-955, $53, whose bands were not confirmed |

An ordinary hot mirror made for 0° shifts by some 50 nm when it is tilted to 45°. It may then cut into the red. Buy one rated for 45°.

## 7. Where the beam goes when nobody is looking

- **Beam stop on the bench:** matt black foil or flock on a board, at least as wide as the picture. A small round beam trap catches a still beam only, not a scanned one.
- **Goggles:** for red, green and blue at once. The [NoIR RGB filter](https://www.noirinsight.com/rgb), $182, blocks all three well but lets only 7% of the room's light through, and it has no European mark. The uvex F42 is certified and brighter, but weak between 450 and 455 nm. **Neither is confirmed for this projector's blue**, because its wavelength is not published to the nanometre.
- Goggles are for the bench with the filter off. They are not for watching the picture.

## Not verified

- The width of the beam, its three wavelengths, and what the filter does to each.
- The class, with or without the filter. Everything here is calculation.
- The glass thickness of filters on the market.
- Whether silicone holds on ASA for years. The two pins are there because it may not.
