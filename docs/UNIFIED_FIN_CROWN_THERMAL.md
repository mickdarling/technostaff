# Ribs that grow into the crown, and where the heat really is

> **G1 v1.0 · Four posts, 16 neck ribs**
> [Current G1 v1.3 drawing and version guide](THREE_FIN.md) · Measurements and conclusions below apply to the configuration shown here.

> "Those radiator fins might be too small." "Some of the radiator fins could extend up and become the crown radial posts." (Mick, 2026-12-31, [issue #81](https://github.com/mickdarling/technostaff/issues/81))

**The ribs can grow up to the crown, and they are needed there more than on the shaft.** The sums found a fault: in the open crown's closed plastic neck the projector would bake at about 55 °C ([issue #87](https://github.com/mickdarling/technostaff/issues/87)). Its maker allows 35 °C. So the neck is aluminium now, with ribs in line with the fins below it. They sweep out into the crown's four posts and end under the light.

- **The ribs alone bring the air round the projector to 36 °C in a room at 22 °C.** That is just over the limit. The staff's program dims the picture from 33 °C on, so after an hour or two 40 to 76% of the light would be left.
- **A quiet fan in the neck settles it** ([#96](https://github.com/mickdarling/technostaff/issues/96)). With it the air is at 28 °C and the projector's own metal at 35 °C. The picture keeps all its light in any room up to 27 °C. At 28 °C it has 72 to 82% left.
- **Nearly no light comes out with the air.** The fan blows through two bent vents. By calculation they pass at most a thousandth of what is allowed.
- **If the fan fails, nothing gets too hot.** The picture is dimmed to those 40 to 76%, and in a warm room it goes out.
- **The fins on the shaft are big enough for an ordinary room and too small for a hot one.** You were right there. The computer's collar is at 43 °C in a room at 22 °C and at 49 °C in one at 28 °C.
- **The posts cannot carry heat through the light.** They are thin steel so that they throw little shadow. All four together shed 5% of what the ribbed neck does.
- **It costs weight.** The metal neck weighs 505 g, the plastic one 195 g. Fan and vents add 23 g.

![The crown from the side with ribs that run up into its posts, and the temperature round the projector for seven necks](figures/crown_heat.svg)

*G1 v1.0 · Neck cooling model*

> **Status:** calculated and drawn. Nothing is built, no temperature has been measured, and the neck's price is a guess until a shop has quoted it.

Every calculated number comes from [`sim/thermal_fin_crown.py`](../sim/thermal_fin_crown.py):

```
python3 -m sim crownheat --tables    # a few seconds; the figure, crown_heat.json and the tables below
```

---

## 1. Who makes the heat

Everything runs at once: projector, tracking, both motors.

| Where | W | Share |
|---|---|---|
| Shaft: computer, accelerator, losses of the supplies | 12.0 | 43% |
| **Neck: projector and distance sensors** | 8.6 | 30% |
| Camera collar | 3.9 | 14% |
| Hub under the deck: two motors, one camera | 2.5 | 9% |
| Foot: interlock, relay, fan | 1.1 | 4% |
| All of it | 28.1 | 100% |

**A third of it is made in the neck,** in a space the size of a jam jar. In the closed head the projector stands in a wide shell with moving air. In the open crown its room is closed on all sides, because nothing but light through the dark glass may get out.

**The distance sensors get 3.3 V, not 5** ([#106](https://github.com/mickdarling/technostaff/issues/106)). Their boards bring the voltage down with a linear regulator, which burns what is left over. From 5 V the eight would make 4.0 W here instead of 2.5, and stand 17 K hotter without the fan. A small switching supply on the ring board feeds them, and loses 0.3 W in the collar.

## 2. The neck

| Neck, in a room at 22 °C | Air round the projector | The projector's metal | The neck, outside | Good up to a room of |
|---|---|---|---|---|
| Nylon, as first drawn | 55 °C | 67 °C | 44 °C | 0 °C |
| Nylon, and a fan inside | 54 °C | 63 °C | 46 °C | 1 °C |
| Aluminium, smooth | 43 °C | 45 °C | 42 °C | 13 °C |
| Aluminium with 8 ribs | 38 °C | 40 °C | 37 °C | 19 °C |
| **Aluminium with 16 ribs** | **36 °C** | **38 °C** | **35 °C** | **21 °C** |
| Aluminium with 24 ribs | 35 °C | 37 °C | 34 °C | 22 °C |
| Aluminium with 36 ribs | 34 °C | 36 °C | 33 °C | 23 °C |
| 16 ribs, half as deep | 39 °C | 41 °C | 38 °C | 17 °C |

- **Plastic is the fault.** It conducts about 600 times worse than aluminium, so the projector's metal cradle has nowhere to send its heat. A fan that only stirs the air inside saves one degree.
- **Metal alone gains 12 degrees, sixteen ribs seven more.** Eight more ribs would gain one degree and weigh 61 g. Sixteen line up with the collar's sixteen fins.
- **Depth counts.** Ribs half as deep lose half of what they gain.

Warm rooms:

| Air round the projector, in a room at | 22 °C | 25 °C | 28 °C |
|---|---|---|---|
| Nylon, as first drawn | 55 °C | 58 °C | 60 °C |
| Aluminium, smooth | 43 °C | 46 °C | 48 °C |
| Aluminium with 16 ribs | 36 °C | 39 °C | 42 °C |
| The same ribs, distance sensors on half the time | 34 °C | 37 °C | 40 °C |
| **The same ribs, and the fan** | 28 °C | 31 °C | 34 °C |
| All three | 28 °C | 31 °C | 34 °C |

### How much light that leaves

The staff's program dims the picture by what the thermometer beside the projector says: all the light up to 33 °C, 40% at 36 °C, none at 40 °C. A darker picture makes less heat, so the two come to rest somewhere between:

| Share of the picture's light, in a room at | 22 °C | 25 °C | 28 °C | Full light up to |
|---|---|---|---|---|
| 16 ribs, no fan, or the fan has failed | 40 to 76% | 40 to 54% | off to 40% | 19 °C |
| No fan, distance sensors on half the time | 70 to 88% | 40 to 66% | off to 44% | 20 °C |
| **16 ribs and the fan** | 100% | 100% | 72 to 82% | 27 °C |
| The same, with every guess about the air on the bad side | 100% | 100% | 66 to 79% | 26 °C |

The first number holds if a darker picture makes no less heat at all, the second if its heat falls in proportion to its light. Nobody has measured which. "Off" means that it goes out, cools down and starts again.

**Which limit counts is not known, and now it matters little.** The projector's manual says "operating environment", which is the air round it. It could also mean the metal. In a room at 22 °C the ribbed neck with its fan keeps the air well below 35 °C and the metal at it: the air 6 K above the room, the metal 13 K. The closed head has the same 6 K, but its metal is 25 K above the room. The question stays in the letter to Ultimems ([issue #24](https://github.com/mickdarling/technostaff/issues/24)), because the answer says how much there is to spare.

### The fan

[![A vent from the side, cut open and from behind: ten channels that go up and come down again](../cad/drawings/crown_vent.svg)](../cad/drawings/crown_vent.svg)

*G1 v1.0 · Vent drawing*

Room air comes in through a vent in front, where a fan of 30 mm is screwed to it. It passes the projector, goes down through the opening that the cables use, and leaves through a second vent low at the back. Both vents are the same printed part. Each of its ten channels goes up at 45° and comes down again, so nothing can look through.

| Fan from Sunon, 30 × 30 × 10 mm, 5 V | Air through the neck | Noise at 1 m | Draws | Air round the projector, above the room | Full light up to |
|---|---|---|---|---|---|
| MF30100V3, **chosen** | 0.26 L/s | 10 dB(A) | 0.23 W | 6 K | 27 °C |
| MF30100V2 | 0.44 L/s | 21 dB(A) | 0.40 W | 5 K | 28 °C |
| MF30100V1 | 0.48 L/s | 23 dB(A) | 0.60 W | 5 K | 28 °C |

- **The slowest fan is enough.** A faster one gains one degree and can be heard. Any of the three fits, so it can be changed later. The figures are [the maker's](https://media.onlinecomponents.com/productfiles/mf-sun/mf30100v3-1000u-a99-sunon-fans-datasheet-137323063.pdf), page 18. A fan that blows against a vent is louder than one that hangs free, and nobody has measured by how much.
- **It gives 0.26 L/s here,** 0.20 to 0.32 with other guesses about the channels. In the open it would move 1.2.
- **It runs exactly when the projector has power.** It hangs on the same supply, so no switch and no program is needed. A diode keeps the fan, as it runs down, from feeding the projector after a stop.
- **A dead fan is not reported.** The staff has no way to hear it stop. The thermometer beside the projector notices, and the picture gets darker.
- **It takes 0.23 W.** The tables of power and battery leave it out: it is under 1% of what the staff draws, about two minutes of a charge.
- **It brings dust in.** No dust filter is drawn. Wipe the projector's window and the dark glass from below when the picture gets darker.
- **Ask whether it can still be bought.** One seller calls this fan [discontinued, with stock left](https://www.onlinecomponents.com/en/sunon/mf30100v31000ua99-50432413.html). Its faster sister is the spare.

**Could the fan save the metal?** No:

| Neck with the fan, in a room at 22 °C | Air round the projector | The projector's metal | Full light up to |
|---|---|---|---|
| Nylon, and the fan | 33 °C | 51 °C | 22 °C |
| Aluminium, smooth, and the fan | 30 °C | 39 °C | 25 °C |
| 16 ribs and the fan | 28 °C | 35 °C | 27 °C |

With nylon the picture would just hold its light at 22 °C, with the projector's metal at 51 °C. Ribs and fan each do what the other cannot: the ribs cool the metal, the fan cools the air.

### Light through the vents

[`cad/neck_vent.py`](../cad/neck_vent.py) sends light through the drawn part, scattered at every wall it meets:

| The channels are | Get through | Comes out of each vent | Against what Class 1 allows |
|---|---|---|---|
| Matt black, as they should be | 0.012% | 0.06 µW | 0.03% |
| Black and glossy | 0.023% | 0.12 µW | 0.05% |
| Grey with dust, and glossy | 0.045% | 0.22 µW | 0.10% |

- **No ray gets through without hitting a wall.**
- "Comes out" is for a white picture. The filter's glass throws about 5% of it back into the neck, and a little of that reaches a vent. "What Class 1 allows" is 39 µW of blue light: the strictest limit, for hours of looking into it.
- **Even the whole beam on a vent would stay below that limit,** at a third of it in the worst case. That would take a mirror lying in the neck.
- In a fully dark room the slots may be seen as a very faint glow. Check it with a lamp ([step C4](OPEN_CROWN.md#9-build-it)).

## 3. Could the posts be fins?

| What sheds the heat | W for each degree | Against the ribbed neck |
|---|---|---|
| Four steel posts, hollow, as drawn | 0.035 | 5% |
| The same in aluminium | 0.083 | 12% |
| Four aluminium posts, 15 mm deep all the way | 0.131 | 19% |
| **The ribbed neck** | **0.68** | **100%** |

Heat has to travel along a fin before the air can take it. A post that is 2 mm thick, and 6 mm deep where the light passes, is a poor road. Thicker aluminium posts would do a little better and throw the shadow that [issue #84](https://github.com/mickdarling/technostaff/issues/84) has just removed. So the ribs are deep below the light, and the posts stay thin in it. From outside it is one line.

## 4. The fins on the shaft

| Hottest metal on the shaft, in a room at | 22 °C | 25 °C | 28 °C |
|---|---|---|---|
| Finned collar, 16 fins, 13 W, as planned | 43 °C | 46 °C | 49 °C |
| Finned collar, 16 fins, 19 W, everything flat out | 51 °C | 54 °C | 57 °C |
| Thermal spine, 16 blades, 13 W, as planned | 40 °C | 43 °C | 46 °C |
| Thermal spine, 16 blades, 19 W, everything flat out | 47 °C | 50 °C | 53 °C |

- **43 °C is the goal for metal that is held.** The collar keeps it at 22 °C, and nowhere warmer. The [thermal spine](THERMAL_SPINE.md), which is in the build to order, keeps it up to 25 °C.
- **The grip itself is plain carbon** and stays cooler than these figures.
- "Everything flat out" is the computer's worst minute held for hours. Its program slows down before that.

To hold 43 °C in a room at 28 °C the collar would have to grow in both directions:

| Collar at 13 W in a room at 28 °C | Hottest metal | Finned length, g | Under 43 °C? |
|---|---|---|---|
| As drawn | 49 °C | 393 | no |
| 300 mm long | 45 °C | 590 | no |
| 18 mm tall | 45 °C | 497 | no |
| 300 mm long, 18 mm tall | 42 °C | 745 | yes |

Nothing like that is drawn. On such a day the program can slow the computer, or its small fan can run.

## 5. Heat pipes from the computer up to the ribs?

**No. They would warm the projector to cool a shaft that is not hot.** Two pipes past the camera collar would bring up 2.7 of the computer's 13 W. The collar then cools by 4 K, from 43 to 39 °C, and the projector's air warms by 3 K, to 39 °C. The projector is the one with no room to spare.

## 6. The rest of the crown, and Gen 2

- **The hub under the deck stays cool.** Two motors and a camera make 2.5 W there, and the aluminium deck takes them: 30 °C.
- **Warm air from the shaft reaches the neck,** about 2.6 K above the room. It costs the projector 1.3 K.
- **Gen 2 is another matter.** With its surface at 43 °C this neck could take 12 W of projector, and 29 W at 60 °C. The sealed projectors studied for Gen 2 make 195 W. They need their [moving air](HOLODECK_HIRES.md#7-what-4k-asks-of-the-staff), or lasers that stand lower in the shaft ([issue #78](https://github.com/mickdarling/technostaff/issues/78)).

## 7. The part

[![The neck of the open crown, with its ribs and ears](../cad/drawings/crown_neck.svg)](../cad/drawings/crown_neck.svg)

*G1 v1.0 · Neck drawing*

- **Two windows for the vents,** one in front and one low at the back. They take 5% of the wall. The neck is as stiff as before: its slowest shake stays at 29 Hz.
- **Printed in metal.** [JLC3DP](https://jlc3dp.com/help/article/aluminium6061) prints 6061 aluminium. It states 172 W/m·K, walls of more than 2.0 mm recommended and more than 1.5 mm at least, ±0.3 mm up to 100 mm and ±0.4% above. The neck's wall is 2.2 mm between the ears, and the ribs are 1.6 mm.
- **The price is a guess: $240.** The shop's page names none for a part this size. Upload [`crown_neck.stl`](../cad/stl/crown_neck.stl) for a quote before deciding. That costs nothing.
- **Three things to do by hand:** bore the inside true, file the four gaps until a 2.0 mm sheet slides in, and tap sixteen M3 threads.
- **Paint it matt black, inside and out.** About half of its heat leaves as radiation, and black sheds nine times what bare metal does. Inside, black swallows stray light.
- **The ribs have holes for the screwdriver.** Without them nobody could reach the screws of the posts.

## 8. How the numbers were checked

- **Airflow.** [`sim/airflow.c`](../sim/airflow.c) solved the moving air between ribs of this size. It gave 3.6 W/m²K. The formula behind the tables gives 3.3, so the tables are slightly too warm.
- **The drawing and the study have the same ribs.** A test measures them on the finished solid.
- **The heat adds up.** What goes in comes out again through wall and lid.

**What is assumed, and could be wrong by several degrees:**

| Assumed | Why it matters |
|---|---|
| Still air inside takes 3 W/m²K | A guess for a space this small |
| The projector's back lies flat on its cradle, and the cradle flat on the ledge | Paint or dirt between them adds heat |
| The distance sensors pass 0.1 W for each degree to the wall | Their boards would stand near 53 °C, and 66 °C without the fan. That is the weakest number here |
| The projector draws 5.5 W | With a white picture it is 6.5 W, and the air another 0.5 K warmer, and 1.4 K without the fan |
| The neck stands free in still air | Cloth over it, or a hand round it, stops it |
| With the fan, the air inside takes 8 W/m²K | With 6 and the least flow, full light ends at 26 °C and not at 27 |
| The fan keeps 80% of its pressure with a vent against its face | Another guess. It is in the 0.20 to 0.32 L/s |
| Foam closes the cradle's front opening round the wires | Without it the air takes a short cut, and does not pass the projector |

## 9. Measure this first

1. **Before the neck is ordered:** the projector on its cradle, in the open, for two hours. Tape one thermocouple to its metal. It shows what the metal does without any neck.
2. Ask Ultimems which temperature the 35 °C is, and how warm the metal may get. [A letter is ready to send](../procurement/ORDERING_PLAYBOOK.md#a-letter-to-the-projectors-maker). The neck need not wait for the answer.
3. With the neck: one thermocouple on the metal, one in the air beside it, one outside on the wall, one on a distance sensor's board. Note the current into that sensor too: about 100 mA at 3.3 V. Lid on, white picture, two hours, in still air. Run projector and fan from a bench supply, because the staff's own program would dim the picture. **Calculated, with the fan: the air 7 K above the room, the metal 15 K. With the fan unplugged: 15 K and 18 K.** If the fan gains less than half of that, look for a short cut of the air, then try the faster fan. Note the current with a black, a grey and a white picture too: that closes the gap in the table of section 2.
4. Then the same with everything running and the shaft warm.
