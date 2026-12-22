# /// script
# requires-python = ">=3.10"
# dependencies = ["shapely>=2.1,<3", "svgpathtools>=1.6"]
# ///
"""Generate a 205 x 95 mm Christmas dress voucher for a DL envelope, Cricut Maker 5.

Run: uv run --script generate.py
The card is a cut outline with notched corners. Text and decorations are pen, one layer per colour.
Writes the Design Space sheet, a preview and one analysis file, then measures the card with the
design-cricut checker. Exits nonzero on any failure.
"""

import subprocess
import sys
import xml.etree.ElementTree as ET
from math import cos, pi, sin
from pathlib import Path

from shapely import LineString, Point, Polygon, box, unary_union
from shapely.geometry.polygon import orient
from svgpathtools import Line, parse_path

OUT = Path(__file__).parent
CHECKER = Path.home() / ".agents/skills/design-cricut/scripts/check_design.py"
FONT = OUT / "ReliefSingleLine.svg"  # Relief SingleLine, SIL OFL, see OFL.txt

# Finished card (mm). The envelope is 210 x 100.
W, H = 205.0, 95.0
NOTCH = 6.0  # radius of the concave corners
PEN_TIP = 0.4
TITLE_HALF = 0.45  # half the distance between the two pen lines of the title
INK_CLEAR = 3.0  # ink edge to cut edge
TICK = 1.5  # pen ticks on the waste: they give each pen layer the size of the card

CARD = "#fdf6e3"
PENS = {"black": "#222222", "green": "#2e7d32", "red": "#c62828", "gold": "#b8860b"}


def glyphs():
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


def circle(x, y, r):
    return [(x + r * cos(a * pi / 24), y + r * sin(a * pi / 24)) for a in range(49)]


def star(x, y, r):
    pts = [
        (
            x + (r if i % 2 == 0 else 0.42 * r) * sin(i * pi / 5),
            y - (r if i % 2 == 0 else 0.42 * r) * cos(i * pi / 5),
        )
        for i in range(10)
    ]
    return pts + pts[:1]


def flake(x, y, r):
    lines = []
    for i in range(6):
        a = i * pi / 3
        lines.append([(x, y), (x + r * sin(a), y - r * cos(a))])
        mid = (x + 0.6 * r * sin(a), y - 0.6 * r * cos(a))
        for turn_by in (-0.8, 0.8):
            tip = (
                mid[0] + 0.3 * r * sin(a + turn_by),
                mid[1] - 0.3 * r * cos(a + turn_by),
            )
            lines.append([mid, tip])
    return lines


def tree(x, y, w, h):
    """Three-tier tree, top at (x, y). Returns (green, red, gold) lines."""
    right = [(0, 0), (0.3, 0.3), (0.14, 0.3), (0.4, 0.6), (0.22, 0.6), (0.5, 0.88)]
    half = [(x + px * w, y + py * h) for px, py in right]
    left = [(2 * x - px, py) for px, py in half]
    outline = left[::-1] + half[1:] + [left[-1]]
    trunk = [
        (x - 0.08 * w, y + 0.88 * h),
        (x - 0.08 * w, y + h),
        (x + 0.08 * w, y + h),
        (x + 0.08 * w, y + 0.88 * h),
    ]
    baubles = [
        (-0.04, 0.22),
        (0.1, 0.47),
        (-0.17, 0.51),
        (-0.02, 0.73),
        (0.23, 0.79),
        (-0.26, 0.8),
    ]
    red = [circle(x + px * w, y + py * h, 0.035 * w) for px, py in baubles]
    return [outline, trunk], red, [star(x, y - 4.5, 4.0)]


def bow(x, y):
    """Ribbon bow with two tails, knot at (x, y)."""
    loop = [(0, 0), (-4, -3.5), (-8, -4), (-9, -1), (-8, 2.5), (-4, 2), (0, 0)]
    tail = [(0, 0), (-3, 4), (-6, 7)]
    out = []
    for side in (1, -1):
        out += [[(x + side * px, y + py) for px, py in part] for part in (loop, tail)]
    return out + [circle(x, y, 1.2)]


def title():
    """The title as a double line: both edges of a band around the single-line letters."""
    letters = text("DÁRKOVÝ POUKAZ", 9.5, W / 2, 24.5, track=0.7)
    band = unary_union([LineString(line) for line in letters]).buffer(TITLE_HALF)
    return [
        list(ring.coords)
        for part in getattr(band, "geoms", [band])
        for ring in (part.exterior, *part.interiors)
    ]


def art():
    """Pen colour -> list of polylines, card coordinates in mm, y down."""
    layers = {name: [] for name in PENS}
    cx = W / 2

    # Frame: a double line, gold outside, red inside
    for name, inset in (("gold", 4.0), ("red", 5.6)):
        ring = card().buffer(-inset, quad_segs=32)
        layers[name].append(list(ring.exterior.coords))

    layers["red"] += title()
    layers["green"] += text("na oblečení", 8.0, cx, 39)
    layers["gold"] += text("BIANKO ŠEK", 3.6, cx, 50, track=1.2)
    for x in (cx - 26, cx + 26):
        layers["gold"].append(star(x, 48.2, 2.2))
    layers["black"] += text("Platí v jakémkoli obchodě", 4.2, cx, 63)
    layers["black"] += text("na jakoukoli částku", 4.2, cx, 71)
    layers["green"] += text("Veselé Vánoce!", 4.6, cx, 84)

    for x in (27.0, W - 27.0):
        green, red, gold = tree(x, 30, 30, 50)
        layers["green"] += green
        layers["red"] += red
        layers["gold"] += gold
        layers["red"] += bow(x, 14)
    for x, y, r in (
        (47, 33, 3),
        (158, 33, 3),
        (45, 86, 2.4),
        (160, 86, 2.4),
        (13, 45, 2.2),
        (192, 45, 2.2),
    ):
        layers["gold"] += flake(x, y, r)
    return layers


def card():
    corners = unary_union(
        [Point(x, y).buffer(NOTCH, quad_segs=32) for x in (0, W) for y in (0, H)]
    )
    return orient(Polygon(box(0, 0, W, H).difference(corners).exterior))


# --- SVG output: the sheet is portrait (card turned 90 degrees), so A4 goes on the mat as usual ---
def turn(x, y):
    return H - y, x


def d_open(lines, move=lambda x, y: (x, y)):
    return " ".join(
        "M" + " L".join("{:.3f} {:.3f}".format(*move(x, y)) for x, y in line)
        for line in lines
    )


def d_cut(move=lambda x, y: (x, y)):
    return d_open([card().exterior.coords[:-1]], move) + " Z"


def svg(width, height, *body):
    return "\n".join(
        [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:g}mm" height="{height:g}mm" viewBox="0 0 {width:g} {height:g}">',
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


def main() -> int:
    layers = art()

    ticks = [[(0, TICK), (0, 0), (TICK, 0)], [(W - TICK, H), (W, H), (W, H - TICK)]]
    pens = [pen(name, d_open(lines + ticks, turn)) for name, lines in layers.items()]
    (OUT / "sheet.svg").write_text(svg(H, W, cut(d_cut(turn)), *pens))
    (OUT / "preview.svg").write_text(
        svg(
            W + 10,
            H + 10,
            f'<rect width="{W + 10}" height="{H + 10}" fill="#b8c4cc"/>',
            '<g transform="translate(5 5)">',
            cut(d_cut(), 'stroke="#555555" stroke-width="0.3" '),
            *[pen(name, d_open(lines)) for name, lines in layers.items()],
            "</g>",
        ),
    )

    # The titles must not run into the decorations or into other ink
    all_lines = [LineString(line) for lines in layers.values() for line in lines]
    ink = unary_union([LineString(line) for line in title()])
    near = min(ink.distance(o) for o in all_lines if not ink.buffer(0.001).covers(o))
    assert near >= 1.0, f"title: {near:.2f} mm from other ink"

    pieces = OUT / "pieces"
    pieces.mkdir(exist_ok=True)
    piece = pieces / "card.svg"
    piece.write_text(
        svg(W, H, cut(d_cut()), *[pen(n, d_open(ls)) for n, ls in layers.items()])
    )
    check = subprocess.run(
        [sys.executable, CHECKER, piece, "--size-mm", str(W), str(H), "--mat", "12x12",
         "--usable-mm", "278", "190", "--ink-mm", str(INK_CLEAR)],
        capture_output=True,
        text=True,
    )  # fmt: skip
    print(check.stdout + check.stderr, end="")
    print("FAIL" if check.returncode else "PASS")
    return check.returncode


if __name__ == "__main__":
    sys.exit(main())
