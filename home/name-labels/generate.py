# /// script
# requires-python = ">=3.10"
# dependencies = ["shapely>=2.1,<3", "svgpathtools>=1.6"]
# ///
"""Generate five small vinyl labels on one sheet, Cricut Maker 5.

Run: uv run --script generate.py
Janička and Lulu are one-piece labels with the name in pen. Leni is cut letter by letter.
A star and a heart are cut shapes. A weeding box is cut around all of them.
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
RADIUS = 2.0  # label corners
LETTER = 1.5  # stroke width of the cut letters
LETTER_GAP = 1.2
DOT = 1.7  # diameter of the dot of the i
SMALL = 7.2  # height of e, n and the stem of the i, so that the dot has room
PEN_TIP = 0.4
INK_CLEAR = 1.0  # ink edge to cut edge
MARGIN, GAP = 3.0, 3.0  # around and between the pieces
TICK = 1.5  # pen ticks on the weeding box: they give the pen layer the size of the sheet
SHEET_W, SHEET_H = 40.0 + 2 * MARGIN, 4 * HEIGHT + 3 * GAP + 2 * MARGIN

FILL = "#f4b6c8"
INK = "#222222"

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


def pen_name(string, width):
    """Pen lines of a name, as large as fits in a width x HEIGHT label."""
    lines, x = [], 0.0
    for char in string:
        lines += [[(px + x, py) for px, py in line] for line in strokes(char)]
        x += FONT_GLYPHS[char][0]
    x0, y0, x1, y1 = bounds(lines)
    room = 2 * (INK_CLEAR + PEN_TIP / 2) + 0.1
    f = min((width - room - 1.0) / (x1 - x0), (HEIGHT - room) / (y1 - y0))
    return [
        [
            (width / 2 + (px - (x0 + x1) / 2) * f, HEIGHT / 2 + (py - (y0 + y1) / 2) * f)
            for px, py in line
        ]
        for line in lines
    ]


def cut_letters(string):
    """One list of solid parts for each letter, together HEIGHT mm tall, and the word width."""
    raw = [strokes(char) for char in string]
    # the font dot is too close to the stem at this size: keep the stem, add a dot of our own
    raw = [
        [max(lines, key=lambda line: bounds([line])[3] - bounds([line])[1])] if char == "i" else lines
        for char, lines in zip(string, raw)
    ]
    boxes = [bounds(lines) for lines in raw]
    top = min(b[1] for b in boxes)
    k = (HEIGHT - LETTER) / (max(b[3] for b in boxes) - top)
    letters, x = [], LETTER / 2
    base = HEIGHT - LETTER / 2
    for char, lines, (x0, y0, x1, y1) in zip(string, raw, boxes):
        ky = (SMALL - LETTER) / (y1 - y0) if char.islower() else k
        solid = unary_union(
            [
                LineString(
                    [(x + (px - x0) * k, base + (py - y1) * ky) for px, py in line],
                ).buffer(LETTER / 2, quad_segs=16)
                for line in lines
            ],
        )
        parts = list(getattr(solid, "geoms", [solid]))
        if char == "i":
            parts.append(Point(x, DOT / 2).buffer(DOT / 2, quad_segs=16))
        letters.append([orient(p) for p in parts])
        x += (x1 - x0) * k + LETTER + LETTER_GAP
    return letters, x - LETTER_GAP - LETTER / 2


def label(width):
    return orient(box(RADIUS, RADIUS, width - RADIUS, HEIGHT - RADIUS).buffer(RADIUS, quad_segs=16))


def fit(shape):
    """Scale a shape to HEIGHT mm tall with its top left corner at 0, 0."""
    x0, y0, _, y1 = shape.bounds
    f = HEIGHT / (y1 - y0)
    return orient(scale(translate(shape, -x0, -y0), f, f, origin=(0, 0)))


def star():
    radii = [1.0 if i % 2 == 0 else 0.45 for i in range(10)]
    shape = fit(Polygon([(r * sin(i * pi / 5), -r * cos(i * pi / 5)) for i, r in enumerate(radii)]))
    return fit(shape.buffer(-0.3).buffer(0.3))  # round the sharp tips so that they do not lift


def heart():
    angles = [2 * pi * i / 200 for i in range(200)]
    shape = Polygon(
        [
            (16 * sin(t) ** 3, -(13 * cos(t) - 5 * cos(2 * t) - 2 * cos(3 * t) - cos(4 * t)))
            for t in angles
        ],
    )
    return fit(fit(shape).buffer(-0.3).buffer(0.3))  # round the bottom point


def place():
    """(name -> cut piece, pen lines) on the sheet."""
    pieces, pen = {}, []
    rows = [MARGIN + i * (HEIGHT + GAP) for i in range(4)]

    for name, width, y, key in (
        ("Janička", 40.0, rows[0], "janicka"),
        ("Lulu", 30.0, rows[1], "lulu"),
    ):
        x = (SHEET_W - width) / 2
        pieces[key] = translate(label(width), x, y)
        pen += [[(px + x, py + y) for px, py in line] for line in pen_name(name, width)]

    letters, width = cut_letters("Leni")
    assert width <= 40.0, f"Leni is {width:.1f} mm wide"
    for i, parts in enumerate(letters):
        for j, part in enumerate(parts):
            pieces[f"leni-{i}-{j}"] = translate(part, (SHEET_W - width) / 2, rows[2])

    pieces["star"] = translate(star(), SHEET_W / 2 - 14, rows[3])
    pieces["heart"] = translate(heart(), SHEET_W / 2 + 3, rows[3])
    return pieces, pen


def d_open(lines):
    return " ".join("M" + " L".join(f"{x:.3f} {y:.3f}" for x, y in line) for line in lines)


def d_cut(shapes):
    return " ".join(
        d_open([ring.coords[:-1]]) + " Z"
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


def pen_path(lines):
    return (
        f'<path id="pen-black" fill="none" stroke="{INK}" stroke-width="{PEN_TIP}" '
        f'stroke-linecap="round" stroke-linejoin="round" d="{d_open(lines)}"/>'
    )


def check(name, shape, pen):
    """Write one piece as its own analysis file and measure it."""
    x0, y0, x1, y1 = shape.bounds
    inside = [
        [(px - x0, py - y0) for px, py in line]
        for line in pen
        if shape.contains(LineString(line))
    ]
    path = OUT / "pieces" / f"{name}.svg"
    path.write_text(
        svg(
            round(x1 - x0, 3),
            round(y1 - y0, 3),
            f'<path id="cut" fill="{FILL}" d="{d_cut([orient(translate(shape, -x0, -y0))])}"/>',
            *([pen_path(inside)] if inside else []),
        ),
    )
    run = subprocess.run(
        [sys.executable, CHECKER, path, "--size-mm", f"{x1 - x0:.3f}", f"{y1 - y0:.3f}",
         "--mat", "12x12", "--hole-mm", "1.0", "--bridge-mm", "1.2", "--edge-mm", "1.0",
         "--ink-mm", str(INK_CLEAR)],
        capture_output=True,
        text=True,
    )  # fmt: skip
    print(f"--- {name}\n{run.stdout}{run.stderr}", end="")
    return run.returncode != 0


def main() -> int:
    pieces, pen = place()
    w, h = SHEET_W, SHEET_H
    frame = orient(box(0, 0, w, h))
    ticks = [[(0, TICK), (0, 0), (TICK, 0)], [(w - TICK, h), (w, h), (w, h - TICK)]]

    (OUT / "sheet.svg").write_text(
        svg(
            w,
            h,
            f'<path id="cut" fill="{FILL}" fill-rule="evenodd" d="{d_cut([frame, *pieces.values()])}"/>',
            pen_path(pen + ticks),
        ),
    )
    (OUT / "preview.svg").write_text(
        svg(
            w,
            h,
            f'<rect width="{w:g}" height="{h:g}" fill="#b8c4cc"/>',
            f'<path fill="#ffffff" stroke="#555555" stroke-width="0.15" d="{d_cut(pieces.values())}"/>',
            pen_path(pen),
        ),
    )

    (OUT / "pieces").mkdir(exist_ok=True)
    failed = sum(check(name, shape, pen) for name, shape in pieces.items())

    shapes = list(pieces.values())
    near = min(a.distance(b) for i, a in enumerate(shapes) for b in shapes[i + 1 :])
    near = min(near, min(frame.exterior.distance(s) for s in shapes))
    print(f"closest cuts: {near:.2f} mm")
    for name, shape in pieces.items():
        x0, y0, x1, y1 = shape.bounds
        print(f"{name}: {x1 - x0:.1f} x {y1 - y0:.1f} mm")
    failed += near < 1.0
    print("FAIL" if failed else "PASS")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
