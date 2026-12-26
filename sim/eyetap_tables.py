"""The number tables of docs/EYETAP_COAXIAL.md, built from ``eyetap.json``.

``python3 -m sim eyetap --tables`` prints them; a test checks them against the page.
"""

from __future__ import annotations

from .eyetap import HOT_BACK
from .holodeck_tables import _table


def times(x: float) -> str:
    """A ratio with as many digits as it deserves."""
    return "under 0.01×" if x < 0.01 else f"{x:.2f}×" if x < 1 else f"{x:.1f}×" if x < 10 else f"{x:,.0f}×"


def share(x: float) -> str:
    return "under 0.1%" if x < 0.001 else f"{100 * x:.1f}%" if x < 0.01 else f"{100 * x:.0f}%"


def diverters(light: dict) -> list[str]:
    rows = []
    for key, one in light["gen1"].items():
        two = light["gen2"][key]
        name = f"**{one['name']}**" if key == "hot_nir" else one["name"]
        out = share(one["out"]) if "out" in one else "100%"
        wall = f"{one['lux_3m']:.1f} / {two['lux_3m']:.0f} lux"
        if "electrons" in one:
            rows.append([name, out, wall, share(one["back"]), f"{one['electrons']:.0f} / {two['electrons']:,.0f}",
                         f"{one['snr']:.1f} / {two['snr']:.0f}"])
        else:
            back = f"{share(HOT_BACK)} of the infrared, {share(one['back'])} with crossed films"
            rows.append([name, out, wall, back, "sees eyes, not the picture", "—"])
    return _table(["Diverter", "Picture light let out", "On the wall at 3 m, Gen 1 / Gen 2",
                   "Light from a matt wall that reaches the camera",
                   "Electrons per pixel per frame, Gen 1 / Gen 2", "Signal to noise, one frame"], rows)


def stray(light: dict) -> list[str]:
    rows = []
    for key, one in light["gen1"].items():
        if "stray" not in one:
            continue
        s = one["stray"]
        parts = [times(s[k]) if k in s else "—" for k in ("trap", "plate dust")]
        beyond = times(s["mirror dust"] + s["window dust"]) if "mirror dust" in s else times(s["total"])
        rows.append([one["name"], *parts, beyond, f"**{times(s['total'])}**", times(one["stray_dusty"]),
                     f"{one['snr_ceiling']:.0f}"])
    return _table(["Gen 1, camera sees the picture", "Trap", "Dust on the diverter", "Dust on mirror and window",
                   "**All stray light, wiped clean**", "Left dusty",
                   "Best signal to noise after any averaging"], rows)


def aim(parallax: dict) -> list[str]:
    rows = []
    for z, by_error in parallax["aim_miss_mm"].items():
        near, blind = by_error["200"], parallax["no_range_miss_mm"][z]
        rows.append([f"{float(z):g} m", *(f"{near[b]:.1f}" for b in near),
                     *(f"{blind[b]:.1f}" for b in ("2", "35"))])
    offsets = list(next(iter(parallax["aim_miss_mm"].values()))["200"])
    names = ["0 mm (EyeTap)" if b == "0" else f"{b} mm" for b in offsets]
    return _table(["Eye at", *names, "2 mm, no range at all", "35 mm, no range at all"], rows)


def masks(parallax: dict) -> list[str]:
    table = parallax["mask_mm"]["where it will be"]["1"]
    errors = list(next(iter(table.values())))
    rows = [[f"{float(z):g} m", *(f"{row[e]['offset']:.0f} / **{row[e]['eyetap']:.0f}**" for e in errors)]
            for z, row in table.items()]
    return _table(["Eye at", *(f"range wrong by {e} mm" if e != "0" else "range exact" for e in errors)], rows)


def speeds(parallax: dict) -> list[str]:
    rows = []
    for kind, name in (("where it was", "where the eye was"), ("where it will be", "**where it will be**")):
        for z in ("1", "3"):
            cells = [parallax["mask_mm"][kind][v][z]["100"] for v in parallax["mask_mm"][kind]]
            rows.append([name, f"{z} m", *(f"{c['offset']:.0f} / **{c['eyetap']:.0f}**" for c in cells)])
    return _table(["Mask goes", "Eye at", *(f"{v} m/s" for v in parallax["mask_mm"]["where it was"])], rows)


def tracking(study: dict) -> list[str]:
    rows = []
    for loop, groups in study.items():
        for group, got in groups.items():
            errors = list(got["side"])
            rows.append([loop.replace("Bought parts, ", ""), group, f"{got['pair']:.0f} mm",
                         *(f"{got['side'][e]:.0f} / **{got['eyetap'][e]:.0f}** mm" for e in errors)])
    return _table(["Loop", "People at", "Phase 3 pair",
                   *(f"One camera, range wrong by {e} mm" if e != "0" else "One camera, range exact"
                     for e in errors)], rows)


def glow(pupil: dict) -> list[str]:
    table = pupil["glow_by_separation"]
    zs = list(next(iter(table.values())))
    names = {"18": "18 mm: this design", "35": "35 mm: beside the lens housing",
             "120": "120 mm: the far camera of the Phase 3 pair", "230": "230 mm: the camera ring below the head"}
    return _table(["Lamp to camera", *(f"{float(z):g} m" for z in zs)],
                  [[names[s], *(share(row[z]) for z in zs)] for s, row in table.items()])


def pupils(pupil: dict) -> list[str]:
    rows = []
    for z, row in pupil["coaxial"].items():
        four, six = row["4 mm"], row["6 mm"]
        rows.append([f"{float(z):g} m", f"{four['pixels']:.1f}", f"{four['snr']:.0f}", f"**{six['snr']:.0f}**",
                     f"{pupil['dusty'][z]:.1f}", f"{pupil['gen2'][z]:.0f}", f"{pupil['beside'][z]:.0f}"])
    return _table(["Eye at", "Pupil area in pixels", "Gen 1, 4 mm pupil", "Gen 1, 6 mm pupil",
                   "4 mm, optics dusty", "Gen 2, 4 mm pupil", "4 mm, camera beside the lens"], rows)


def surfaces(result: dict) -> list[str]:
    def cell(v: float) -> str:
        return "black" if v < 0.01 else f"{v:.1f}"

    return _table(["Surface", "Ordinary splitter", "Polarising, crossed", "Polarising with quarter-wave plate"],
                  [[name, *(cell(row[k]) for k in ("plain", "crossed", "quarter_wave"))]
                   for name, row in result.items()])


def heads(gen2: dict) -> list[str]:
    rows: dict[str, list[str]] = {}
    columns: list[str] = []
    for name, got in gen2.items():
        lens, pupil = name.split(", ")
        if lens not in columns:
            columns.append(lens)
        w, h = got["plate_mm"]
        rows.setdefault(pupil, [f"{pupil[0].upper()}{pupil[1:]}", f"{got['distance_mm']:.0f} mm",
                                f"{w:.0f} × {h:.0f} mm"]).append(f"{got['diameter_mm']:.0f} mm")
    return _table(["LG lens", "Pupil to diverter", "Glass needed", *(f"Head, {c}" for c in columns)],
                  list(rows.values()))


def all_tables(result: dict) -> dict[str, list[str]]:
    """Table name -> Markdown lines."""
    optics = result["optics"]
    return {
        "diverters": diverters(optics["light"]), "stray": stray(optics["light"]),
        "surfaces": surfaces(optics["surfaces"]), "aim": aim(optics["parallax"]),
        "masks": masks(optics["parallax"]), "speeds": speeds(optics["parallax"]),
        "tracking": tracking(result["study"]), "glow": glow(optics["pupil"]), "pupils": pupils(optics["pupil"]),
        "heads": heads(optics["gen2_head"]),
    }
