# /// script
# requires-python = ">=3.10"
# dependencies = ["shapely>=2.1,<3", "svgpathtools>=1.6"]
# ///
"""Generate five small stickers from permanent vinyl in three colours, Cricut Maker 5.

Run: uv run --script generate.py
Cuts only. Janička and Lulu are one-piece labels with the name cut out of them.
Leni is cut letter by letter. A star and a heart are cut shapes. Janička has its own layer, then one layer
for each colour. No sticker is larger than 40 x 10 mm, except Janička at 45 x 10 mm.
Writes the Design Space sheet, a preview and analysis files, then measures every piece with the
design-cricut checker. Exits nonzero on any failure.
"""

import subprocess
import sys
import xml.etree.ElementTree as ET
from math import cos, pi, sin
from pathlib import Path

from shapely import LineString, Point, Polygon, box, unary_union
from shapely.affinity import scale, translate
from shapely.geometry.polygon import orient
from svgpathtools import Line, parse_path

OUT = Path(__file__).parent
CHECKER = Path.home() / ".agents/skills/design-cricut/scripts/check_design.py"
# Relief SingleLine, SIL OFL, see christmas/dress-voucher/OFL.txt
FONT = OUT / "../../christmas/dress-voucher/ReliefSingleLine.svg"

HEIGHT = 10.0  # every label and shape
MAX_WIDTH = 40.0  # no other sticker is wider
JANICKA_WIDTH = 45.0
STRETCH = 1.12  # widens the letters of Janička: easier to weed
RADIUS = 2.0  # label corners
LETTER = 1.5  # stroke width of the single letters
LETTER_GAP = 1.2
DOT = 1.7  # diameter of the dot of the single i
SMALL = 7.2  # height of e, n and the stem of the single i, so that the dot has room
EDGE = 1.0  # vinyl left between a cut-out name and the label edge
SLOT = 1.0  # stroke width of a name cut out of a label
WEB = 0.9  # vinyl left between two letters of a cut-out name
NAME_SMALL = 5.6  # height of the lowercase letters of a cut-out name
NAME_DOT = 1.2
CARON = 0.8  # stroke width of the caron
HOOK = 220  # font units: where the top hook of a cut-out a ends
GAP = 3.0  # between the stickers

COLOURS = {"janicka": "#111111", "black": "#111111", "white": "#ffffff", "gold": "#c9a227"}

FONT_GLYPHS = {
    g.get("unicode"): (float(g.get("horiz-adv-x", 280)), g.get("d", ""))
    for g in ET.parse(FONT).iter()
    if g.tag.endswith("glyph") and g.get("unicode")
}


def strokes(char):
    """Centre lines of one character in font units, baseline at y = 0, y down."""
    lines = []
    for sub in parse_path(FONT_GLYPHS[char][1]).continuous_subpaths():
        pts = [sub[0].start]
        for seg in sub:
            n = 1 if isinstance(seg, Line) else 16
            pts += [seg.point(i / n) for i in range(1, n + 1)]
        lines.append([(p.real, -p.imag) for p in pts])
    return lines


def bounds(lines):
    return unary_union([LineString(line) for line in lines]).bounds


def stem(lines):
    """The tallest line of an i: the letter without its dot."""
    return [max(lines, key=lambda line: bounds([line])[3] - bounds([line])[1])]


def stroke(points, width):
    return LineString(points).buffer(width / 2, quad_segs=16)


def cut_letters(string):
    """One list of solid parts for each letter, together HEIGHT mm tall, and the word width."""
    # the font dot is too close to the stem at this size: keep the stem, add a dot of our own
    raw = [stem(strokes(c)) if c == "i" else strokes(c) for c in string]
    boxes = [bounds(lines) for lines in raw]
    top = min(b[1] for b in boxes)
    k = (HEIGHT - LETTER) / (max(b[3] for b in boxes) - top)
    letters, x = [], LETTER / 2
    base = HEIGHT - LETTER / 2
    for char, lines, (x0, y0, x1, y1) in zip(string, raw, boxes):
        ky = (SMALL - LETTER) / (y1 - y0) if char.islower() else k
        solid = unary_union(
            [
                stroke(
                    [(x + (px - x0) * k, base + (py - y1) * ky) for px, py in line],
                    LETTER,
                )
                for line in lines
            ],
        )
        parts = list(getattr(solid, "geoms", [solid]))
        if char == "i":
            parts.append(Point(x, DOT / 2).buffer(DOT / 2, quad_segs=16))
        letters.append([orient(p) for p in parts])
        x += (x1 - x0) * k + LETTER + LETTER_GAP
    return letters, x - LETTER_GAP - LETTER / 2


def name_slots(string, stretch):
    """The openings that spell a name, HEIGHT - 2 * EDGE mm tall, from x = 0, and their width."""
    tall = HEIGHT - 2 * EDGE
    base = tall - SLOT / 2
    # č is a c with a caron of our own, i is a stem with a dot of our own
    raw = [strokes("c" if c == "č" else c) for c in string]
    raw = [stem(lines) if c == "i" else lines for c, lines in zip(string, raw)]
    # shorten the top hook of the a: it leaves a tongue of vinyl with a neck that tears
    raw = [
        [[(px, py) for px, py in line if px >= HOOK or py > -400] for line in lines]
        if c == "a"
        else lines
        for c, lines in zip(string, raw)
    ]
    boxes = [bounds(lines) for lines in raw]
    k = (tall - SLOT) / (max(b[3] for b in boxes) - min(b[1] for b in boxes))
    slots, x = [], SLOT / 2
    for char, lines, (x0, y0, x1, y1) in zip(string, raw, boxes):
        small = char.islower() and char not in "kl"
        ky = (NAME_SMALL - SLOT) / (y1 - y0) if small else k
        slots += [
            stroke(
                [(x + (px - x0) * k * stretch, base + (py - y1) * ky) for px, py in line], SLOT
            )
            for line in lines
        ]
        mid = x + (x1 - x0) * k * stretch / 2
        if char == "i":
            slots.append(Point(mid, NAME_DOT / 2).buffer(NAME_DOT / 2, quad_segs=16))
        if char == "č":
            top, low = CARON / 2, CARON / 2 + 0.7
            slots.append(
                stroke([(mid - 1.0, top), (mid, low), (mid + 1.0, top)], CARON)
            )
        x += (x1 - x0) * k * stretch + SLOT + WEB
    return unary_union(slots), x - WEB - SLOT / 2


def label(name, width, stretch=1.0):
    """A label with the name cut out of it, then the loose insides of its letters."""
    slots, text_width = name_slots(name, stretch)
    assert text_width <= width - 2 * EDGE, f"{name} is {text_width:.1f} mm wide"
    slots = translate(slots, (width - text_width) / 2, EDGE)
    plate = box(RADIUS, RADIUS, width - RADIUS, HEIGHT - RADIUS).buffer(
        RADIUS, quad_segs=16
    )
    left = plate.difference(slots)
    parts = sorted(getattr(left, "geoms", [left]), key=lambda g: -g.area)
    return [orient(part) for part in parts]


def fit(shape):
    """Scale a shape to HEIGHT mm tall with its top left corner at 0, 0."""
    x0, y0, _, y1 = shape.bounds
    f = HEIGHT / (y1 - y0)
    return orient(scale(translate(shape, -x0, -y0), f, f, origin=(0, 0)))


def star():
    radii = [1.0 if i % 2 == 0 else 0.45 for i in range(10)]
    shape = fit(
        Polygon(
            [(r * sin(i * pi / 5), -r * cos(i * pi / 5)) for i, r in enumerate(radii)]
        )
    )
    return fit(
        shape.buffer(-0.3).buffer(0.3)
    )  # round the sharp tips so that they do not lift


def heart():
    angles = [2 * pi * i / 200 for i in range(200)]
    shape = Polygon(
        [
            (
                16 * sin(t) ** 3,
                -(13 * cos(t) - 5 * cos(2 * t) - 2 * cos(3 * t) - cos(4 * t)),
            )
            for t in angles
        ],
    )
    return fit(fit(shape).buffer(-0.3).buffer(0.3))  # round the bottom point


def stack(rows):
    """Put stickers under each other, centred on the widest. Returns name -> part and the height."""
    parts, y = {}, 0.0
    for row in rows:
        x0, y0, x1, y1 = unary_union(list(row.values())).bounds
        limit = JANICKA_WIDTH if list(row)[0].startswith("janicka") else MAX_WIDTH
        assert x1 - x0 <= limit + 0.001, f"{list(row)[0]} is {x1 - x0:.2f} mm wide"
        assert y1 - y0 <= HEIGHT + 0.001, f"{list(row)[0]} is {y1 - y0:.2f} mm tall"
        for name, part in row.items():
            parts[name] = translate(part, (JANICKA_WIDTH - (x1 - x0)) / 2 - x0, y - y0)
        y += y1 - y0 + GAP
    return parts, y - GAP


def place():
    """colour -> name -> cut piece, the colours under each other on the sheet."""
    janicka = label("Janička", JANICKA_WIDTH, STRETCH)
    lulu = label("Lulu", 30.0)
    letters, width = cut_letters("Leni")
    leni = {f"leni-{i}-{j}": part for i, parts in enumerate(letters) for j, part in enumerate(parts)}
    blocks = {
        "janicka": [{f"janicka-{i}": part for i, part in enumerate(janicka)}],
        "black": [{f"lulu-{i}": part for i, part in enumerate(lulu)}, {"heart": heart()}],
        "white": [leni],
        "gold": [{"star": star()}],
    }

    placed, y = {}, 0.0
    for colour, rows in blocks.items():
        parts, height = stack(rows)
        placed[colour] = {name: translate(part, 0, y) for name, part in parts.items()}
        y += height + GAP
    return placed


def d_cut(shapes):
    return " ".join(
        "M" + " L".join(f"{x:.3f} {y:.3f}" for x, y in ring.coords[:-1]) + " Z"
        for shape in shapes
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


def check(name, shape, fill):
    """Write one piece as its own analysis file and measure it."""
    x0, y0, x1, y1 = shape.bounds
    path = OUT / "pieces" / f"{name}.svg"
    path.write_text(
        svg(
            round(x1 - x0, 3),
            round(y1 - y0, 3),
            f'<path id="cut" fill="{fill}" d="{d_cut([orient(translate(shape, -x0, -y0))])}"/>',
        ),
    )
    run = subprocess.run(
        [sys.executable, CHECKER, path, "--size-mm", f"{x1 - x0:.3f}", f"{y1 - y0:.3f}",
         "--mat", "12x12", "--hole-mm", "0.75", "--bridge-mm", "0.8", "--edge-mm", "0.8"],
        capture_output=True,
        text=True,
    )  # fmt: skip
    print(f"--- {name}\n{run.stdout}{run.stderr}", end="")
    return run.returncode != 0


def main() -> int:
    placed = place()
    # crop to the stickers, so that the sheet has no empty border
    x0, y0, x1, y1 = unary_union([p for pieces in placed.values() for p in pieces.values()]).bounds
    placed = {
        colour: {name: translate(p, -x0, -y0) for name, p in pieces.items()}
        for colour, pieces in placed.items()
    }
    w, h = round(x1 - x0, 3), round(y1 - y0, 3)

    (OUT / "sheet.svg").write_text(
        svg(
            w,
            h,
            *[
                f'<path id="cut-{colour}" fill="{COLOURS[colour]}" fill-rule="evenodd" '
                f'd="{d_cut(pieces.values())}"/>'
                for colour, pieces in placed.items()
            ],
        ),
    )
    (OUT / "preview.svg").write_text(
        svg(
            w,
            h,
            f'<rect width="{w:g}" height="{h:g}" fill="#b8c4cc"/>',
            *[
                f'<path fill="{COLOURS[colour]}" fill-rule="evenodd" d="{d_cut(pieces.values())}"/>'
                for colour, pieces in placed.items()
            ],
        ),
    )

    (OUT / "pieces").mkdir(exist_ok=True)
    for old in (OUT / "pieces").glob("*.svg"):
        old.unlink()
    failed = 0
    for colour, pieces in placed.items():
        failed += sum(check(name, shape, COLOURS[colour]) for name, shape in pieces.items())
        shapes = list(pieces.values())
        gaps = [a.distance(b) for i, a in enumerate(shapes) for b in shapes[i + 1 :]]
        near = min(gaps, default=GAP)
        print(f"{colour}: closest pieces {near:.2f} mm")
        failed += round(near, 3) < 1.0
        for name, shape in pieces.items():
            x0, y0, x1, y1 = shape.bounds
            print(f"  {name}: {x1 - x0:.1f} x {y1 - y0:.1f} mm")
    print(f"sheet: {w:.1f} x {h:.1f} mm")
    print("FAIL" if failed else "PASS")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
