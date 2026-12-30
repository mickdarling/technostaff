# Mindscope: the operator's screen

Mindscope shows what the staff sees and does, and takes orders for the picture. It is a page in a browser, served by the staff's own computer. It needs nothing but Python.

**It runs on a simulated staff today.** The same program will run on the real one once drivers exist for its hardware. The page says in its first line which of the two it shows.

```
python3 -m runtime mindscope            then open http://127.0.0.1:8765
python3 -m mindscope status             the same facts in a terminal, from a console that is already running
```

## What it may do, and what it may not

| It may | It may not |
|---|---|
| Make the picture black, and take that back | Arm the laser. That needs the key on the staff |
| Aim the beam, choose the mode, edit the map | Clear a fault, or change a limit of the interlock board |
| Start and stop a calibration, once a person has armed the laser | Mark a bench test as passed. It takes the reading; the program judges it |

The *Go dark* button is a courtesy, not the emergency stop. It goes through the browser, the network and the staff's program, and any of them can hang. The red button on the staff goes through none of them. [ELECTRICAL_AND_HARNESS.md](ELECTRICAL_AND_HARNESS.md#1-the-laser-chain) has its circuit.

## The pages

**Live.** The interlock's state and any fault with the way to clear it. Eye safety, battery, dock and heat. The room from above with the beam, the people, and the space that is kept dark round each head. The picture tile by tile, coloured by who sees it. The eye-safety number is a calculation until someone has measured the beam, and the page says so.

On the simulated staff there is one more panel, *Hands*. It turns the key, presses the stop button, sends a visitor to the staff and breaks any part of the interlock chain. A real staff has no such panel, and the requests behind it do not exist there.

**Room and scenes.** Click the map to aim. Add windows and doors as rectangles on a wall. Each surface has one of three uses:

| Use | Meaning |
|---|---|
| `picture` | The virtual scene shows here |
| `plain` | Dim, even light and no picture |
| `never` | No light at all: doors, mirrors, real windows with people behind them |

A smaller surface wins over the wall it lies on, and `never` wins over everything. To show the scene only inside a window frame, set the wall to `plain` and add a `picture` rectangle.

*Mode* switches between a window for each person and a background for one film camera.

*Full detail* chooses which part of the picture is drawn in full: all of it, where someone looks, what the scene has to look at, or the last two weighed against each other. The rest is drawn with a quarter of the detail along each side, and appears dimmed among the tiles on the live page. That is the software half of the [steered second projector](FOVEATED_PROJECTION.md). The page also says how far its mirror would have to turn. **No such projector is built, and the staff's cameras see only which way a head is turned.** So *where someone looks* needs a larger part than the narrow picture has, and the page says that too. Steer by what there is to see.

A *scene* stores the map, the mode, the sharing rule, the steering and the aim under a name.

**Calibration.** Starts the room scan and shows its progress. The laser has to be on, so a person has to stand at the staff. If the scan fails or is stopped, the old profile stays in use.

**Bench tests.** The hand tests from [issue #6](https://github.com/mickdarling/technostaff/issues/6) and the stages after it, one at a time, with their pass marks. Two books are kept:

- *Real measurements* go to `bench.json`. A stage opens when every gate of the stage before it has passed. The first stage also releases the money for the machined parts.
- *Practice* goes to `practice.json`. It never releases anything.

Every result is stored at once, with name and time. A failed test stays on record when it is repeated. A check sum shows whether someone edited the file. It is not a signature: whoever can edit the file can also compute a new sum.

**Log.** The last 40 events.

## Who can reach it

Only programs on the same computer. The server listens on 127.0.0.1 and has no setting for anything else. To use it from another computer, go through SSH:

```
ssh -L 8765:127.0.0.1:8765 staff
```

There is no login. Everybody with an account on the staff's computer can give orders, and so can every program that runs there. Web pages from elsewhere cannot: the server checks the name it is called by, wants a header that other sites may not send, and refuses orders from any other origin.

## Requests

Answers are JSON unless noted. Refusals have a 4xx code and `{"error": "..."}`. Orders need the headers `X-Mindscope: 1` and `Content-Type: application/json`.

```
curl -s http://127.0.0.1:8765/api/v1/status
curl -s -X POST -H 'X-Mindscope: 1' -H 'Content-Type: application/json' -d '{"dark": true}' http://127.0.0.1:8765/api/v1/dark
```

| Request | What it does | Body |
|---|---|---|
| `GET /api/v1` | This list |  |
| `GET /api/v1/status` | Everything at this moment: interlock, laser, eye safety, heat, battery, sway, picture, map |  |
| `GET /api/v1/history` | Temperatures, charge and power once a second, for the last 15 minutes |  |
| `GET /api/v1/sway` | Lean of the staff in mrad, 20 times a second, for the last 20 seconds |  |
| `GET /api/v1/faults` | Every fault the interlock board knows, and what clears it |  |
| `GET /api/v1/pictures/{name}` | A drawing: room, raster, temperatures, charge or sway |  |
| `POST /api/v1/dark` | Black picture on request, or no longer. It is not the emergency stop: that is the red button | `dark`: true for black |
| `POST /api/v1/mode` | A window for each person, or a background for one film camera | `mode`: personal or camera |
| `POST /api/v1/rule` | How two people share a wall | `rule`: seam: a soft edge between two people's windows; lock: one person has a whole wall at a time |
| `POST /api/v1/steer` | Which part of the picture gets full detail | `steer`: off: all of it; gaze: where someone looks; detail: what the scene has to look at; hybrid: both, weighed |
| `POST /api/v1/aim` | Turn the beam to a place in the room | `x`: x in metres from the staff's foot<br>`y`: y in metres from the staff's foot<br>`z`: z in metres from the staff's foot |
| `POST /api/v1/follow` | Let the beam go where one person looks | `person`: the person's number, or null to stop |
| `GET /api/v1/room` | All surfaces with their corners in metres |  |
| `PUT /api/v1/room/surfaces/{name}` | A window, door or frame on a wall; or a new use for something that is there | `use`: picture, plain (light, no picture) or never<br>`on` (optional): the wall it lies on. Leave it out to change only the use<br>`left` (optional): metres from the wall's left end, seen from inside<br>`bottom` (optional): metres above the wall's lower edge<br>`width` (optional): metres<br>`height` (optional): metres |
| `DELETE /api/v1/room/surfaces/{name}` | Forget a surface |  |
| `GET /api/v1/scenes` | Names of the stored scenes. A scene is the map, the mode, the sharing rule, the steering and the aim |  |
| `PUT /api/v1/scenes/{name}` | Store what is set now under this name |  |
| `POST /api/v1/scenes/{name}/use` | Go back to a stored scene |  |
| `DELETE /api/v1/scenes/{name}` | Delete a stored scene |  |
| `GET /api/v1/calibration` | State, progress and result of the calibration |  |
| `POST /api/v1/calibration` | Scan the room and measure how the staff was built. The laser has to be on already | `full`: all 60 directions with full pattern times; otherwise 18, quickly |
| `DELETE /api/v1/calibration` | Stop a running calibration. The old profile stays |  |
| `GET /api/v1/bench` `?book=real` or `practice` | The hand tests with their pass marks and results |  |
| `POST /api/v1/bench/{book}/records` | Store one result. The program decides whether it passed | `step`: the step's id, for example R4-100<br>`value`: yes/no, number or text<br>`operator`: who did the test<br>`note` (optional): anything worth keeping |
| `GET /api/v1/bench/{book}/artifact` | The sealed record file, as it is on the disk |  |
| `GET /api/v1/bench/{book}/page` | The protocol with its results as Markdown |  |
| `GET /api/v1/simulator/faults` | Faults that can be tried on the simulated staff. Simulated staff only |  |
| `POST /api/v1/simulator` | A person's hands and the world, for the simulated staff. Simulated staff only | `key` (optional): the three-position key<br>`stop_pressed` (optional): the red button<br>`cover_on` (optional): the head's cover<br>`filter_in` (optional): the grey filter in the beam<br>`falling` (optional): the staff falls over<br>`docked` (optional): standing on its dock<br>`blind` (optional): all cameras covered<br>`hot` (optional): more than twice the usual heat<br>`visitor` (optional): somebody walks up to the staff and away<br>`charge` (optional): charge of the battery<br>`break_part` (optional): a fault from /simulator/faults<br>`mend` (optional): true repairs everything |

Places are in metres. The origin is the staff's foot, x points east, y north and z up, as the staff stood at its calibration.

## How it is built

| File | What it holds |
|---|---|
| `mindscope/console.py` | What the operator can see and do. One thread owns the staff; orders wait for a gap between two of its steps |
| `mindscope/api.py` | The table of requests, and one function from a request to an answer |
| `mindscope/server.py` | The network part, on Python's own HTTP server |
| `mindscope/draw.py` | The map and the charts as SVG, drawn on the server |
| `mindscope/static/` | The page. It shows what the server says and decides nothing |
| `mindscope/__main__.py` | The inspector for the terminal |

The tests send real requests over HTTP. They also run the page's script against a small stand-in for a browser page. **Nobody has looked at the page in a browser yet.** Its drawings have been looked at, as separate files.
