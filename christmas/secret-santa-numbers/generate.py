# /// script
# requires-python = ">=3.10"
# dependencies = ["shapely>=2.1,<3"]
# ///
"""Generate 20 Christmas number tags (cut outline + pen number) for one A4 sheet, Cricut Maker 5.

Run: uv run --script generate.py
Writes the Design Space sheet, a labelled preview and one analysis file per tag,
then measures every tag with the design-cricut checker. Exits nonzero on any failure.
"""

import math
import re
import subprocess
import sys
from pathlib import Path

import shapely
from shapely import LineString, MultiLineString, Point, Polygon, box, unary_union
from shapely.affinity import rotate, scale, translate
from shapely.geometry.polygon import orient

OUT = Path(__file__).parent
CHECKER = Path.home() / ".agents/skills/design-cricut/scripts/check_design.py"

# Stock and placement (mm). A4 portrait, its top-left corner on the mat's top-left grid corner.
SHEET = (210.0, 297.0)
MARGIN = 9.5  # blank stock on every side; Design Space keeps about 6.35 mm itself
USABLE = (SHEET[0] - 2 * MARGIN, SHEET[1] - 2 * MARGIN)  # job area
COLS, ROWS = 4, 5
GAP = 2.0  # minimum stock between neighbouring tags
TICK = 1.5  # length of the two pen registration ticks on waste stock

# Number (mm). Every number is NUMBER_BOX high; "20" is the widest and is NUMBER_BOX wide.
NUMBER_BOX = 25.0
DIGIT_W = 11.0  # ink width of one digit
DIGIT_GAP = 3.0  # blank between two digits
WEIGHT = 1.2  # ink thickness of a digit stroke: 1.2 = 3 passes of a 0.4 mm pen, 2.4 = 7
PEN_TIP = 0.4  # pen tip diameter: calibrate to the pen in the clamp
STYLE = "solid"  # solid: filled digits | outline: hollow digits | line: single stroke

# Limits (mm), design choices for ~200 gsm cardstock
INK_CLEAR = 2.0  # ink edge to cut edge
NECK = 4.0  # narrowest load-bearing neck
ROUND = 0.8  # corner radius on every outline
FLATTEN = 0.015  # worst-case curve flattening error (arc steps + SIMPLIFY)
SIMPLIFY = 0.005

CX = 23.5  # symmetry axis of a tag, drawn inside a 47 x 54 box, y down


def arc(cx, cy, rx, ry, a0, a1):
    n = max(2, round(abs(a1 - a0) / 3))
    angles = [math.radians(a0 + (a1 - a0) * i / n) for i in range(n + 1)]
    return [(cx + rx * math.cos(a), cy + ry * math.sin(a)) for a in angles]


def curve(p0, p1, p2, p3, n=40):
    def at(t):
        k = ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t**3)
        return tuple(sum(w * p[i] for w, p in zip(k, (p0, p1, p2, p3))) for i in (0, 1))

    return [at(i / n) for i in range(n + 1)]


def circle(x, y, r):
    return Point(x, y).buffer(r, quad_segs=32)


def ellipse(x, y, rx, ry, turn=0):
    return rotate(scale(circle(x, y, 1), rx, ry), turn)


def stroke(points, width):
    return LineString(points).buffer(width / 2, quad_segs=32)


def both(shape):
    return unary_union([shape, scale(shape, -1, 1, origin=(CX, 0))])


def sym(right):
    return Polygon(right + [(2 * CX - x, y) for x, y in reversed(right)])


def hull(*parts):
    return unary_union(parts).convex_hull


# --- Digits: centreline strokes in a unit box, y down ---------------------------------
SIX = (
    arc(0.9, 0.7, 0.9, 0.7 / math.sin(math.radians(82)), 262, 180)
    + arc(0.5, 0.7, 0.5, 0.3, 180, -180)[1:]
)
GLYPHS = {
    "0": [
        arc(0.5, 0.25, 0.5, 0.25, 180, 360)
        + arc(0.5, 0.75, 0.5, 0.25, 0, 180)
        + [(0, 0.25)],
    ],
    "1": [[(0, 0.2), (0.45, 0), (0.45, 1)]],
    "2": [arc(0.5, 0.25, 0.5, 0.25, -170, 40) + [(0, 1), (1, 1)]],
    "3": [
        arc(0.5, 0.25, 0.47, 0.25, -160, 90) + arc(0.5, 0.75, 0.5, 0.25, -90, 160)[1:],
    ],
    "4": [[(1, 0.72), (0, 0.72), (0.72, 0), (0.72, 1)]],
    "5": [[(0.95, 0), (0.16, 0)] + arc(0.5, 0.69, 0.5, 0.31, -130, 150)],
    "6": [SIX],
    "7": [[(0, 0), (1, 0), (0.3, 1)]],
    "8": [arc(0.5, 0.24, 0.44, 0.24, 90, 450), arc(0.5, 0.74, 0.5, 0.26, -90, 270)],
    "9": [[(1 - x, 1 - y) for x, y in SIX]],
}


def draw_number(text):
    """Return (pen centrelines, ink polygon), ink box centred on the origin."""
    w = PEN_TIP if STYLE == "line" else WEIGHT
    sx, sy = DIGIT_W - w, NUMBER_BOX - w
    strokes, x = [], 0.0
    for ch in text:
        strokes += [[(x + px * sx, py * sy) for px, py in s] for s in GLYPHS[ch]]
        x += max(px for s in GLYPHS[ch] for px, _ in s) * sx + w + DIGIT_GAP
    skeleton = MultiLineString(strokes)
    x0, y0, x1, y1 = skeleton.bounds
    skeleton = translate(skeleton, -(x0 + x1) / 2, -(y0 + y1) / 2)
    lines = list(skeleton.geoms) if STYLE != "outline" else []
    depth = (WEIGHT - PEN_TIP) / 2
    while STYLE != "line" and depth > 0.3 * PEN_TIP:  # concentric passes, 20 % overlap
        loops = skeleton.buffer(depth).simplify(SIMPLIFY)
        for part in getattr(loops, "geoms", [loops]):
            lines += [LineString(r.coords) for r in (part.exterior, *part.interiors)]
        if STYLE == "outline":
            break
        depth -= 0.8 * PEN_TIP
    return lines, skeleton.buffer(w / 2)


# --- Tag outlines ----------------------------------------------------------------------
def cane():
    return stroke([(33, 47.5)] + arc(22, 18, 11, 11, 0, -180) + [(11, 25)], 13)


def bell():
    right = curve((CX, 7), (33, 7), (35.5, 16), (36.5, 28))
    right += curve((36.5, 28), (37.5, 38), (40, 42), (46.5, 46)) + [(46.5, 49)]
    return unary_union([sym(right), circle(CX, 4.5, 4), circle(CX, 48.5, 5.5)])


def snowman():
    return unary_union([circle(CX, 11.5, 11), circle(CX, 36, 18)])


def tree():
    tiers = [(0.5, 20, 11), (8, 34, 17.5), (18, 47, 23)]
    parts = [
        Polygon([(CX, top), (CX - hw, base), (CX + hw, base)])
        for top, base, hw in tiers
    ]
    return unary_union(parts + [box(19, 46, 28, 54)])


def gingerbread():
    arm = stroke([(16, 19.5), (5.5, 17)], 10)  # top edge covers the torso corner
    leg = stroke([(18.5, 41), (14.5, 48.75)], 10.5)
    return unary_union([circle(CX, 9, 8.5), box(13, 14, 34, 45), both(arm), both(leg)])


def heart():
    return both(hull(circle(12.75, 12.75, 12.25), Point(CX, 50)))


def candle():
    flame = hull(circle(CX, 12.5, 5.5), Point(CX, 0.5))
    return unary_union([flame, box(12.5, 17, 34.5, 54), box(6, 49, 41, 54)])


def star():
    radii = (24.7, 14.8)  # fat star: the number needs the core
    angles = [math.radians(-90 + 36 * k) for k in range(10)]
    return Polygon(
        [
            (CX + radii[k % 2] * math.cos(a), 25.2 + radii[k % 2] * math.sin(a))
            for k, a in enumerate(angles)
        ],
    )


def bulb():
    right = curve((29.5, 9), (36, 11), (40.5, 17), (40.5, 25))
    right += curve((40.5, 25), (40.5, 38), (29, 46), (CX, 54))
    return unary_union([sym(right), box(16, 0.5, 31, 11)])


def gift():
    bow = both(ellipse(15.5, 8.5, 8.5, 5, 20))
    return unary_union(
        [box(2.5, 22, 44.5, 54), box(0.5, 14, 46.5, 23), bow, circle(CX, 11.5, 4)],
    )


def santa_hat():
    cone = Polygon(
        curve((4.5, 45), (9, 25), (20, 8), (38, 5.5))
        + curve((38, 5.5), (32, 13), (37, 28), (42.5, 45)),
    )
    return unary_union([cone, stroke([(6, 48.5), (41, 48.5)], 11), circle(40.5, 7, 5)])


def mitten():
    thumb = ellipse(38, 29, 5.5, 10, 20)
    return unary_union(
        [circle(21, 16, 15.5), box(5.5, 16, 36.5, 45), box(3.5, 43, 38.5, 54), thumb],
    )


def house():
    roof = Polygon([(0.5, 28), (CX, 3), (46.5, 28)])
    return unary_union([box(4.5, 26, 42.5, 54), roof, box(32, 4, 39, 22)])


def stocking():
    instep = Polygon([(13.5, 34), (28, 30), (28.75, 54), (13.5, 54)])
    foot = [circle(28.75, 40.75, 13.25), ellipse(13.5, 44, 13, 10), instep]
    return unary_union([box(13, 0.5, 44, 11), box(15.5, 8, 42, 41), *foot])


def globe():
    return unary_union(
        [circle(CX, 20.5, 20), Polygon([(9.5, 37), (37.5, 37), (42, 54), (5, 54)])],
    )


def mug():
    body = box(1.5, 17, 34.5, 54)
    cream = [circle(9.5, 15, 6.5), circle(18, 11.5, 8), circle(27, 14.5, 6.5)]
    solid = unary_union([body, *cream, ellipse(35, 36, 11.5, 12.5)])
    return solid.difference(ellipse(36, 36, 5.5, 7.5).difference(body))  # handle hole


def beanie():
    dome = ellipse(CX, 43, 20.5, 31.5).intersection(box(0, 0, 47, 43))
    return unary_union([dome, circle(CX, 7, 6.5), stroke([(7, 47.5), (40, 47.5)], 13)])


def angel():
    dress = Polygon([(17.5, 12), (29.5, 12), (43, 54), (4, 54)])
    return unary_union([circle(CX, 7.5, 7), dress, both(ellipse(11.5, 23, 9, 15, -25))])


def drop():
    body = hull(circle(CX, 27.5, 19), Point(CX, 54))
    return unary_union([body, box(18, 4.5, 29, 10), circle(CX, 3.5, 3)])


def bauble():
    return unary_union(
        [circle(CX, 32.5, 21.5), box(17.5, 6, 29.5, 13), circle(CX, 4, 3.5)],
    )


# Tag for number 1, 2, ... 20. Narrow shapes carry narrow numbers.
SHAPES = [
    ("candy-cane", cane), ("bell", bell), ("snowman", snowman), ("tree", tree),
    ("gingerbread", gingerbread), ("heart", heart), ("candle", candle), ("star", star),
    ("bulb", bulb), ("gift", gift), ("santa-hat", santa_hat), ("mitten", mitten),
    ("house", house), ("stocking", stocking), ("snow-globe", globe), ("mug", mug),
    ("beanie", beanie), ("angel", angel), ("drop-ornament", drop), ("bauble", bauble),
]  # fmt: skip


def finish(shape):
    """Round every corner, then move the bounding box to the origin."""
    shape = shape.buffer(ROUND).buffer(-2 * ROUND).buffer(ROUND).simplify(SIMPLIFY)
    return orient(translate(shape, -shape.bounds[0], -shape.bounds[1]))


def place(shape, ink):
    """Offset that puts the number where its ink is farthest from the cut edge."""
    ink, edge = ink.simplify(0.05), shape.boundary
    shapely.prepare(shape)

    def clearance(offset):
        moved = translate(ink, *offset)
        return edge.distance(moved) if shape.contains(moved) else -1.0

    (x0, y0, x1, y1), (ix0, iy0, ix1, iy1) = shape.bounds, ink.bounds
    xs = range(math.ceil(x0 - ix0), math.floor(x1 - ix1) + 1)
    ys = range(math.ceil(y0 - iy0), math.floor(y1 - iy1) + 1)
    bx, by = max(((x, y) for x in xs for y in ys), key=clearance)
    fine = [(bx + i / 4, by + j / 4) for i in range(-4, 5) for j in range(-4, 5)]
    return max(fine, key=clearance)


# --- SVG output ------------------------------------------------------------------------
def points(coords, dx=0.0, dy=0.0):
    return "M" + " L".join(f"{x + dx:.3f} {y + dy:.3f}" for x, y in coords)


def cut_d(shape, dx=0.0, dy=0.0):
    rings = (shape.exterior, *shape.interiors)
    return " ".join(points(r.coords[:-1], dx, dy) + " Z" for r in rings)


def pen_d(lines, dx=0.0, dy=0.0):
    return " ".join(points(line.coords, dx, dy) for line in lines)


def svg(width, height, *body, view=None):
    view = view or f"0 0 {width:.3f} {height:.3f}"
    head = f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.3f}mm" height="{height:.3f}mm"'
    return "\n".join([f'{head} viewBox="{view}">', *body, "</svg>", ""])


def cut_path(d, extra=""):
    return f'<path id="cut" fill="#fdf6e3" {extra}d="{d}"/>'


def pen_path(d):
    return (
        f'<path id="pen-number" fill="none" stroke="#1a3c8c" stroke-width="{PEN_TIP}" '
        f'stroke-linecap="round" stroke-linejoin="round" d="{d}"/>'
    )


def main() -> int:
    pitch = ((USABLE[0] + GAP) / COLS, (USABLE[1] + GAP) / ROWS)
    cell = (pitch[0] - GAP, pitch[1] - GAP)
    assert len(SHAPES) == COLS * ROWS == 20

    pieces = OUT / "pieces"
    pieces.mkdir(exist_ok=True)
    cuts, pens, labels, failed, placed, tags = [], [], [], [], [], []
    for index, (name, build) in enumerate(SHAPES):
        number = str(index + 1)
        shape = finish(build())
        lines, ink = draw_number(number)
        w, h = shape.bounds[2:]
        nx0, ny0, nx1, ny1 = ink.bounds
        assert abs((ny1 - ny0) - NUMBER_BOX) < FLATTEN, (
            f"{number}: ink is {ny1 - ny0} mm high"
        )
        assert nx1 - nx0 <= NUMBER_BOX + FLATTEN, (
            f"{number}: ink is {nx1 - nx0} mm wide"
        )
        assert w <= cell[0] and h <= cell[1], (
            f"{name}: {w:.1f} x {h:.1f} exceeds cell {cell}"
        )
        ox, oy = place(shape, ink)
        gap = shape.boundary.distance(translate(ink, ox, oy))
        print(
            f"{number:>2} {name:<14} {w:6.2f} x {h:5.2f} mm, ink to edge {gap:.2f} mm",
        )

        piece = pieces / f"{index + 1:02d}-{name}.svg"
        piece.write_text(
            svg(w, h, cut_path(cut_d(shape)), pen_path(pen_d(lines, ox, oy))),
        )
        limits = ["--ink-mm", INK_CLEAR, "--bridge-mm", NECK, "--usable-mm", *USABLE]
        size = ["--size-mm", f"{w:.3f}", f"{h:.3f}"]
        check = subprocess.run(
            [sys.executable, CHECKER, piece, *size, *map(str, limits)],
            capture_output=True,
            text=True,
        )
        if check.returncode:
            failed.append(name)
            print(check.stdout + check.stderr, end="")

        col, row = index % COLS, index // COLS
        dx = MARGIN + col * pitch[0] + (cell[0] - w) / 2  # page coordinates
        dy = MARGIN + row * pitch[1] + (cell[1] - h) / 2
        placed.append((dx, dy, dx + w, dy + h))
        tags.append(translate(shape, dx, dy))
        cuts.append(cut_d(shape, dx, dy))
        pens.append(pen_d(lines, dx + ox, dy + oy))
        labels.append(
            f'<text x="{MARGIN + col * pitch[0] + 0.3:.2f}" y="{MARGIN + row * pitch[1] + 2:.2f}">'
            f"{number} {name} {w:.1f}x{h:.1f}</text>",
        )

    # Design Space puts each unattached layer at the mat origin by its own bounding box.
    # Two pen ticks on waste stock give the pen layer the bounding box of the cut layer,
    # so the layers stay registered with or without Attach.
    x0, y0, x1, y1 = (
        pick(side) for pick, side in zip((min, min, max, max), zip(*placed))
    )
    ticks = [
        LineString([(x0, y0), (x0 + TICK, y0)]),
        LineString([(x1 - TICK, y1), (x1, y1)]),
    ]
    assert all(unary_union(tags).distance(tick) >= 1.0 for tick in ticks), (
        "registration tick touches a tag"
    )
    pens.append(pen_d(ticks))
    cut_all, pen_all = " ".join(cuts), " ".join(pens)
    boxes = []
    for d in (cut_all, pen_all):
        xy = [float(v) for v in re.findall(r"\d+\.\d+", d)]
        boxes.append((min(xy[0::2]), min(xy[1::2]), max(xy[0::2]), max(xy[1::2])))
    assert boxes[0] == boxes[1], f"cut and pen bounding boxes differ: {boxes}"
    sheet = OUT / "sheet.svg"
    sheet.write_text(svg(*SHEET, cut_path(cut_all), pen_path(pen_all)))  # A4 page

    legend = (
        f"A4 {SHEET[0]:g} x {SHEET[1]:g} mm | dashed: job area {USABLE[0]:g} x {USABLE[1]:g} mm, "
        f"{MARGIN} mm from every edge | red edge: CUT | blue: PEN {PEN_TIP} mm ({STYLE}, "
        f"{WEIGHT if STYLE != 'line' else PEN_TIP} mm line) | number ink {NUMBER_BOX:g} mm high"
    )
    preview = svg(
        *SHEET,
        f'<rect width="{SHEET[0]}" height="{SHEET[1]}" fill="#b8c4cc"/>',
        f'<rect x="{MARGIN}" y="{MARGIN}" width="{USABLE[0]}" height="{USABLE[1]}" fill="none" '
        'stroke="#555555" stroke-width="0.25" stroke-dasharray="2 1.5"/>',
        cut_path(cut_all, 'stroke="#c0392b" stroke-width="0.3" '),
        pen_path(pen_all),
        f'<g font-family="Helvetica, Arial, sans-serif" font-size="1.7" fill="#222222">{"".join(labels)}</g>',
        f'<text x="{MARGIN}" y="{SHEET[1] - 3}" font-family="Helvetica, Arial, sans-serif" '
        f'font-size="2.3" fill="#222222">{legend}</text>',
    )
    (OUT / "preview.svg").write_text(preview)

    print(
        f"Wrote {sheet.name}: artwork {x1 - x0:.2f} x {y1 - y0:.2f} mm, job area {USABLE[0]:g} x {USABLE[1]:g} mm",
    )
    print(
        f"FAIL: {', '.join(failed)}"
        if failed
        else "PASS: all 20 tags measured by check_design.py",
    )
    return int(bool(failed))


if __name__ == "__main__":
    sys.exit(main())
