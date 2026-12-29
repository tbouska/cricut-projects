# /// script
# requires-python = ">=3.11"
# dependencies = ["shapely>=2.1,<3", "svgpathtools>=1.6"]
# ///
"""Generate a 215 x 105 mm spa weekend card that holds a banknote, Cricut Maker 5.

Run: uv run --script generate.py
The card has a wave outline, four curved slots for the corners of a 165 x 75 mm banknote,
lavender and bubbles cut through, and three pen layers. The banknote lies behind the card, so the pen lines avoid only its corner tips. Writes the Design Space sheet, a preview, the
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

STEM_X, BUD = 13.5, 7.5  # cut lavender on the left: stem position and bud length
BUBBLES = [  # x, y, radius of the round holes
    (11.0, 17.0, 3.6),
    (18.0, 26.0, 2.0),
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


def sprig(x, y, angle, length, bud):
    """Lavender from the stem end (x, y): returns (stem lines, bud lines). 0 degrees points up."""
    a = radians(angle)

    def at(r):
        return x + r * sin(a), y - r * cos(a)

    top = length - bud
    buds = [petal(*at(top), angle, 0, bud, bud * 0.5)]
    for i in range(1, 4):
        base = at(top - i * bud * 0.7)
        buds += [petal(*base, angle + turn_by, 0.4, bud, bud * 0.46) for turn_by in (-32, 32)]
    lines = stack(buds)
    stem = hide([[at(0), at(top)]], [Polygon(shape) for shape in buds])
    return stem, lines


def flute(x, y, tilt):
    """Prosecco glass that stands at (x, y), 24 mm high."""
    a = radians(tilt)

    def move(line):
        return [(x + u * cos(a) - v * sin(a), y + u * sin(a) + v * cos(a)) for u, v in line]

    side = bezier((-3.0, -24), (-3.4, -16), (-2.6, -11.5), (0, -11))
    bowl = side + [(-u, v) for u, v in side[::-1]]
    wine = [(-2.9, -19), (2.9, -19)]
    lines = [bowl, ellipse(0, -24, 3.0, 0.8), wine, [(0, -11), (0, -0.9)], ellipse(0, 0, 2.8, 0.9)]
    lines += [ellipse(u, v, r, r) for u, v, r in ((-0.8, -16, 0.6), (0.9, -14, 0.5), (0.4, -17.5, 0.4))]
    return [move(line) for line in lines]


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


def lavender_holes():
    """The cut buds of the lavender on the left."""
    buds = [petal(STEM_X, 39.0, 0, 0, BUD, 3.6)]
    for y in (46.0, 55.0, 64.0):
        buds += [petal(STEM_X + side * 2.0, y, side * 35, 0, BUD, 3.6) for side in (-1, 1)]
    return [Polygon(bud) for bud in buds]


def holes():
    round_holes = [Point(x, y).buffer(r, quad_segs=24) for x, y, r in BUBBLES]
    return slots() + lavender_holes() + round_holes


def note_tips():
    """The corners of the banknote that show on the front of the card."""
    return [
        Polygon([(x, y), (x + sx * SLOT_AT, y), (x, y + sy * SLOT_AT)])
        for x, sx in ((NOTE_X, 1), (NOTE_X + NOTE_W, -1))
        for y, sy in ((NOTE_Y, 1), (NOTE_Y + NOTE_H, -1))
    ]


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

    def lavender(x, y, angle, length, bud):
        stem, buds = sprig(x, y, angle, length, bud)
        green.extend(stem)
        purple.extend(buds)

    def bow(x, y):
        for side in (-1, 1):
            purple.append(petal(x, y, side * 75, 0.3, 5.5, 2.6))
            purple.append(bezier((x, y), (x + side, y + 2), (x + side * 2, y + 3), (x + side * 2.5, y + 5.5)))

    # The banknote lies behind the card: only its corner tips come to the front
    purple += double(text("Levandulové pohlazení", 6.2, cx, 14.8, track=0.5))
    for side in (-1, 1):
        lavender(cx + side * 59, 13.0, side * 90, 14, 3.6)
    blue += text("víkend v Karlových Varech", 3.3, cx, 100.0, track=0.4)

    # Left side: stem, leaves and a bow for the cut lavender, water below
    green.append([(STEM_X, 40.8), (STEM_X, 80.0)])
    for side in (-1, 1):
        green.extend(leaf(STEM_X + side * 0.3, 79.0, side * 28, 11, 3.2))
    bow(STEM_X, 80.0)
    for i, (x0, x1) in enumerate(((5.5, 21.5), (7.5, 19.5))):
        blue.append(wave(x0, x1, 90 + 4.5 * i, 1.0, 8))

    # Right side: two glasses of prosecco that meet, lavender below
    left, right = flute(195.8, 72.0, 8), flute(208.0, 72.0, -8)
    blue.extend(left + right)
    for x0, y0, x1, y1 in ((201.8, 44, 201.8, 39.5), (198.5, 45, 196, 41.5), (205, 45, 207.5, 41.5)):
        blue.append([(x0, y0), (x1, y1)])
    lavender(193.5, 96.5, 68, 17, 3.8)

    # Message and two lavender bunches in the middle
    blue += text("malý příspěvek", 5.0, cx, 40, track=0.6)
    purple += double(text("na velkou pohodu", 6.5, cx, 55.5, track=0.5))
    lavender(cx - 3, 66.0, 90, 18, 4.2)
    lavender(cx + 3, 66.0, -90, 18, 4.2)
    blue += text("ať si to užiješ naplno", 4.2, cx, 80, track=0.4)
    for x in (44.0, W - 44.0):
        for angle, length in ((-20, 30), (0, 35), (20, 30)):
            lavender(x, 76.0, angle, length, 4.6)
        for side in (-1, 1):
            green.append([(x, 76.0), (x + side * 2.5, 82.0)])
        bow(x, 76.0)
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

    tips = unary_union(note_tips()).buffer(1.0)
    hidden = [line for lines in layers.values() for line in lines if LineString(line).intersects(tips)]
    assert not hidden, f"the banknote corners hide {len(hidden)} pen lines"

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

    # Test piece: the top left corner with one slot, two bubbles and some lavender
    part = orient(shape.intersection(box(0, 0, 50, 45)))
    coupon = pieces / "coupon.svg"
    coupon.write_text(svg(50, 45, cut(d_cut(part))))

    width, height = size(shape)
    assert hypot(width - W, height - H) < 0.05, f"card is {width} x {height}"
    return check(piece, W, H) | check(coupon, *size(part))


if __name__ == "__main__":
    sys.exit(main())
