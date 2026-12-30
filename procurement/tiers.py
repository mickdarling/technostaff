"""What to buy for the living-room demo: small, medium and large, for every dear part. Nothing here is the staff.

``python3 -m procurement --write`` makes one cart for each size (``orders/demo_tier_*.csv``) and the tables of
``TIERS_SML.md`` from this file. The figures of projectors and trackers come from ``runtime/demo_rig.py``, so the
page and the program cannot disagree.
"""

from __future__ import annotations

import csv
import io
import math
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal

from mapping.webcam_eye_tracker import TELLS_WHEN, TRACKERS, Audience, SyntheticTracker, Traits
from runtime.demo_rig import SPARE, TIERS, UNMEASURED, DemoRig, Tier

from . import master
from .master import usd

CHECKED = "2026-12-30"
SIZES = ("small", "medium", "large")
CATEGORIES = ("Projector", "Room-mapping camera", "Eye-tracking camera", "Compute", "Pan-tilt mount",
              "Safety interlock and light meter", "Stand, cables and marks", "Filming")
BASES = {"page": "seen on the seller's own page", "search": "seen only in search results or on another site",
         "own": "you have it"}
NEEDS = {"cart": "needed", "option": "optional"}


@dataclass(frozen=True)
class Item:
    """One thing on a cart."""

    category: str
    name: str
    maker: str
    mpn: str
    vendor: str
    sku: str
    url: str
    price: Decimal
    basis: str
    stock: str
    note: str = ""


def _item(category: int, name: str, maker: str, mpn: str, vendor: str, sku: str, url: str, price: str, basis: str,
          stock: str, note: str = "") -> Item:
    return Item(CATEGORIES[category], name, maker, mpn, vendor, sku, url, Decimal(price), basis, stock, note)


def _staff(category: int, part_id: str, note: str) -> Item:
    """A line of the staff's own shopping list, at its price there."""
    x = next(x for x in master.lines() if x.part_id == part_id)
    return Item(CATEGORIES[category], x.description, x.manufacturer, x.mpn, x.vendor, x.vendor_sku or x.mpn, x.url,
                x.unit_usd, "page" if x.price_basis == "listed" else "search", f"lead time {x.lead_time}",
                f"{note} The same line as {part_id} on the staff's wave {x.wave} list: buy it once.")


def items() -> dict[str, Item]:
    return {
        # --- projectors
        "hd146x": _item(
            0, "1080p home projector, 3,600 lm, throw 1.47 to 1.62", "Optoma", "HD146X", "Newegg", "0FC-000A-00477",
            "https://www.newegg.com/optoma-hd146x-dlp/p/0FC-000A-00477", "569.00", "search", "not stated",
            "Sold and shipped by Newegg, said the search. Best Buy no longer has it. No page states its risk group: "
            "read the label."),
        "gt2400hdr": _item(
            0, "1080p laser projector, short throw 0.496, 4,200 lm", "Optoma", "GT2400HDR", "P.C. Richard & Son",
            "GT2400HDR", "https://www.pcrichard.com/optoma-short-throw-full-hd-laser-projector-black/GT2400HDR.html",
            "1299.99", "page", "special order, may take several weeks",
            "No page states its laser class or risk group: read the label."),
        "titan": _item(
            0, "4K RGB laser projector, 5,105 lm measured, throw 0.98 to 2.0, lens shift", "XGIMI", "TITAN Noir Max",
            "XGIMI US store", "TITAN Noir Max", "https://us.xgimi.com/products/titan-noir-max", "4499.00", "page",
            "ships in 1 to 3 days",
            "No page states its laser class or risk group: ask XGIMI in writing before paying."),
        # --- cameras
        "c920x": _item(
            1, "Webcam, 1080p30, 78 degrees corner to corner", "Logitech", "960-001335", "Amazon", "C920x",
            "https://shopsavvy.com/products/logitech-c920x-webcam", "69.50", "search", "not stated",
            "From another seller on Amazon, by a price-comparison page. For the scan, and afterwards as the guard that "
            "looks along the beam."),
        "b0332_room": _item(
            1, "USB camera board, global shutter, mono, 1280 x 800 at 100 Hz, 70 degrees across", "Arducam", "B0332",
            "RobotShop", "RB-Adu-256",
            "https://www.robotshop.com/products/arducam-120fps-global-shutter-usb-camera-board-1mp-ov9281-uvc-m12-lens",
            "63.12", "page", "on backorder, no date", "A bare board: it needs a small box or a printed case."),
        "d455_room": _item(
            1, "Depth camera, global shutter, 87 degrees across", "RealSense", "D455", "RealSense store", "D455",
            "https://store.realsenseai.com/buy-realsense-depth-camera-d455.html", "499.00", "page",
            "in stock, ships in 2 business days", "A tariff surcharge comes on top; the page does not say how much."),
        "c922": _item(
            2, "Webcam, 720p at 60 Hz, 78 degrees corner to corner", "Logitech", "C922 Pro Stream", "Logitech", "C922",
            "https://www.logitech.com/en-us/shop/p/c922-pro-stream-webcam", "119.99", "page", "in stock",
            "Not needed if your laptop's own camera can stand under the picture and face the sofa."),
        "b0332_eyes": _item(
            2, "The same camera board again, for the eyes", "Arducam", "B0332", "RobotShop", "RB-Adu-256",
            "https://www.robotshop.com/products/arducam-120fps-global-shutter-usb-camera-board-1mp-ov9281-uvc-m12-lens",
            "63.12", "page", "on backorder, no date",
            "It has no infrared filter, so a rated infrared lamp could light the face unseen."),
        "d455_eyes": _item(
            2, "The same depth camera again, for the eyes: two lenses, 848 x 480 at 90 Hz", "RealSense", "D455",
            "RealSense store", "D455", "https://store.realsenseai.com/buy-realsense-depth-camera-d455.html", "499.00",
            "page", "in stock, ships in 2 business days",
            "Its library comes ready-made for Linux and Windows, not for the Mac. A tariff surcharge comes on top."),
        "vive": _item(
            2, "Tracker worn on a cap", "HTC", "VIVE Tracker 3.0", "Target", "A-86077481",
            "https://www.target.com/p/htc-vive-tracker-3-0/-/A-86077481", "159.99", "page", "in stock",
            "Another way to 5 x 5 m without a camera: needs SteamVR on a PC and a small bridge to OSC."),
        "vive_base": _item(
            2, "Base station for it, two are needed", "HTC", "99HATV000-00", "Target", "A-1009715695",
            "https://www.target.com/p/htc-vive-steamvr-base-station-2-0/-/A-1009715695", "249.99", "page", "in stock"),
        # --- compute
        "own": _item(3, "Your own Mac or Linux computer", "-", "-", "Yours", "-", "", "0.00", "own", "there",
                     "It must have a free HDMI or USB-C port."),
        "mac_mini": _item(
            3, "Mac mini M6, 16 GB, 256 GB, three displays", "Apple", "Mac mini (M6, 2026)", "Apple", "Mac mini M6",
            "https://www.apple.com/mac-mini/specs/", "899.00", "search", "not stated",
            "Only if your own computer must stay free. The price is from a news page."),
        "gpu_pc": _item(
            3, "PC with GeForce RTX 5070 Ti, Ryzen 7 9700X, 32 GB, 2 TB", "Gigabyte", "Aorus Prime 5", "Newegg",
            "Aorus Prime 5",
            "https://www.tomshardware.com/pc-components/this-discounted-gaming-desktop-comes-with-an-rtx-5070-ti-32gb"
            "-of-ddr5-and-2tb-of-storage-for-just-usd2-199-amd-ryzen-7-9700x-gigabyte-aorus-build-now-usd300-off",
            "2445.99", "search", "not stated",
            "Buy it last. The demo draws on the processor today, so this card would stand idle until the drawing has "
            "moved to it. No GeForce card can be locked to a film camera's clock."),
        # --- moving the sharp picture
        "servo": _item(4, "Servo, 5 V, 4,096 steps a turn", "ROBOTIS", "902-0163-000", "ROBOTIS US", "XL330-M288-T",
                       "https://www.robotis.us/dynamixel-xl330-m288-t/", "27.49", "page",
                       "in stock; nothing is shipped before January 4", "Never connect it to 12 V."),
        "servo_usb": _item(4, "USB adapter for the servos", "ROBOTIS", "902-0132-000", "ROBOTIS US", "U2D2",
                           "https://www.robotis.us/u2d2/", "36.92", "page",
                           "in stock; nothing is shipped before January 4"),
        "servo_hub": _item(4, "Power board for the servos", "ROBOTIS", "902-0145-001", "ROBOTIS US", "U2D2 Power Hub",
                           "https://robotis.us/products/u2d2-power-hub-board-set", "21.85", "page",
                           "in stock; nothing is shipped before January 4"),
        "servo_hinge": _item(4, "Hinge frames, 4", "ROBOTIS", "903-0302-000", "ROBOTIS US", "FPX330-H101",
                             "https://robotis.us/products/fpx330-h101-4pcs-set", "11.27", "page",
                             "in stock; nothing is shipped before January 4"),
        "servo_side": _item(4, "Side frames, 4", "ROBOTIS", "903-0300-000", "ROBOTIS US", "FPX330-S102",
                            "https://www.robotis.us/fpx330-s102-4pcs-set/", "10.01", "page",
                            "in stock; nothing is shipped before January 4",
                            "Nobody was seen building a pan and tilt from these frames. A printed bracket is the "
                            "fallback."),
        "servo_supply": _item(4, "Power supply, 5 V 10 A", "Adafruit", "658", "Adafruit", "658",
                              "https://www.adafruit.com/product/658", "29.95", "page", "in stock",
                              "Its plug does not fit the power board: use the screw terminals."),
        "mirror": _item(
            4, "First-surface mirror, 152 x 152 x 3 mm", "First Surface Mirror", "152 x 152 mm, 3 mm",
            "First Surface Mirror", "6 x 6 inch, 1/8 inch",
            "https://www.firstsurfacemirror.com/product/152mm-x-152mm-6-x-6-glass-first-surface-mirror/", "20.00",
            "page", "in stock", "The page was last changed in 2016: ask for the price first."),
        "grey_210": _item(4, "Grey filter 0.6, sheet 21 x 24 inch", "LEE", "210S", "LEE Filters Direct USA", "210S",
                          "https://usa.leefiltersdirect.com/products/210-6nd", "12.00", "page", "in stock",
                          "In front of the narrow projector, with an air gap. Feel it after ten minutes."),
        "grey_298": _item(4, "Grey filter 0.15, sheet 21 x 24 inch", "LEE", "298S", "Unique Photo", "298S",
                          "https://leefilters.com/colour/298-0-15nd/", "13.00", "search", "1 to 3 weeks",
                          "The link shows the filter; the price is the shop's, by a search."),
        "pan_tilt": _item(
            4, "Pan-tilt head for 10 kg, by RS-485", "Salrayworks", "MT-PT60B", "AVLGear", "MT-PT60B",
            "https://avlgear.com/products/salrayworks-mt-pt60b-indoor-pan-tilt-head", "2599.00", "page", "in stock",
            "Its speed is not stated. No program here drives it. Ask about the protocol before paying."),
        # --- stopping the light, and measuring it
        "foam": _item(5, "Black foam board, 20 x 28 inch, to hold in front of the lens", "up&up", "20 x 28 in",
                      "Target", "A-89450625",
                      "https://www.target.com/p/20-34-x28-34-foam-presentation-board-black-up-38-up-8482/-/A-89450625",
                      "3.99", "page", "not stated", "For seconds only: a dark board near a bright lens gets hot."),
        "lux_cheap": _item(5, "Lux meter with a separate sensor, to 50,000 lux", "Senit", "LX1010B",
                           "Holland Computers", "LX1010B", "https://shop.hollandcomputers.com/?p=391", "23.42", "page",
                           "3 in stock", "Holds against the dark patch: it must read what it reads with the lens "
                           "covered. Also matches two projectors."),
        "paddle": _item(5, "Mains switch with a large stop paddle, two outlets", "POWERTEC", "72009", "POWERTEC",
                        "72009", "https://powertecproducts.com/72009-dual-outlet-safety-paddle-switch-for-router-table"
                        "-120v-15a-1hp", "35.99", "page", "in stock",
                        "The last resort: it stops the projector's fan too."),
        "lux_good": _item(5, "Lux meter, 0.01 lux steps, colour and cosine corrected", "Extech", "LT300", "Extech",
                          "LT300", "https://www.extech.com/products/lt300/", "244.00", "page", "not stated"),
        "stop_button": _staff(5, "stop_button", "Emergency stop for the interlock."),
        "relay": _staff(5, "relay", "Safety relay for the interlock."),
        "power_meter": _staff(5, "power_meter", "Only for a laser above Class 2. Ask for a week's rent first."),
        # --- the small things
        "stand": _item(6, "Projector stand with a tray, 0.72 to 1.13 m high, holds 9 kg", "Gator", "GFWLAPTOP1500",
                       "Markertek", "GTR-LAPTOP1500", "https://www.markertek.com/product/gtr-laptop1500/gator-"
                       "gfwlaptop1500-laptop-projector-tripod-stand-with-height-tilt-adjustment", "54.99", "page",
                       "in stock, about 6 business days",
                       "A tray, because no thread for a tripod was found on these projectors."),
        "mini_tripod": _item(6, "Mini tripod for a webcam, 1/4 inch thread", "MEE audio", "Mini Tripod", "Target",
                             "A-1001294327", "https://www.target.com/p/mee-audio-lightweight-folding-mini-tripod-for-"
                             "webcams-and-cameras/-/A-1001294327", "9.99", "page", "in stock"),
        "hdmi": _item(6, "HDMI cable, 15 ft, certified for 18 Gbit/s", "Monoprice", "Certified Premium, 15 ft",
                      "Target", "A-76740961", "https://www.target.com/p/product/-/A-76740961", "17.62", "page",
                      "in stock"),
        "usb_hdmi": _item(6, "USB-C to HDMI adapter, 4K at 60 Hz", "Plugable", "USBC-HDMI", "Plugable", "USBC-HDMI",
                          "https://plugable.com/products/usbc-hdmi", "19.99", "page", "in stock",
                          "Only if the computer has no HDMI port."),
        "usb_long": _item(6, "USB 3 cable with a booster, 5 m", "Monoprice", "USB 3.0 Active Extension, 5 m",
                          "Target", "A-77578596", "https://www.target.com/p/product/-/A-77578596", "23.83", "page",
                          "in stock", "One buyer's webcam did not work on it, two did: keep the receipt."),
        "tape": _item(6, "Painter's tape, 48 mm x 55 m", "Scotch-Blue", "Original, 1.88 in x 60 yd", "Target",
                      "A-13805472", "https://www.target.com/p/scotch-blue-original-multi-surface-painter-39-s-tape-1-88"
                      "-39-39-x-60yd/-/A-13805472", "7.79", "page", "in stock"),
        "distance": _item(6, "Laser distance meter, 1.6 mm", "Bosch", "GLM100-23", "ToolUp", "GLM100-23",
                          "https://toolup.com/products/bosch-glm100-23-blaze-100-ft-laser-measure-red-2", "32.99",
                          "page", "in stock", "A tape measure does it too."),
        "screen": _item(6, "Pull-down screen, matt white, about 2 m wide", "Karl Home", "100 in, 4:3", "Target",
                        "A-1007506375", "https://www.target.com/p/karl-home-100-in-manual-pull-down-wall-projection-"
                        "screen/-/A-1007506375", "76.99", "page", "in stock", "Only if the wall is dark or rough."),
        # --- filming
        "jetset": _item(7, "Camera tracking on an iPhone, with genlock, one month", "Lightcraft", "Jetset Cine",
                        "Lightcraft", "Jetset Cine", "https://www.provideocoalition.com/jetset/", "80.00", "search",
                        "a subscription", "The price is from a review of 2025. No program here reads it yet."),
    }


Row = tuple[str, int, str]  # item, how many, needed or optional
CARTS: dict[str, tuple[Row, ...]] = {
    "small": (("hd146x", 1, "cart"), ("c922", 1, "cart"), ("own", 1, "cart"), ("foam", 1, "cart"),
              ("stand", 1, "cart"), ("mini_tripod", 1, "cart"), ("hdmi", 1, "cart"), ("usb_long", 1, "cart"),
              ("tape", 1, "cart"), ("c920x", 1, "option"), ("usb_hdmi", 1, "option"), ("distance", 1, "option"),
              ("screen", 1, "option"), ("lux_cheap", 1, "option")),
    "medium": (("gt2400hdr", 1, "cart"), ("b0332_room", 1, "cart"), ("b0332_eyes", 1, "cart"), ("own", 1, "cart"),
               ("foam", 1, "cart"), ("lux_cheap", 1, "cart"), ("paddle", 1, "cart"), ("stand", 1, "cart"),
               ("hdmi", 1, "cart"), ("usb_long", 1, "cart"), ("tape", 1, "cart"), ("distance", 1, "cart"),
               ("mac_mini", 1, "option"), ("servo", 2, "option"), ("servo_usb", 1, "option"),
               ("servo_hub", 1, "option"), ("servo_hinge", 1, "option"), ("servo_side", 1, "option"),
               ("servo_supply", 1, "option"), ("mirror", 1, "option"), ("grey_210", 1, "option"),
               ("grey_298", 1, "option"), ("usb_hdmi", 1, "option")),
    "large": (("titan", 1, "cart"), ("d455_room", 1, "cart"), ("d455_eyes", 1, "cart"), ("gpu_pc", 1, "cart"),
              ("foam", 1, "cart"), ("lux_good", 1, "cart"), ("paddle", 1, "cart"), ("stop_button", 1, "cart"),
              ("relay", 1, "cart"), ("mini_tripod", 2, "cart"), ("hdmi", 1, "cart"), ("usb_long", 1, "cart"),
              ("tape", 1, "cart"), ("distance", 1, "cart"), ("power_meter", 1, "option"), ("vive", 1, "option"),
              ("vive_base", 2, "option"), ("pan_tilt", 1, "option"), ("jetset", 1, "option")),
}
STEERED = ("servo", "servo_usb", "servo_hub", "servo_hinge", "servo_side", "servo_supply", "mirror", "grey_210",
           "grey_298")  # what turns the small and the medium projector into the study's two-projector rig


def cost(size: str, need: str = "cart", category: str | None = None) -> Decimal:
    have = items()
    return sum((n * have[k].price for k, n, w in CARTS[size]
                if w == need and category in (None, have[k].category)), Decimal())


def steered_cost() -> Decimal:
    have = items()
    return sum((n * have[k].price for k, n, _ in CARTS["medium"] if k in STEERED), Decimal())


# --- the carts --------------------------------------------------------------------------------------------------

HEAD = ("Vendor", "Vendor SKU", "Description", "Manufacturer", "MPN", "Order units", "Unit USD", "Extended USD", "Need",
        "Category", "Price seen", "Checked", "Stock", "URL", "Notes")


def cart_csv(size: str) -> str:
    """By seller, so that every seller's lines are one order. What is needed comes before what is optional."""
    have = items()
    rows = [(have[k], n, w) for k, n, w in CARTS[size] if have[k].basis != "own"]
    rows.sort(key=lambda r: (r[2] != "cart", r[0].vendor, r[0].name))
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(HEAD)
    w.writerows([x.vendor, x.sku, x.name, x.maker, x.mpn, n, usd(x.price), usd(n * x.price), NEEDS[need], x.category,
                 BASES[x.basis], CHECKED, x.stock, x.url, x.note] for x, n, need in rows)
    return out.getvalue()


def files() -> dict[str, str]:
    return {f"demo_tier_{size}.csv": cart_csv(size) for size in SIZES}


# --- the tables of the page ----------------------------------------------------------------------------------------

def _three(rows: Iterable[tuple[str, Iterable[str]]]) -> str:
    lines = ["| | **Small** | **Medium** | **Large** |", "|---|---|---|---|"]
    return "\n".join([*lines, *(f"| {name} | " + " | ".join(cells) + " |" for name, cells in rows)])


def _money(amount: Decimal) -> str:
    return f"${amount:,.0f}"


def _dark_radius(traits: Traits) -> float:
    """Of the patch kept dark for someone who stands 2.5 m from the camera, m."""
    tracker = SyntheticTracker(lambda t: ((0.03, -2.6, 0.6), (-0.03, -2.6, 0.6), (0.0, 0.0, 0.6)), traits)
    people = Audience(traits)
    people.see(tracker.poll(2.0))
    return max(r for _, r in people.dark(2.0, 0.045, (0.0, -3.5, 0.0), 1 / 60))


def _figures(t: Tier) -> dict[str, str]:
    rig, p = DemoRig.for_tier(t.name), t.projector
    wide, high = rig.picture
    size = SPARE * wide / p.width
    eyes = TRACKERS[t.tracker]
    return {
        "picture": f"{wide:.1f} × {high:.2f} m", "stands": f"{rig.lens[1]:.1f} m from the wall",
        "throw": f"{p.throw:g}", "lumens": f"{p.lumens:,.0f}", "lux": f"{p.lumens / (SPARE**2 * wide * high):,.0f} lux",
        "sharp": f"{math.degrees(size / rig.sofa[1]) * 60:.1f}′ per pixel from {rig.sofa[1]:.1f} m",
        "lag": f"{1e3 * p.lag:.0f} ms", "eyes": eyes.name, "late": f"{1e3 * eyes.late:.0f} ms",
        "margin": f"{1e3 * (eyes.late + (0.0 if t.tracker in TELLS_WHEN else UNMEASURED)):.0f} ms",
        "dark": f"{2.0 * _dark_radius(eyes):.2f} m across",
        "minutes": f"{t.minutes / 60:.0f} h"}


def tables() -> dict[str, str]:
    have = items()
    f = [_figures(TIERS[s]) for s in SIZES]

    def got(key: str) -> list[str]:
        return [x[key] for x in f]

    def cat(n: int) -> list[str]:
        return [_money(cost(s, "cart", CATEGORIES[n])) for s in SIZES]

    def link(key: str, text: str) -> str:
        return f"[{text}]({have[key].url})"

    s, m, large = (have[k] for k in ("hd146x", "gt2400hdr", "titan"))
    return {
        "demo totals": _three([
            ("**The cart, before tax and shipping**", [f"**{_money(cost(x))}**" for x in SIZES]),
            ("Optional on the same sheet", [_money(cost(x, "option")) for x in SIZES]),
            ("Picture", got("picture")), ("Projector stands", got("stands")), ("Eyes tracked by", got("eyes")),
            ("From unpacking to running, my guess", got("minutes")),
            ("Cart", [f"[CSV](orders/demo_tier_{x}.csv)" for x in SIZES])]),
        "demo projector": _three([
            ("Model", [link("hd146x", "Optoma HD146X"), link("gt2400hdr", "Optoma GT2400HDR"),
                       link("titan", "XGIMI TITAN Noir Max")]),
            ("Price", [_money(x.price) for x in (s, m, large)]),
            ("Pixels", ["1920 × 1080, one lamp", "1920 × 1080, laser and phosphor", "3840 × 2160, three lasers"]),
            ("Throw ratio", ["1.47 to 1.62", "0.496, fixed", "0.98 to 2.0, with lens shift"]),
            ("Lumens", [f"{f[0]['lumens']} rated", f"{f[1]['lumens']} rated", f"{f[2]['lumens']} measured"]),
            ("Light on the wall", got("lux")), ("Fineness from the sofa", got("sharp")),
            ("Lag at 1080p, 60 Hz", [f"{f[0]['lag']} rated", f"{f[1]['lag']} rated, 8 ms at 120 Hz",
                                     f"{f[2]['lag']} measured, 7 ms at 120 Hz"]),
            ("For it", ["Cheap, bright, no automatic keystone found on its data sheet",
                        "Nobody ever walks into its beam; becomes the wide projector of the two-projector rig",
                        "Fine enough to read from the sofa, and measured to be quick"]),
            ("Against it", ["Best Buy has dropped it: do not wait too long", "Several weeks to arrive; coarser from "
                            "the sofa than the small one, because its picture is larger and nearer",
                            "8 kg; laser class not stated anywhere"]),
            ("Instead", ["NexiGo PJ40 Pro, $300, 818 lm measured, but testers disagree on its lag",
                         "XGIMI Elfin Flip 4K, $999, 12.9 ms measured, 1.5 kg, but sold out at the maker",
                         "Epson LS12000, $5,999, under 20 ms rated"])]),
        "demo room camera": _three([
            ("Model", [link("c920x", "Logitech C920x") + ", optional", link("b0332_room", "Arducam B0332"),
                       link("d455_room", "RealSense D455")]),
            ("Price", [_money(have[k].price) for k in ("c920x", "b0332_room", "d455_room")]),
            ("Picture", ["1920 × 1080, 30 Hz, colour", "1280 × 800, 100 Hz, grey", "1280 × 800, 30 Hz, colour; and "
                         "depth"]),
            ("Shutter", ["rolling", "global", "global"]), ("Sees", ["70° across", "70° across", "87° across"]),
            ("For it", ["You can do without: *align* needs no camera", "Quick, so it can also guard the beam",
                        "Measures depth by itself, so furniture shows up too"]),
            ("Against it", ["A Mac may not let a program hold its exposure", "A bare board, on backorder",
                            "The program uses it as a plain camera; its depth is not read yet"])]),
        "demo eye camera": _three([
            ("Model", [link("c922", "Logitech C922") + ", or your laptop's own", link("b0332_eyes", "Arducam B0332"),
                       "a second " + link("d455_eyes", "RealSense D455")]),
            ("Price", [_money(have[k].price) for k in ("c922", "b0332_eyes", "d455_eyes")]),
            ("Rate and shutter", ["60 Hz at 720p, rolling", "100 Hz, global", "90 Hz at 848 × 480, global, twice"]),
            ("Late by, camera and face finder", got("late")), ("The same until measured", got("margin")),
            ("Distance comes from", ["the size of the face, good to 6 %", "the size of the face, good to 6 %",
                                     "two lenses, good to about 2 % up to 4 m"]),
            ("Dark patch it needs for a viewer in the beam", got("dark")),
            ("Works in the dark", ["no: leave a lamp on", "no: leave a lamp on", "no: leave a lamp on"]),
            ("For it", ["Nothing else to buy", "No smear when you move",
                        "Knows how far away you are whoever you are, and says itself when it looked"]),
            ("Against it", ["Fine up to Class 2 or Risk Group 2, and no further",
                            "Still a face finder on the computer, still no guard for a strong laser",
                            "Linux or Windows only; its driver here has only met a made-up camera; no guard for a "
                            "strong laser either"]),
            ("Instead", ["Two webcams half a metre apart, `webcam pair`: distance good to 1.5 %", "The same",
                         "Luxonis OAK-D Pro, $429, 120 Hz and its own lamp. **Left out:** its library has parts under "
                         "a proprietary licence and reports usage unless told not to"])]),
        "demo compute": _three([
            ("Model", ["your own Mac or Linux computer", "the same, or a " + link("mac_mini", "Mac mini M6"),
                       "PC with a " + link("gpu_pc", "GeForce RTX 5070 Ti")]),
            ("Price", ["$0", f"$0, or {_money(have['mac_mini'].price)}", _money(have["gpu_pc"].price)]),
            ("Displays", ["one free HDMI or USB-C port", "three", "four on most cards: check yours"]),
            ("For it", ["The program runs on it today", "Stays connected when you take your laptop away",
                        "Room for 4K, and for more than one projector"]),
            ("Against it", ["Draws 720 lines, not 1080, to keep up", "No quicker at this program than a good laptop",
                            "**Idle until the drawing moves to the graphics card.** Buy it last"])]),
        "demo pan-tilt": _three([
            ("What moves", ["nothing: the sharp part moves in software", "a mirror on two servos",
                            link("pan_tilt", "Salrayworks MT-PT60B") + ", which carries the whole projector"]),
            ("Price", ["$0", f"{_money(steered_cost())}, optional", f"{_money(have['pan_tilt'].price)}, optional"]),
            ("Speed", ["the next picture", "a jump of 10° in about 0.1 s", "not stated"]),
            ("For it", ["Shows what a steered inset would look like, for nothing",
                        "Turns the small and the medium projector together into the rig of the "
                        "[study](../docs/FOVEATED_PROJECTION.md#9-on-a-tripod)", "Carries 10 kg"]),
            ("Against it", ["Gains no sharpness", "Needs its own calibration, which is not written yet",
                            "Twelve times the price of the mirror; no program here drives it"])]),
        "demo safety": _three([
            ("To stop the light", ["black board, and *blank* on the remote", "the same, and a mains paddle",
                                   "the same, and the staff's stop button and relay"]),
            ("To measure it", ["nothing: read the label", link("lux_cheap", "Senit LX1010B") + ", lux only",
                               link("lux_good", "Extech LT300") + "; a laser power meter only above Class 2"]),
            ("Price", cat(5)),
            ("Enough for", ["Class 1 and 2, Risk Group 0 to 2", "the same", "the same, **until** the interlock has "
                            "passed its bench tests"]),
            ("Against it", ["Rests on a label nobody has read yet", "Stops the fan too: last resort",
                            "Two parts are not an interlock: the board, its program and "
                            "[29 fault tests](../firmware/interlock_mcu/README.md#faults) come with the staff"])]),
    }
