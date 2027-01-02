# Legs that a foot pushes out

> **G1 v1.3-H · Three spring-loaded legs, drawn in CAD and calculated. Nothing is built, ordered or tried.**
> [Which version is which](THREE_FIN.md#which-drawing-am-i-looking-at)

> "Maybe we should have push-down legs so it can stand on its own wherever it goes … you just push down a little, I can push it down with my foot even, and the legs would go out from the staff." (issue [#92](https://github.com/mickdarling/technostaff/issues/92))

**Step on a pedal low on the shaft, and three legs swing out until a catch holds them.** The staff then stands on its own, on any floor, with its feet 50 cm from the axis. To fold them, lift the staff a little and touch a plate with a toe: a spring in each leg pulls it back up along the shaft. The legs add 721 g and make v1.3-H weigh 5.47 kg.

![G1 v1.3-H tripod: folded, open, the pedal and the catch from close by, a cut through a leg, and the catch holding and letting go](figures/g1-v1.3-H_tripod.svg)

*G1 v1.3-H · Tripod · cut and drawn from the CAD*

[![The lower metre of the staff twice: with its blue legs folded up against the shaft, and with three legs spread on the floor under an orange pedal](../cad/renders/g1-v1.3-H_tripod.png)](../cad/renders/g1-v1.3-H_tripod.png)

*G1 v1.3-H · Tripod, folded and open · a computer picture of the CAD parts, not a photograph. Blue: legs, with the springs inside them. Orange: the sleeve with its pedal. Green: the toe plate that lets go. The third folded leg is behind the shaft. A hand holds the folded staff, or its dock.*

[CAD](../cad/scad/tripod_parts.scad) · [Parts as files](../cad/tripod) · [Forces](../sim/tripod.py) · [Tests of the fit](../tests/test_cad_tripod.py) and [of the forces](../tests/test_tripod.py)

## What is calculated, and what only a real one can show

| | Calculated or drawn | Needs a real one |
|---|---|---|
| **Standing** | It tips at 12.8° from where it stands on a floor that slopes 3°, and takes a steady 7.3 N at shoulder height. The rule asks for 12° and 5 N | Carpet, soft ground, play in six joints, a real knock |
| **Fit** | 1,033 pairs of parts, in fourteen positions from folded to open: none touch that should not. The dock still takes the shaft | Tolerances, dirt, paint, a bent leg |
| **Opening** | The push starts at 73 N and falls to 13 N. The last millimetre lifts the staff and takes far more, see below | Whether a shoe finds the pedal, and whether that is comfortable |
| **Holding** | The catch carries 555 N. While it does, a toe would have to press with 652 N to open it | Wear, sand in the catch, a catch that is only half closed |
| **Folding** | The springs win over weight and friction at every angle | The friction itself. It is assumed |
| **Strength** | Every part carries the whole staff on one foot, with 2.5 times in hand or more in the legs and struts | Somebody who leans on it. Nobody should |

**Before it carries the real head, it has to hold a dummy of the same weight** for a day, be knocked, and be opened and folded a few hundred times.

## Why three

- **Three feet stand firm on any floor.** With four, one foot hangs in the air as soon as its spot is more than 2.5 mm too high or too low; up to there the legs bend enough. Then the staff rocks to and fro at a touch. With one foot on the edge of an 8 mm rug it rocks by 0.9°, and the picture on a wall 3 m away moves 5 cm up and down. Three feet on the same rug lean the staff by 0.6°, and there it stays.
- **What three cost.** The staff tips over the line between two feet. With three, that line passes half the feet's distance from the staff, with four 71% of it. So three have to reach 50 cm out instead of 35.5: more to trip over.

Mick settled it on 2 January 2027: three. This comparison was made with a simple model of the legs under the open build of 4.602 kg, before there was any CAD. So its legs are lighter than the drawn ones, and its numbers for three differ a little from those above.

|  | Feet from the axis | Each leg | Folded, they end at | Steady push that tips it | Knock that tips it | Every foot touches on a floor uneven by | Sways | Adds |
|---|---|---|---|---|---|---|---|---|
| 3 legs | 50.0 cm | 48 cm | 61 cm | 6.6 N | 2.4 N s | any | 2.9 times a second | 423 g |
| 4 legs | 35.5 cm | 35 cm | 48 cm | 6.7 N | 2.4 N s | up to 2.5 mm | 4.6 times a second | 435 g |
| 5 legs | 30.5 cm | 30 cm | 43 cm | 6.6 N | 2.4 N s | up to 0.7 mm | 6.0 times a second | 481 g |
| The dock, for comparison | 13.6 cm | — | — | 9.7 N | 3.5 N s | — | — | 8.2 kg |

![How hard a push tips the staff on three, four or five legs, and three legs folded and open](figures/legs.svg)

*Open build of G1 v1.0, 4.602 kg · Three, four and five legs compared with a simple model. The mechanism drawn here is the first idea, and not that of v1.3-H*

- **The test it has to pass,** on a floor that slopes 3°: lean 12° further than it stands, take a steady push of 5 N at shoulder height, and a knock of 1 N s there, which is 10 N for a tenth of a second. The interlock turns the light off at 12° from plumb, so well before the staff falls.
- **It is less steady than in its dock.** There a steady 9.7 N tips it on the same slope. The dock weighs 8.2 kg. The 12° cut-off and the fall detection stay as they are.
- **It sways a little.** Legs bend. After a touch the staff swings about 3 times a second. While somebody pushes with 5 N it leans 0.2°, which is 1 cm on a wall 3 m away. So the legs are tubes of 5/8 in, 16 mm. Tubes of 12 mm, as in the first version, would sway only 1.6 times a second.

## How it works

- **A collar, clamped on the shaft 12 cm above the tip.** It carries the three hinges and the catch. Below it the shaft stays bare, so the dock, which is 11 cm deep, takes it as before. Nothing is drilled into the carbon tube.
- **A sleeve above it, with a pedal at the back.** Two struts join it to each leg. Push it down from 36 to 20 cm above the staff's tip and the legs swing out by 107°, until they lift that tip 5 mm off the floor. Whoever steps on the pedal stands between the two rear legs, and the third points ahead.
- **A spring inside each leg.** It pulls on a cord that runs over a small pin to the collar, and passes above the hinge at every angle. So it always folds the leg, and a folded leg stays on the shaft until it is pulled sideways with 0.75 times its own weight. The spring is a stock part, [Century 12341](https://www.mwcomponents.com/shop/12341cs), and stays within the greatest load its maker lists.
- **A catch with two steel hooks.** They snap over a pin on the sleeve. The staff's weight pulls them shut. Either one alone is strong enough.

> **A fault in the first version, found while drawing it.** There the hinge, the strut and the sleeve lay in one straight line when folded. That is a **dead point**: a push on the sleeve would only have pressed on the hinge, and no foot could have opened it. Now each leg lies 7 mm outside its hinge, so that a push swings it out from the start. At first the sleeve moves only 2 mm for ten degrees of the legs, and that is why the first push is the hardest.

### Opening: a light push, and then one that lifts

**The feet hang in the air for nearly all of the way.** The push starts at 73 N, which is 7 kg, and gets lighter. Then the feet touch the floor and have to lift the staff: it rises 10 mm for each millimetre of the sleeve. Over the last millimetre or so the pedal therefore needs about 555 N, most of a grown-up's weight. **Or take the staff's weight off with one hand:** lift it by about 13 mm, and a light push closes the catch.

### Folding: lift, then touch

While the staff stands on its feet, a toe cannot open the catch by accident. The hooks have to slip out from over the pin, and for that the sleeve has to go down 0.8 mm first. It takes 652 N on the toe plate. **Lift the staff, and 20 N is enough.** Keep a hand on the staff before you touch the plate: once the catch lets go, nothing holds the staff up.

**The legs fold fast.** Their feet reach about 4 m/s, with 0.4 J each, if only the sleeve's lining slows them. That is enough to hurt a finger between leg and shaft. Keep a foot on the pedal and let it come up slowly. Whether that is easy, or whether it needs a damper, is the first thing to try on a model.

## Is it strong enough?

With the whole staff on one foot, which is worse than just before it tips:

- **Each strut** carries 408 N, one of a pair. Aluminium sheet 12 × 3 mm buckles at about 1,500 N at this length.
- **Each leg** sees 94 MPa where the struts meet it. 6061-T6 yields at 276 MPa.
- **One hook alone** would see about 220 MPa. So it has to be half-hard stainless, which yields at 500 MPa or more, and not the soft kind, at 215.
- **The collar's clamp** holds the staff by friction on the carbon tube. Standing, that is 54 N. A foot that stamps on the pedal at the end of its way puts its whole force there. One M4 screw at 2.5 kN should hold about 2,000 N, by a rule of thumb for clamps. Test it before trusting it, and mark the tube to see if it slips.

## What it changes on the staff

| | Folded | Open |
|---|---:|---:|
| Weight of v1.3-H | 5.47 kg | 5.47 kg |
| Balance point above the tip | 911 mm | 881 mm |
| The legs reach up to | 66 cm | 22 cm |
| Width | 10 cm across | 100 cm |

- **It is heavier than first thought.** The simple model said 423 g, and the drawn parts weigh 721 g: 491 g in the three legs with their springs, 97 g in the sleeve, 130 g in the collar and the catch. Springs wound to order would save 66 g. Low down, the weight helps it stand.
- **Folded legs on a walking staff.** v1.3-H is the version to stand with. The pedal and the toe plate stick out 5 and 6 cm from the axis at shin height, where the shaft has 2.5 cm. They can catch on trousers. v1.3-L has no legs.
- **The cooling collar** begins 3 cm above the folded feet.
- **The floor watch** ([#101](NEAR_GROUND.md#a-floor-watch-for-the-staffs-foot)) fits above them: its band begins 2.5 cm higher. But it would take the open legs for somebody, and keep the light off. A staff with a floor mirror that also stands on legs needs a second table of the empty floor, with the legs in it.
- **The staff's program** does not know the legs. On legs it is neither docked nor held, and no rule is needed for that.
- **Rubber feet,** 22 mm across. On waxed wood or tile they grip at least half of their load, far more than the push that tips the staff, so it tips before it slides.

## Parts and price

About $440 by estimate, and $295 of it for the collar and the three forks, which a machine shop makes. All parts are on the [shopping list](../procurement/master_bom.csv) as options of v1.3-H, with the note not to order them yet. A first model can have the collar and the forks printed in nylon: good enough to try the pedal and the catch with an empty shaft, and not to carry the head.

## Not done, and not proven

- **Nothing is built.** Every number on this page is arithmetic about a hard floor and joints without play, or is measured on the CAD.
- **Play.** Because the staff rises 10 mm for each millimetre of the sleeve, half a millimetre of play in the catch lets it sink by 5 mm.
- **The cord** bends over a 3 mm pin at every use. How long it lasts is not known. When it breaks, a folded leg falls open. Look at it before every walk.
- **Locking when folded.** Only the springs hold the legs to the shaft. A hard knock can make them lift off for a moment.

> **Status:** the drawing and the parts come from `python3 -m cad.tripod`, the forces from `sim/tripod.py`, and the comparison of three, four and five legs from `python3 -m sim legs`.
