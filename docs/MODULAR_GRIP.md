# A grip for either hand, with controls you can swap

> **G1 v1.3-L / H · Grip B / C component references, original load cases**
> [Current G1 v1.3 drawing and version guide](THREE_FIN.md) · Measurements and conclusions below apply to the configuration shown here.

> "stop overloading the thumb, distribute controls naturally across the thumb and fingers like a mouse + stick, make control modules/shells swappable, and make the layout ambidextrous for left- and right-handed users" (Mick, 2027-01-01, [issue #98](https://github.com/mickdarling/technostaff/issues/98))

**It works on paper: one grip fits a left and a right hand, a small and a large one, and no part is made for one side only.** The thumb comes from behind, on its own side. The fingers come round the front. How far they come depends on the hand, so the lower half of the grip turns round the shaft. The same turn that fits it to a large hand also fits it to the other hand.

- **Left and right:** loosen two screws, turn the lower sleeve to the other side, and tighten them. Nothing else changes, except that the screen is turned on its seat as well.
- **Small and large:** the buttons lie under the fingertips when the sleeve is turned by 18° for a small hand and by 74° for a large one. No fixed place would serve all four hands that I tried.
- **The screen belongs to the thumb.** You were right about the line of sight. The eye looks down at the thumb's side. Of the fingers' module it sees little more than an edge.
- **Something carries the staff while the fingers play:** a hook on each side, which lies on the hand above the index finger. For walking, a strap goes over the back of the hand as well.
- **A hand can always get out.** Below the hook everything is open, and the strap's catch gives way.

[![Six views of a jointed wooden hand on the grip: a right and a left hand from the holder's side, a right hand with the strap, and a small right, a large right and a large left hand from the far side](figures/grip_hands.svg)](figures/grip_hands.svg)

*G1 v1.3-L / v1.3-H · Grip reference · Hand positions*

**What I would do.** Print the sleeves and set A in plain plastic, without any electronics, and let five people hold it with 4.8 kg hanging from it. It takes about 180 g of plastic and some screws. Everything on this page about comfort is my arithmetic, and that test is worth more than all of it ([section 8](#8-what-nobody-knows-yet)).

**Your decisions:**

1. Do you want the strap from the start? Without it you can stand and aim, but not walk far.
2. Is a screwdriver all right for swapping a module? It keeps splashes out. A lever without tools would be quicker, and looser.

> **Status:** calculated, drawn as parts, and tried for collisions. Nothing is printed, nothing is on the order sheets, and no program runs in it yet.

[![The grip with its three sets of controls, from the holder's side and from the far side](figures/grip_configs.svg)](figures/grip_configs.svg)

*G1 v1.3-L / v1.3-H · Grip reference · Control sets A–C*

The pictures show the real parts. The hand is a stand-in made of rods, with the lengths of the hand model. The numbers come from [`sim/grip.py`](../sim/grip.py), the parts and their checks from [`cad/modular_grip.py`](../cad/modular_grip.py), and the contacts from [`hardware/electrical/grip_bay.py`](../hardware/electrical/grip_bay.py):

```
python3 -m sim grip --tables              # a second; the chart, grip.json and the tables about hands
python3 -m cad.modular_grip               # some minutes; the parts, whether they fit, and the pictures
python3 -m hardware.electrical.grip_bay   # the tables about contacts and prices
```

---

## 1. Where the fingers land

A hand round a shaft is like a string of known length. How long it is follows from the thickest rod that thumb and middle finger can just close round, and that has been measured on many people. This shaft is 50.8 mm thick, and with the grip on it 57.8 mm. Even the large hand does not quite close round that.

[![Four hands round the shaft from above, and how far their thumbs have to go](figures/grip_reach.svg)](figures/grip_reach.svg)

*G1 v1.3-L / v1.3-H · Grip reference · Reach*

| Hand | Length | Thickest rod it closes round | Lower sleeve, right hand | Left hand | Three fingers on their buttons | The hand may turn by |
|---|---|---|---|---|---|---|
| small | 16.6 cm | 39 mm | 18° to the left | 18° to the right | yes | more than 60° back, 19° on |
| average woman | 18.3 cm | 43 mm | 33° to the left | 33° to the right | yes | more than 60° back, 27° on |
| average man | 19.1 cm | 48 mm | 50° to the left | 50° to the right | yes | more than 60° back, 39° on |
| large | 20.7 cm | 57 mm | 74° to the left | 74° to the right | yes | more than 60° back, 15° on |

- **The sleeve turns by 90° to each side.** The four hands need 18 to 74° of it. The place matters to about 10°.
- **The buttons are 72° wide,** so nobody has to hit an exact place. A hand may slip by 15° before a finger loses its button.
- **The order is the one you asked for:** index finger on one button, middle finger on the wheel, ring finger on the other button. The little finger only holds.
- **The wheel turns sideways,** along the finger's way round the shaft, because that is how a bent fingertip moves on a rod.

The body sizes are [NASA's table of 1978](https://www.denix.osd.mil/ergo-wg/denix-files/sites/58/2016/04/AnthropometricGuidelines.doc). "Small" means that 5 of 100 women are smaller, and "large" that 5 of 100 men are larger. A thumb is 0.33 of the hand's length, as [measured on 38 people](https://pmc.ncbi.nlm.nih.gov/articles/PMC5702813/).

---

## 2. What the thumb reaches

| Way from the thumb's root, as a share of its length | small | average woman | average man | large |
|---|---|---|---|---|
| Thumbstick | 84% | 79% | 72% | 62% |
| Button beside it | 62% | 59% | 54% | 49% |
| Screen, near side | 93%, only with its tip | 87% | 78% | 66% |
| Screen, middle | 100%, only with its tip | 94%, only with its tip | 86% | 75% |
| Screen, far side | 111%, **out of reach** | 104%, **out of reach** | 97%, only with its tip | 86% |
| Red stop button | 179%, **out of reach** | 165%, **out of reach** | 158%, **out of reach** | 145%, **out of reach** |

- **Everybody reaches the thumbstick and the keys beside it.** There is one key on each side of the stick, and both do the same. So a left thumb finds the same key as a right one.
- **The screen is for larger hands, or for looking.** A small thumb gets to its middle only with the tip. Put large buttons on the near half, and nothing that matters on the far half.
- **Nobody reaches the red stop button without moving the hand.** The grip sits as close below it as it can. The other hand presses it, or this one lets go and slides up. Do not hang the staff's safety on a thumb.
- **All controls on the thumb's side do not work.** That was the layout before ([#77](https://github.com/mickdarling/technostaff/issues/77)): stick, buttons and wheel, one above the other. A thumb would need 12 cm for it, and real ones have 5.5 to 6.8 cm.

**A stick and a small screen together?** I drew that first and gave it up for now. The bay is 62 mm long, the stick takes 20 and the round screen 41. Only a flat strip of a display fits above the stick, and it cannot lean. It would be seen at 57 to 63°, so it shows one or two short lines. As a sign for "which profile is on" that is enough, and it can come later as one more module. It needs no change to the grip.

---

## 3. What you can see

[![A person with the staff in hand, and three views along the line of sight: screen and right hand, screen and left hand, thumbstick](figures/grip_sight.svg)](figures/grip_sight.svg)

*G1 v1.3-L / v1.3-H · Grip reference · Screen angles*

| The screen leans by | Seen at a slant of, arm a little ahead | With the elbow at the body | Lines of text that fit | Stands out from the shaft's middle |
|---|---|---|---|---|
| nothing, it lies flat | 57 to 63° | 64 to 75° | 2 to 6 | 40 mm |
| 15° | 42 to 50° | 50 to 61° | 3 to 8 | 50 mm |
| 25° | 33 to 41° | 40 to 52° | 4 to 9 | 56 mm |
| 35° | 23 to 32° | 31 to 42° | 4 to 10 | 61 mm |

- **25° is what I drew.** It shows four to nine lines of text and stands out 6 mm more than the hooks. At 35° it reads a little better and stands out another 5 mm.
- **It leans up and inward at once.** Its round seat clicks in steps of 45°. For a left hand you turn it over.
- **The thumb hides 22 to 46% of it** while it touches the middle. So answers belong at the top, and buttons at the bottom.
- **Under the fingers there is nothing to see.** The module there is turned 80 to 116° away from the eye. That is why it gets no screen, and why its buttons have a groove that the finger can feel.

The holder stands, with the elbow bent and the grip 1.2 m above the floor. How far the elbow is ahead of the body is my assumption.

---

## 4. What carries the staff

With this grip on it the staff weighs 4.8 kg. Held by friction alone, a hand would have to squeeze the whole time, and such a hand cannot click. The grip therefore has a shelf to hang on:

| What carries the staff | The hand has to squeeze with | Pressure on the hand | Let go of it |
|---|---|---|---|
| Nothing: the bare shaft | 47 N, and 79 N when wet | spread over the palm | the hand opens, and the staff falls |
| Strap alone | nothing, but the strap presses with 47 N | 50 kPa on the back of the hand | the staff stays in the hand |
| **Hook alone** | 25 to 36 N to keep it upright, or the staff leans by 11° | 89 kPa on the side of the hand | the hand opens and slides out from under the hook |
| **Hook and strap** | nothing | 89 kPa on the side, 26 to 37 kPa on the back | the strap opens when somebody pulls with 60 to 80 N |

- **The hook bears on the bones of the hand,** behind the index finger. 89 kPa is below the [100 to 200 kPa where pressure begins to bother](https://www.mdpi.com/2313-7673/10/8/519). But that is a number for minutes, not for hours.
- **The hand pushes up 4 cm beside the staff's middle,** so the staff wants to lean. The fingers can hold it upright with 25 to 36 N, or the strap does it.
- **The strap goes from the hook to the foot ring.** Foot ring and hook have places for it on both sides. It is 20 mm wide.
- **Nothing here helps the wrist.** It still carries 3 to 4 N·m, as with any staff held out in front. For long evenings the staff stands on the floor or in its dock.

**Why not a saddle in the palm?** It would have to be turned to the other side for a left hand, and it would push the fingers away from their buttons by its own thickness. The two hooks are one part, used twice, and stand where no finger goes.

**Does it let go?**

- **With the hook alone there is nothing to get caught in.** Open the hand, and it slides down and out.
- **The strap's catch must open between 60 and 80 N.** Resting, it pulls with 25 to 34 N. A stumble can double that, and then it may open early. The hook still carries the staff then.
- **Hooks and foot ring are round on all edges.** At the hooks the grip is 10.2 cm wide, and the crown above it is 15 cm. If the hook on the free side catches your coat, leave it off: one screw holds it.
- **Dock and charger are out of the way.** Their contacts are at the staff's foot, more than a metre below.
- **Modules come out with the hooks in place.** I checked that for a module right under a hook. Only the strap has to be unhooked first, if it lies over the screw.

**Held level, like a [flashlight](AXIAL_FLASHLIGHT_MODE.md),** the staff does not hang on the hook any more. The fingers have to hold it, and only the thumb can still play. That mode also asks for a switch that is on only while the hand squeezes it, with wires of its own to the interlock. This grip does not have it yet. There is room for it below the fingers' bay, 2.5 cm of smooth sleeve where the little finger of most hands lies.

---

## 5. How it is put together

[![The grip taken apart, and the five modules side by side](figures/grip_parts.svg)](figures/grip_parts.svg)

*G1 v1.3-L / v1.3-H · Grip reference · Parts*

- **Two sleeves of two halves each.** They go round the shaft from both sides, so the crown stays on. Under them lie strips of silicone, half a millimetre thick.
- **The upper sleeve is clamped and stays.** Four screws hold it with more than 1,100 N, and a jerk of three times the staff's weight pulls with 142 N. On the tube that is 0.4 MPa, which carbon does not mind.
- **The lower sleeve turns** when the two screws in its foot ring are loose. A lip at its upper end runs in the upper sleeve.
- **Both bays are alike.** A module has a tongue at one end and a screw at the other: tongue in, push down, tighten. In the lower bay it hangs head down.
- **Everything fits:** 1,923 pairs of parts were tried, with the lower sleeve at nine angles, and no two touch. Each module was also led into its bay in eight steps.

| | |
|---|---|
| Length on the shaft | 16.5 cm, from 110 to 127 cm above the floor |
| Thickness where the palm lies | 57.8 mm across, 7 mm more than the bare shaft |
| How far things stand out from the shaft's middle | thumbstick 42 mm, screen 57 mm, hooks 51 mm, foot ring 37 mm |
| To the fins of the thermal spine below | 1.5 mm. The foot ring keeps the hand off them |
| Inside the shaft | one hole of 8 mm behind the controller, not drawn yet. The cables inside keep 6 mm away from it. The battery ends 76 cm below |

**Water.** The aim is IP54: splashes from any side. Each module sits on a thin silicone frame, and its screw presses it down. The thumbstick needs a rubber skirt, and the screen's seat a greased ring. None of these seals is drawn yet, and none is proven. An empty bay gets the blank module.

---

## 6. Six contacts

Every module stands on the same six spring pins, and the grip has gold pads under them. The pads are the end of a flexible cable that runs under the skin to the controller in front. From there one USB cable goes through the shaft to the computer, as [planned in #77](https://github.com/mickdarling/technostaff/issues/77).

| Contact | Name | What it does | Thumb's bay | Fingers' bay |
|---|---|---|---|---|
| 1 | GND | return | GND | GND |
| 2 | 5V | supply, only while a module is known to be there | GP6 by a load switch | GP13 by a load switch |
| 3 | SDA | I²C data, 400 kHz | GP4 | GP10 |
| 4 | SCL | I²C clock | GP5 | GP11 |
| 5 | INT | the module has news | GP2 | GP12 |
| 6 | DET | a resistor in the module says what it is | GP26, analog | GP27, analog |

**The grip knows what you put in.** A resistor in each module says what it is:

| Module | Resistor | DET, dry | DET, sweaty, and every error the wrong way | Taken for it | Must answer at | Inside |
|---|---|---|---|---|---|---|
| stick | 1 kΩ | 0.30 V | 0.26 to 0.42 V | 0.15 to 0.48 V | 0x48 | converter for the two potentiometers and both keys |
| mouse | 2.2 kΩ | 0.60 V | 0.54 to 0.79 V | 0.48 to 0.87 V | 0x22, 0x20 | TMAG5273 under the wheel, and a port chip for the four switches |
| pad | 4.7 kΩ | 1.06 V | 0.95 to 1.34 V | 0.87 to 1.40 V | 0x74 | IQS550 |
| screen | 10 kΩ | 1.65 V | 1.46 to 2.00 V | 1.40 to 2.35 V | 0x42 | the display's own processor |
| nothing | none | 3.30 V | 2.72 V or more | above 2.35 V | none | no power on any contact |

The voltages stay apart even when sweat bridges the contacts, by calculation with 50 kΩ between neighbours.

**You can swap while the staff runs:**

1. The module goes in. Nothing has power yet, so nothing can spark.
2. Its voltage is steady for 50 ms. The 5 V come up slowly, over 5 ms, with no more than 22 mA into its capacitors.
3. The right chips have to answer within half a second. If they do not, the power goes off again. After three tries the bay stays off until the module is taken out.
4. The module is pulled out. Its power goes off at the next look, a millisecond later. **Whatever was pressed counts as let go.**

Each bay has its own bus, so a broken module in one does not stop the other. The logic is written down in [`grip_bay.py`](../hardware/electrical/grip_bay.py), and the tests pull modules out at the worst moments.

**This has nothing to do with the laser's safety.** No wire goes from the grip to the interlock. From the grip one can make the picture darker or stop it. Light comes on only with the key and everything else that the interlock asks for.

Notes for the board:

- The pins have to sit in holes in the module's board and show 1.8 mm below it. Pins that stand on a board are taller: the smallest I found is [2.5 mm high and gives by 0.5 mm](https://www.jiatelcn.com/product/alternative-micro-smt-pogo-pin-1-8mm-compatible-mill-max/), and another maker's [begin at 2.6 mm](https://www.attend.com.tw/en/product.php?act=list&cid=70).
- On the way to the screen 0.09 V are lost. On the bus an edge takes 0.22 µs, and 0.3 are allowed.
- The two analog pins of the RP2350 need their digital input switched off. Chips of its A2 version have [a fault that holds such a pin at about 2 V](https://hackaday.com/2024/09/20/raspberry-pi-rp2350-e9-erratum-redefined-as-input-mode-leakage-current/).

---

## 7. What it weighs and costs

| Set | Thumb | Fingers | Weighs | Costs about |
|---|---|---|---|---|
| A | Thumbstick and two keys | Two mouse buttons and a wheel | 190 g | $123 |
| B | Thumbstick and two keys | Touch surface without a screen | 186 g | $139 |
| C | Round touch screen | Two mouse buttons and a wheel | 208 g | $133 |

Every thumb's module goes with every fingers' module, so the screen can also have the touch surface below it. With all four modules it is **about $196**. Three prices come from their makers' pages. The rest are guesses:

| Part | For | Price | From |
|---|---|---|---|
| [Controller, Waveshare RP2350-Zero](https://www.waveshare.com/rp2350-zero.htm) | both sleeves, hooks, controller | $5.79 | maker's page |
| Flexible cable with gold pads, five of each in an order | both sleeves, hooks, controller | $25.00 | guess |
| Two load switches, protection diodes, small board | both sleeves, hooks, controller | $12.00 | guess |
| Screws, brass inserts, 1 m of silicone strip | both sleeves, hooks, controller | $12.00 | guess |
| Strap of 20 mm with a catch that lets go, and cord | both sleeves, hooks, controller | $12.00 | guess |
| Nylon with carbon fibre for both sleeves, 150 g | both sleeves, hooks, controller | $9.00 | guess |
| [Thumbstick, Adafruit 5628](https://www.adafruit.com/product/5628) | stick | $4.50 | maker's page |
| Board, converter, two switches, pins, nylon | stick | $18.00 | guess |
| Wheel sensor TMAG5273, ring magnet, axle | mouse | $5.00 | guess |
| Board, four switches, port chip, pins, nylon | mouse | $20.00 | guess |
| Curved touch surface as a flexible circuit, five in an order | pad | $25.00 | guess |
| IQS550, board, pins, nylon | pad | $16.00 | guess |
| [Round touch screen, Waveshare ESP32-S3-Touch-LCD-1.28](https://www.waveshare.com/product/esp32-s3-touch-lcd-1.28.htm) | screen | $21.99 | maker's page |
| Small board, pins, nylon | screen | $10.00 | guess |

Nothing of it is on the order sheets. All of it is hobby electronics. Only the two flexible circuits and the modules' boards are made to order, and nobody has drawn those yet.

---

## 8. What nobody knows yet

| Question | How to find out | It is good if |
|---|---|---|
| Do real fingertips land where the model puts them? | Print sleeves and set A, five people, large and small, left and right | Each finds stick and three buttons without looking, after one turn of the sleeve |
| Does the hook hurt? | Hang 4.8 kg on it, ten minutes each | Nobody asks to stop, and no mark is left after five minutes |
| Can one click while it hangs? | The same people, 50 clicks with each finger | The top of the staff moves by less than 2°. A click must not shake the picture |
| Does the strap let go? | Spring scale on the catch, twenty times | It opens between 60 and 80 N each time |
| Sizes of the thumbstick and the screen | Buy both, measure | Stick at most 20 × 20 × 5.5 mm, screen at most 38 mm round and 8 mm thick. Their makers do not say |
| Splashes | Spray it from all sides for ten minutes, with paper inside | The paper is dry |
| Do the contacts last? | 200 swaps, and a drop of salt water | No module is taken for another one |
| Is the plastic strong enough? | Hang 15 kg on one hook | No crack, and less than 1 mm of bend |

- **The model bends no joints.** It treats the thumb as a straight line, and the fingers as strings. Real hands need a few millimetres more.
- **All sizes are taken from the same percentile.** A short person with long fingers is not in it.
- **A cold hand, a glove, and a tired hand** are not in it either.
