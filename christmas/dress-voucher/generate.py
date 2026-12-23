# /// script
# requires-python = ">=3.10"
# dependencies = ["shapely>=2.1,<3", "svgpathtools>=1.6"]
# ///
"""Generate a 205 x 95 mm Christmas dress voucher for a DL envelope, Cricut Maker 5.

Run: uv run --script generate.py
The card has a scalloped lace edge, openwork trees and cut-through stars and snowflakes.
The text is pen, one layer per colour.
Writes the Design Space sheet, a preview and one analysis file, then measures the card with the
design-cricut checker. Exits nonzero on any failure.
"""

import subprocess
import sys
import xml.etree.ElementTree as ET
from math import cos, hypot, pi, sin
from pathlib import Path

from shapely import LineString, Point, Polygon, box, unary_union
from shapely.affinity import scale
from shapely.geometry.polygon import orient
from svgpathtools import Line, parse_path

OUT = Path(__file__).parent
CHECKER = Path.home() / ".agents/skills/design-cricut/scripts/check_design.py"
FONT = OUT / "ReliefSingleLine.svg"  # Relief SingleLine, SIL OFL, see OFL.txt

# Finished card (mm). The envelope is 210 x 100.
W, H = 205.0, 95.0
NOTCH = 8.0  # radius of the concave corners
SCALLOP = 4.4  # radius of one bump of the edge
SCALLOP_DEPTH = 1.8
EYELET = 1.3  # radius of the hole in each bump
TREE_X = 27.5  # centre of the left tree, the right one is its mirror image
GARLAND = 2.6  # width of the card strips that cross a tree
BAUBLE = 3.2  # radius
SLOT = 1.8  # width of a snowflake arm
PEN_TIP = 0.4
TITLE_HALF = 0.45  # half the distance between the two pen lines of the title
INK_CLEAR = 1.2  # ink edge to cut edge
TICK = 1.5  # pen ticks on the waste: they give each pen layer the size of the card

CARD = "#cfe8c4"  # light green cardstock
PENS = {"black": "#222222", "green": "#1b5e20", "red": "#c62828"}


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


def star_hole(x, y, r):
    return Polygon(star(x, y, r)).buffer(-0.3).buffer(0.3)


def flake_hole(x, y, r):
    return unary_union([LineString(line) for line in flake(x, y, r)]).buffer(SLOT / 2)


def wave(y, sag):
    """A garland across the left tree."""
    return LineString(
        [
            (x, y + sag * sin(pi * (x - TREE_X + 17) / 17))
            for x in (TREE_X - 17 + i / 2 for i in range(69))
        ],
    )


def baubles():
    """(x, y) of the baubles of the left tree, each one on a garland."""
    out = []
    for y, sag, dxs in GARLANDS:
        line = wave(y, sag)
        for dx in dxs:
            cut_line = LineString([(TREE_X + dx, 0), (TREE_X + dx, H)])
            out.append((TREE_X + dx, line.intersection(cut_line).y))
    return out


GARLANDS = (
    (43.0, 2.2, (0.5,)),
    (56.0, -2.5, (-5.0, 6.0)),
    (69.0, 2.8, (-7.5, 2.0, 10.0)),
)


def tree_holes():
    """Openings of the left tree: the card that stays is the garlands and baubles."""
    right = [(0, 28), (8, 46), (4.5, 46), (11.5, 61), (7, 61), (15, 77)]
    outline = Polygon(
        [(TREE_X + x, y) for x, y in right] + [(TREE_X - x, y) for x, y in right[::-1]],
    )
    keep = unary_union(
        [wave(y, sag).buffer(GARLAND / 2) for y, sag, _ in GARLANDS]
        + [Point(x, y).buffer(BAUBLE) for x, y in baubles()],
    )
    # opening: drop the slivers and round the tips that would tear
    rest = outline.difference(keep).buffer(-0.9).buffer(0.9)
    return [
        *rest.geoms,
        star_hole(TREE_X, 20.5, 6.5),
        box(TREE_X - 3, 79.5, TREE_X + 3, 84),
    ]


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

    # Frame: a double line inside the lace edge, green outside, red inside
    for name, inset in (("green", 7.6), ("red", 9.0)):
        ring = (
            box(0, 0, W, H)
            .buffer(-inset)
            .difference(
                unary_union(
                    [Point(x, y).buffer(NOTCH + inset) for x in (0, W) for y in (0, H)],
                ),
            )
        )
        layers[name].append(list(ring.exterior.coords))

    layers["red"] += title()
    layers["green"] += text("na oblečení", 8.0, cx, 39)
    layers["black"] += text("BIANKO ŠEK", 3.6, cx, 50, track=1.2)
    for x in (cx - 26, cx + 26):
        layers["red"].append(star(x, 48.2, 2.2))
    layers["black"] += text("Platí v jakémkoli obchodě", 4.2, cx, 63)
    layers["black"] += text("na jakoukoli částku", 4.2, cx, 71)
    layers["green"] += text("Veselé Vánoce!", 4.6, cx, 82)

    # A red ring on each bauble
    for x, y in baubles():
        layers["red"] += [circle(x, y, 1.4), circle(W - x, y, 1.4)]
    return layers


def outline():
    """Scalloped edge with notched corners, and the centres of the bumps."""
    centres = []
    for length, at in (
        (W, lambda t: (t, SCALLOP)),
        (W, lambda t: (t, H - SCALLOP)),
        (H, lambda t: (SCALLOP, t)),
        (H, lambda t: (W - SCALLOP, t)),
    ):
        n = round((length - 2 * SCALLOP) / 8.0)
        step = (length - 2 * SCALLOP) / n
        centres += [at(SCALLOP + i * step) for i in range(n + 1)]
    d = SCALLOP_DEPTH
    shape = unary_union(
        [box(d, d, W - d, H - d)]
        + [Point(c).buffer(SCALLOP, quad_segs=32) for c in centres],
    )
    corners = [(x, y) for x in (0, W) for y in (0, H)]
    shape = shape.difference(
        unary_union([Point(c).buffer(NOTCH, quad_segs=32) for c in corners]),
    )
    eyelets = [
        c
        for c in dict.fromkeys(centres)
        if min(hypot(c[0] - x, c[1] - y) for x, y in corners) > NOTCH + EYELET + 2.5
    ]
    return shape, eyelets


def card():
    shape, eyelets = outline()
    left = tree_holes() + [
        flake_hole(47, 35, 4.5),
        flake_hole(52, 54, 6.0),
        flake_hole(49.5, 74, 5.0),
    ]
    holes = left + [scale(h, -1, 1, origin=(W / 2, 0)) for h in left]
    holes += [Point(c).buffer(EYELET, quad_segs=16) for c in eyelets]
    for hole in holes:
        shape = shape.difference(hole)
    assert shape.geom_type == "Polygon" and len(shape.interiors) == len(holes), (
        "holes merge or cut through the edge"
    )
    return orient(shape)


def coupon():
    """Test piece with the finest features of the card."""
    shape = box(0, 0, 40, 22)
    for hole in (
        flake_hole(10, 11, 4.5),
        star_hole(23, 11, 6.5),
        Point(34, 11).buffer(EYELET),
    ):
        shape = shape.difference(hole)
    return orient(shape)


# --- SVG output: the sheet is portrait (card turned 90 degrees), so A4 goes on the mat as usual ---
def turn(x, y):
    return H - y, x


def d_open(lines, move=lambda x, y: (x, y)):
    return " ".join(
        "M" + " L".join("{:.3f} {:.3f}".format(*move(x, y)) for x, y in line)
        for line in lines
    )


def d_cut(move=lambda x, y: (x, y), shape=None):
    shape = shape or card()
    return " ".join(
        d_open([ring.coords[:-1]], move) + " Z"
        for ring in (shape.exterior, *shape.interiors)
    )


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
        svg(W, H, cut(d_cut()), *[pen(n, d_open(ls)) for n, ls in layers.items()]),
    )
    (pieces / "test.svg").write_text(svg(40, 22, cut(d_cut(shape=coupon()))))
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
