"""The number tables of the two Phase 3 documents, built from ``holodeck.json``.

``python3 -m sim holodeck --tables`` prints them. A test checks that every row
appears in the documents, so a changed number cannot be missed.
"""

from __future__ import annotations


def _table(head: list[str], rows: list[list[str]]) -> list[str]:
    line = "| " + " | ".join(head) + " |"
    return [line, "|" + "---|" * len(head), *("| " + " | ".join(r) + " |" for r in rows)]


def percent(share: float) -> str:
    """A hit rate a person can read; zero hits is a limit of the test, not a promise."""
    if share == 0:
        return "none seen"
    value = 100 * share
    return f"{value:.0f}%" if value >= 10 else f"{value:.1f}%" if value >= 0.1 else "under 0.1%"


def comparison(optics: dict) -> list[str]:
    rows = []
    for key, o in optics["options"].items():
        inset = o.get("inset")
        w, h = o["field_deg"]
        name = f"**{o['label']}**" if key == "a_4k" else o["label"]
        ppd = f"{o['nominal_ppd']:.0f} / **{o['effective_ppd_3m']:.0f}**"
        if inset:
            ppd += f"; inset {inset['nominal_ppd']:.0f} / **{inset['effective_ppd_3m']:.0f}**"
        rows.append([name, ppd, f"{w:.0f}° × {h:.0f}°", f"{o['pixels'][0]:,} × {o['pixels'][1]:,}",
                     f"{o['effective_megapixels']:.1f}"])
    return _table(["Crown", "Pixels per degree at 3 m, sent / **seen**", "Picture", "Pixels sent",
                   "Megapixels seen"], rows)


def costs(optics: dict) -> list[str]:
    rows = []
    for key, o in optics["options"].items():
        name = f"**{o['label']}**" if key == "a_4k" else o["label"]
        guess = "about " if key in ("a_scan", "a_scan_fine", "c") else ""
        rows.append([name, f"{o['lumens']:,.0f} lm", f"{o['lux_3m']:.0f} lux", f"{o['engine_watts']:g} W",
            f"{o['compute_watts']:.0f} W", f"{o['air']['litres_per_s']:.1f} L/s",
            f"{guess}{o['crown_mm']:.0f} mm", f"${round(o['usd'], -1):,.0f}"])
    return _table(["Crown", "Light", "On the wall", "Engines, all heat in the head", "Computer",
                   "Air for a 10 °C rise", "Crown diameter", "Engines and what they need"], rows)


def distances(optics: dict) -> list[str]:
    names = {"scanner": "Gen 1 laser scanner", "4k_refocused": "4K DLP, refocused on each wall",
             "4k_fixed_at_3m": "4K DLP, focus left at 3 m"}
    table = optics["ppd_by_distance"]
    zs = list(table["scanner"])
    return _table(["Pixels per degree seen", *(f"{float(z):g} m" for z in zs)],
                  [[names[k], *(f"{v:.0f}" for v in row.values())] for k, row in table.items()])


def budget(antimap: dict) -> list[str]:
    radii, predicted = antimap["mask_radius_mm"], antimap["predicted_radius_mm"]
    columns = list(next(iter(radii.values())))
    rows = []
    for loop, row in radii.items():
        rows.append([f"**{loop}**", *(f"{row[c]:.0f}" for c in columns),
                     f"**{predicted[loop]['10 m/s2']:.0f}**", f"**{predicted[loop]['30 m/s2']:.0f}**"])
    return _table(["Loop", *columns, "Predicted, 10 m/s²", "Predicted, 30 m/s²"], rows)


def hit_rates(study: dict) -> list[str]:
    rows = []
    shown = ("5 ms", "10 ms", "20 ms", "30 ms")
    for kind, name in (("no prediction", "where the eye was"), ("predicted", "**where it will be**")):
        for rate, line in study["sweep"][kind].items():
            rows.append([name, rate, *(percent(line[t]) for t in shown)])
    return _table(["Mask goes", "Tracker", *(f"{t} latency" for t in shown)], rows)


def scenarios(study: dict) -> list[str]:
    cases = list(next(iter(study["scenarios"].values())))
    return _table(["Movement", *cases], [[name[0].upper() + name[1:], *(percent(row[c]) for c in cases)]
                                         for name, row in study["scenarios"].items()])


def loops(antimap: dict, study: dict) -> list[str]:
    needed, designs = study["radius_for_99.9_percent_mm"], antimap["loops_ms"]
    columns = [list(stages.items()) for stages in designs.values()]
    rows = [["Find heads, or eyes" if stage.startswith("find") else stage[0].upper() + stage[1:],
             *(f"{column[n][1]:g}" for column in columns)]
            for n, (stage, _) in enumerate(columns[0]) if stage != "total"]
    rows.append(["**Total**", *(f"**{stages['total']:.0f}**" for stages in designs.values())])
    rows.append(["**Mask radius that covers the eye 99.9% of the time**",
                 *(f"**{needed[name]:.0f} mm**" for name in designs)])
    return _table(["Worst case, ms", *designs], rows)


def lags(study: dict) -> list[str]:
    row = study["radius_by_projector_lag_mm"]
    needed = [f"{radius:.0f} mm" for radius in row.values()]
    return _table(["Projector lag at 4K, 60 Hz", *row], [["Mask radius needed", *needed]])


def cameras(antimap: dict) -> list[str]:
    return _table(["Distance", "Pupil on the sensor", "Error across the beam (1σ)", "Error in range (1σ)"],
                  [[f"{float(z):g} m", f"{c['pupil_px']:.1f} pixels", f"{c['sigma_3d_mm']:.1f} mm",
                    f"{c['range_sigma_mm']:.0f} mm"] for z, c in antimap["camera"].items()])


def all_tables(result: dict) -> dict[str, dict[str, list[str]]]:
    """Document name -> table name -> Markdown lines."""
    optics, antimap, study = result["optics"], result["antimap"], result["study"]
    return {
        "HOLODECK_HIRES.md": {"comparison": comparison(optics), "costs": costs(optics),
                              "distances": distances(optics)},
        "EYE_SAFE_ANTIMAP.md": {"cameras": cameras(antimap), "budget": budget(antimap),
                                "loops": loops(antimap, study), "lags": lags(study),
                                "hit rates": hit_rates(study),
                                "scenarios": scenarios(study)},
    }
