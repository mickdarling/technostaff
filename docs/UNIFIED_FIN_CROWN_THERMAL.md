# Ribs that grow into the crown, and where the heat really is

> "Those radiator fins might be too small." "Some of the radiator fins could extend up and become the crown radial posts." (Mick, 2026-12-31, [issue #81](https://github.com/mickdarling/technostaff/issues/81))

**The ribs can grow up to the crown, and they are needed there more than on the shaft.** The sums found a fault: in the open crown's closed plastic neck the projector would bake at about 55 °C ([issue #87](https://github.com/mickdarling/technostaff/issues/87)). Its maker allows 35 °C. So the neck is aluminium now, with ribs in line with the fins below it. They sweep out into the crown's four posts and end under the light.

- **With them the air round the projector is at 36 °C in a room at 22 °C,** and the projector's own metal at 38 °C. No fan, no noise. The neck is at 35 °C to the touch.
- **That is just over the limit, and well over it in a warm room:** 39 °C at 25 °C, 42 °C at 28 °C. The staff's program dims the picture from 33 °C on and stops it at 40 °C.
- **So the picture would be dimmed in an ordinary room too.** After an hour or two at 22 °C, 40 to 76% of its light is left. It keeps all of it only up to 19 °C. A small fan would change that ([#96](https://github.com/mickdarling/technostaff/issues/96)).
- **The fins on the shaft are big enough for an ordinary room and too small for a hot one.** You were right there. The computer's collar is at 43 °C in a room at 22 °C and at 49 °C in one at 28 °C.
- **The posts cannot carry heat through the light.** They are thin steel so that they throw little shadow. All four together shed 5% of what the ribbed neck does.
- **It costs weight.** The metal neck weighs 512 g, the plastic one 195 g.

![The crown from the side with ribs that run up into its posts, and the temperature round the projector for six necks](figures/crown_heat.svg)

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
| **Neck: projector and distance sensors** | 8.6 | 31% |
| Camera collar | 3.6 | 13% |
| Hub under the deck: two motors, one camera | 2.5 | 9% |
| Foot: interlock, relay, fan | 1.1 | 4% |
| All of it | 27.7 | 100% |

**A third of it is made in the neck,** in a space the size of a jam jar. In the closed head the projector stands in a wide shell with moving air. In the open crown its room is closed on all sides, because nothing but light through the dark glass may get out.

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
| The same ribs, and a fan through two light traps | 33 °C | 36 °C | 39 °C |
| All three | 32 °C | 35 °C | 38 °C |

### How much light that leaves

The staff's program dims the picture by what the thermometer beside the projector says: all the light up to 33 °C, 40% at 36 °C, none at 40 °C. A darker picture makes less heat, so the two come to rest somewhere between:

| Share of the picture's light, in a room at | 22 °C | 25 °C | 28 °C | Full light up to |
|---|---|---|---|---|
| **Aluminium with 16 ribs** | 40 to 76% | 40 to 54% | off to 40% | 19 °C |
| Distance sensors on half the time | 70 to 88% | 40 to 66% | off to 44% | 20 °C |
| A fan through two light traps | 99 to 100% | 41 to 74% | 40 to 48% | 22 °C |
| Both | 100% | 66 to 85% | 40 to 59% | 23 °C |

The first number holds if a darker picture makes no less heat at all, the second if its heat falls in proportion to its light. Nobody has measured which. "Off" means that it goes out, cools down and starts again.

**The closed head does better here.** Its air is 6 K above the room, so it keeps all its light up to 27 °C.

**Which limit counts is not known.** The projector's manual says "operating environment", which is the air round it. The closed head keeps that air cooler, 6 K above the room, but lets the projector's metal reach 25 K above it. The ribbed neck does 14 K and 16 K. If the maker means the metal, this neck is the better one by far. That question is already on the list for Ultimems ([issue #24](https://github.com/mickdarling/technostaff/issues/24)).

**If weight matters more than silence,** there is another way: keep the nylon neck and send 0.7 L of air a second past the projector, with a small fan and two bent channels that let air through and no light. That gives what the closed head has, 6 K and 25 K, for about 20 g and $10. It needs a fan that is heard in a quiet room, and two more places where laser light could leak. It is not drawn.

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
| The distance sensors pass 0.1 W for each degree to the wall | Their boards would stand near 66 °C. That is the weakest number here |
| The projector draws 5.5 W | With a white picture it is 6.5 W, and the air another 1.4 K warmer |
| The neck stands free in still air | Cloth over it, or a hand round it, stops it |

## 9. Measure this first

1. **Before the neck is ordered:** the projector on its cradle, in the open, for two hours. Tape one thermocouple to its metal. It shows what the metal does without any neck.
2. Ask Ultimems which temperature the 35 °C is, and how warm the metal may get. [A letter is ready to send](../procurement/ORDERING_PLAYBOOK.md#a-letter-to-the-projectors-maker).
3. With the neck: one thermocouple on the metal, one in the air beside it, one outside on the wall, one on a distance sensor's board. Lid on, white picture, two hours, in still air. Run the projector from a bench supply, because the staff's own program would dim it. **Calculated: the air 15 K above the room, the metal 18 K.** If it is more, the fan is needed. Note the current with a black, a grey and a white picture too: that closes the gap in the table of section 2.
4. Then the same with everything running and the shaft warm.
