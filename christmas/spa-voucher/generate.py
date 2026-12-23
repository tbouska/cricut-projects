# /// script
# requires-python = ">=3.10"
# dependencies = ["shapely>=2.1,<3", "svgpathtools>=1.6"]
# ///
"""Generate a 215 x 105 mm spa weekend card that holds a banknote, Cricut Maker 5.

Run: uv run --script generate.py
The card has a wave outline, four curved slots for the corners of a 165 x 75 mm banknote,
a lotus and bubbles cut through, and three pen layers. The area under the banknote has its own
drawing, which shows when the note is taken out. Writes the Design Space sheet, a preview, the
analysis files in pieces/, then measures them with the design-cricut checker.
"""

import subprocess
import sys
import xml.etree.ElementTree as ET
from math import cos, hypot, pi, radians, sin
from pathlib import Path

from shapely import LineString, Point, Polygon, box, unary_union
from shapely.geometry.polygon import orient
from svgpathtools import Line, parse_path

OUT = Path(__file__).parent
CHECKER = Path.home() / ".agents/skills/design-cricut/scripts/check_design.py"
FONT = OUT.parent / "dress-voucher/ReliefSingleLine.svg"  # SIL OFL, see OFL.txt there

# Finished card (mm). The envelope is 220 x 110.
W, H = 215.0, 105.0
NOTE_W, NOTE_H = 165.0, 75.0
NOTE_X, NOTE_Y = (W - NOTE_W) / 2, 20.0
SLOT_AT = 17.0  # where the slot crosses each note edge, measured from the note corner
SLOT_OVER = 1.5  # slot end beyond the note edge
SLOT_WIDTH = 1.8
SLOT_SAG = 2.0  # curve of the slot, towards the note corner
WAVE_TOP = 2.2  # depth of the waves on the long edges
WAVE_SIDE = 3.0  # depth of the two scallops on the short edges
CORNER = 8.0
PEN_TIP = 0.4
TITLE_HALF = 0.45
INK_CLEAR = 1.5  # ink edge to cut edge
TICK = 1.5  # pen ticks on the waste: they give each pen layer the size of the card

CARD = "#c5e3f6"  # light blue cardstock
PENS = {"blue": "#14357a", "purple": "#6a2c91", "green": "#1b6e3c"}

LOTUS_CUT = (13.5, 62.0)  # base of the cut lotus
BUBBLES = [  # x, y, radius of the round holes
    (11.0, 17.0, 3.6),
    (18.0, 27.0, 2.0),
    (10.0, 33.0, 1.3),
    (204.0, 18.0, 4.0),
    (196.5, 9.5, 2.0),
    (208.0, 30.0, 1.8),
    (199.0, 33.5, 1.1),
]


def glyphs() -> dict[str, tuple[float, str]]:
    """Character -> (advance, path data) in font units, y up."""
    return {
        g.get("unicode"): (float(g.get("horiz-adv-x", 280)), g.get("d", ""))
        for g in ET.parse(FONT).iter()
        if g.tag.endswith("glyph") and g.get("unicode")
    }


FONT_GLYPHS = glyphs()


def text(string, cap, cx, y, track=0.0):
    """Pen lines of a string: capital height `cap` mm, centred on cx, baseline at y."""
    k = cap / 675  # capital height of the font in its units
    lines, x = [], 0.0
    for char in string:
        advance, d = FONT_GLYPHS.get(char, (280.0, ""))
        assert char == " " or d, f"the font has no {char!r}"
        for sub in parse_path(d).continuous_subpaths() if d else []:
            pts = [sub[0].start]
            for seg in sub:
                n = 1 if isinstance(seg, Line) else 12
                pts += [seg.point(i / n) for i in range(1, n + 1)]
            lines.append([(x + p.real * k, y - p.imag * k) for p in pts])
        x += advance * k + track
    xs = [px for line in lines for px, _ in line]
    dx = cx - (min(xs) + max(xs)) / 2
    return [[(px + dx, py) for px, py in line] for line in lines]


def double(lines):
    """Both edges of a band around single lines."""
    band = unary_union([LineString(line) for line in lines]).buffer(TITLE_HALF)
    return [
        list(ring.coords)
        for part in getattr(band, "geoms", [band])
        for ring in (part.exterior, *part.interiors)
    ]


def bezier(p0, p1, p2, p3, n=32):
    return [
        tuple(
            (1 - t) ** 3 * a
            + 3 * (1 - t) ** 2 * t * b
            + 3 * (1 - t) * t**2 * c
            + t**3 * d
            for a, b, c, d in zip(p0, p1, p2, p3)
        )
        for t in (i / n for i in range(n + 1))
    ]


def petal(x, y, angle, r0, r1, width):
    """Pointed petal from radius r0 to r1 around (x, y). 0 degrees points up. Closed line."""
    a = radians(angle)
    along, across = (sin(a), -cos(a)), (cos(a), sin(a))

    def at(r, side):
        return (
            x + r * along[0] + side * across[0],
            y + r * along[1] + side * across[1],
        )

    length, half = r1 - r0, width * 2 / 3  # a cubic reaches 3/4 of its control offset
    left = bezier(
        at(r0, 0),
        at(r0 + 0.25 * length, -half),
        at(r0 + 0.7 * length, -half),
        at(r1, 0),
    )
    right = bezier(
        at(r1, 0), at(r0 + 0.7 * length, half), at(r0 + 0.25 * length, half), at(r0, 0)
    )
    return left + right[1:]


def leaf(x, y, angle, length, width):
    """Outline with a midrib."""
    a = radians(angle)
    rib = [(x + r * sin(a), y - r * cos(a)) for r in (0, 0.75 * length)]
    return [petal(x, y, angle, 0, length, width), rib]


def hide(lines, covers):
    """The parts of the lines that no cover shape hides."""
    hidden = unary_union(covers).buffer(-0.05)
    out = []
    for line in lines:
        seen = LineString(line).difference(hidden)
        out += [list(part.coords) for part in getattr(seen, "geoms", [seen]) if part.length > 0.3]
    return out


def stack(shapes):
    """Closed lines, front first: each one hides what lies behind it."""
    out = [shapes[0]]
    for i in range(1, len(shapes)):
        out += hide([shapes[i]], [Polygon(front).buffer(0) for front in shapes[:i]])
    return out


def ellipse(x, y, rx, ry, start=0, end=360):
    angles = (radians(start + (end - start) * i / 64) for i in range(65))
    return [(x + rx * cos(a), y + ry * sin(a)) for a in angles]


def wave(x0, x1, y, amp, period):
    n = max(2, int((x1 - x0) * 3))
    xs = [x0 + (x1 - x0) * i / n for i in range(n + 1)]
    return [(x, y + amp * sin(2 * pi * (x - x0) / period)) for x in xs]


def steam(x, y, h, sway):
    """One S-shaped curl that rises from (x, y)."""
    return bezier(
        (x, y), (x + sway, y - h * 0.35), (x - sway, y - h * 0.65), (x, y - h)
    )


def outline():
    """Wave on the long edges, two scallops on the short edges, round corners."""
    n = 600

    def long_edge(x):
        return WAVE_TOP * (0.5 - 0.5 * cos(2 * pi * 6 * x / W + pi))

    def short_edge(y):
        return WAVE_SIDE * (0.5 - 0.5 * cos(2 * pi * 2 * y / H))

    pts = [(W * i / n, long_edge(W * i / n)) for i in range(n + 1)]
    pts += [(W - short_edge(H * i / n), H * i / n) for i in range(1, n + 1)]
    pts += [(W - W * i / n, H - long_edge(W * i / n)) for i in range(1, n + 1)]
    pts += [(short_edge(H - H * i / n), H - H * i / n) for i in range(1, n)]
    rounded = box(CORNER, CORNER, W - CORNER, H - CORNER).buffer(CORNER, quad_segs=32)
    return Polygon(pts).buffer(0).intersection(rounded)


def slots():
    """One curved slot across each corner of the banknote."""
    out = []
    a, b = SLOT_AT + SLOT_OVER, -SLOT_OVER
    bow = SLOT_SAG * 4 / 3 / 2**0.5  # control offset that gives the sag
    third = (a - b) / 3
    line = bezier(
        (a, b),
        (a - third - bow, b + third - bow),
        (b + third - bow, a - third - bow),
        (b, a),
    )
    for cx, sx in ((NOTE_X, 1), (NOTE_X + NOTE_W, -1)):
        for cy, sy in ((NOTE_Y, 1), (NOTE_Y + NOTE_H, -1)):
            moved = LineString([(cx + sx * u, cy + sy * v) for u, v in line])
            out.append(moved.buffer(SLOT_WIDTH / 2))
    return out


def lotus_holes():
    lx, ly = LOTUS_CUT
    return [
        Polygon(petal(lx, ly, angle, 4.8, r1, width))
        for angle, r1, width in ((-50, 12.0, 4.4), (0, 19.0, 6.4), (50, 12.0, 4.4))
    ]


def holes():
    round_holes = [Point(x, y).buffer(r, quad_segs=24) for x, y, r in BUBBLES]
    return slots() + lotus_holes() + round_holes


def card():
    shape = outline()
    for hole in holes():
        assert shape.contains(hole), f"hole outside the card at {hole.bounds}"
        shape = shape.difference(hole)
    return orient(shape)


def art():
    """Pen colour -> list of polylines, card coordinates in mm, y down."""
    layers = {name: [] for name in PENS}
    blue, purple, green = layers.values()
    cx = W / 2

    # Always visible: title above the note, one line below it
    blue += double(text("Víkend v lázních", 8.0, cx, 15.2, track=0.6))
    for side in (-1, 1):
        x = cx + side * 66
        purple += stack(
            [petal(x, 14.5, a, 1.5, 8.0 - abs(a) / 30, 2.6) for a in (0, -35, 35, -70, 70)],
        )
        green += leaf(x - 3, 15.5, -95, 7, 3) + leaf(x + 3, 15.5, 95, 7, 3)
    purple += text("sauna  ~  vířivka  ~  masáž  ~  klid", 3.4, cx, 100.0, track=0.5)
    blue.append(wave(42, 54, 99, 0.9, 8))
    blue.append(wave(W - 54, W - 42, 99, 0.9, 8))

    # Left side: an echo line around the cut lotus, leaves and water below
    lx, ly = LOTUS_CUT
    echo = unary_union([hole.buffer(2.0) for hole in lotus_holes()])
    purple += [list(part.exterior.coords) for part in getattr(echo, "geoms", [echo])]
    green += leaf(lx - 1, ly + 3, -112, 8.5, 4.5) + leaf(lx + 1, ly + 3, 112, 8.5, 4.5)
    for i, (x0, x1) in enumerate(((5, 21), (6.5, 19.5), (9, 17))):
        blue.append(wave(x0, x1, 72 + 4.5 * i, 1.0, 8))
    for dx, h in ((-4, 8), (0, 11), (4, 8)):
        blue.append(steam(lx + dx, 96, h, 2.6))

    # Right side: stacked stones with a lotus, steam above, bamboo leaves below
    sx = 202.5
    for y, rx, ry in ((78.0, 7.6, 4.2), (70.5, 6.2, 3.4), (64.3, 4.6, 2.8)):
        blue.append(ellipse(sx, y, rx, ry))
        blue.append(
            ellipse(sx - rx * 0.1, y - ry * 0.05, rx * 0.65, ry * 0.55, 195, 260)
        )
    purple += stack(
        [petal(sx, 60.6, a, 0, 9.5 - abs(a) / 25, 3.0) for a in (0, -38, 38, -75, 75)],
    )
    for dx, h in ((-5, 8), (0, 11), (5, 8)):
        blue.append(steam(sx + dx, 49.5, h, 2.6))
    for i, (x0, x1) in enumerate(((194.5, 209.5), (196.5, 208))):
        blue.append(wave(x0, x1, 85 + 4 * i, 0.9, 7))
    green.append(bezier((193, 99), (198, 96), (205, 95), (211, 92)))
    green += (
        leaf(199, 96.4, 35, 4.5, 2)
        + leaf(204, 95, 130, 6, 2.4)
        + leaf(208, 93.3, 30, 4.5, 2)
    )

    # Under the note: shows when the note is taken out
    blue += double(text("Dopřej si pohodu", 7.0, cx, 37, track=0.5))
    heart = ellipse(cx, 70, 4, 3)
    petals = [
        petal(cx, 70, angle, 5, r1, width)
        for angle, r1, width in (
            (0, 27, 10), (-28, 24, 8.5), (28, 24, 8.5),
            (-56, 22, 7.5), (56, 22, 7.5), (-84, 19, 6), (84, 19, 6),
        )
    ]  # fmt: skip
    pads = [leaf(cx - 13, 71, -100, 22, 8), leaf(cx + 13, 71, 100, 22, 8)]
    pad_shapes = [Polygon(outer) for outer, _rib in pads]
    flower = [Polygon(line) for line in [heart, *petals]]
    purple += stack([heart, *petals])
    green += hide([line for pad in pads for line in pad], flower)
    water = [
        wave(cx - half, cx + half, 74 + 3.6 * i, 1.0, 12) for i, half in enumerate((36, 27, 17))
    ]
    blue += hide(water, flower + pad_shapes)
    blue += text("zavři oči, zpomal a dýchej", 4.2, cx, 90, track=0.4)
    for x in (58.0, W - 58.0):
        for y, r in ((53, 3.0), (60, 1.7), (47.5, 1.2)):
            blue.append(ellipse(x, y, r, r))
    return layers


# --- SVG output: the sheet is portrait (card turned 90 degrees), so A4 goes on the mat as usual ---
def turn(x, y):
    return H - y, x


def same(x, y):
    return x, y


def d_open(lines, move=same):
    return " ".join(
        "M" + " L".join("{:.3f} {:.3f}".format(*move(x, y)) for x, y in line)
        for line in lines
    )


def d_cut(shape, move=same):
    rings = (shape.exterior, *shape.interiors)
    return " ".join(d_open([ring.coords[:-1]], move) + " Z" for ring in rings)


def svg(width, height, *body):
    return "\n".join(
        [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:g}mm" '
            f'height="{height:g}mm" viewBox="0 0 {width:g} {height:g}">',
            *body,
            "</svg>",
            "",
        ],
    )


def pen(name, d):
    return (
        f'<path id="pen-{name}" fill="none" stroke="{PENS[name]}" stroke-width="{PEN_TIP}" '
        f'stroke-linecap="round" stroke-linejoin="round" d="{d}"/>'
    )


def cut(d, extra=""):
    return f'<path id="cut" fill="{CARD}" {extra}d="{d}"/>'


def size(shape):
    x0, y0, x1, y1 = shape.bounds
    return round(x1 - x0, 3), round(y1 - y0, 3)


def check(path, width, height):
    result = subprocess.run(
        [sys.executable, CHECKER, path, "--size-mm", str(width), str(height), "--mat", "12x12",
         "--usable-mm", "278", "190", "--ink-mm", str(INK_CLEAR)],
        capture_output=True,
        text=True,
    )  # fmt: skip
    print(result.stdout + result.stderr, end="")
    print("FAIL" if result.returncode else "PASS", path.name)
    return result.returncode


def main() -> int:
    shape, layers = card(), art()
    assert unary_union(slots()).distance(LineString(outline().exterior.coords)) >= 2.2

    ticks = [[(0, TICK), (0, 0), (TICK, 0)], [(W - TICK, H), (W, H), (W, H - TICK)]]
    pens = [pen(name, d_open(lines + ticks, turn)) for name, lines in layers.items()]
    (OUT / "sheet.svg").write_text(svg(H, W, cut(d_cut(shape, turn)), *pens))
    (OUT / "preview.svg").write_text(
        svg(
            W + 10,
            H + 10,
            f'<rect width="{W + 10}" height="{H + 10}" fill="#6f7f8c"/>',
            '<g transform="translate(5 5)">',
            cut(d_cut(shape), 'stroke="#555555" stroke-width="0.3" '),
            *[pen(name, d_open(lines)) for name, lines in layers.items()],
            "</g>",
        ),
    )

    pieces = OUT / "pieces"
    pieces.mkdir(exist_ok=True)
    piece = pieces / "card.svg"
    pens = [pen(name, d_open(lines)) for name, lines in layers.items()]
    piece.write_text(svg(W, H, cut(d_cut(shape)), *pens))

    # Test piece: the top left corner with one slot and three bubbles
    part = orient(shape.intersection(box(0, 0, 50, 45)))
    coupon = pieces / "coupon.svg"
    coupon.write_text(svg(50, 45, cut(d_cut(part))))

    width, height = size(shape)
    assert hypot(width - W, height - H) < 0.05, f"card is {width} x {height}"
    return check(piece, W, H) | check(coupon, *size(part))


if __name__ == "__main__":
    sys.exit(main())
