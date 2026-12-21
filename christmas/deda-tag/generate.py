# /// script
# requires-python = ">=3.10"
# dependencies = ["shapely>=2.1,<3"]
# ///
"""Generate a 60 x 130 mm Christmas tree tag in two layers, Cricut Maker 5, cut only.

Run: uv run --script generate.py
Layer 1 (white): the tree with a hanging hole.
Layer 2 (green): the same tree and hole, with the name cut out so the white shows through.
Writes the Design Space sheet, a labelled preview and one analysis file per layer,
then measures both layers with the design-cricut checker. Exits nonzero on any failure.
"""

import math
import subprocess
import sys
from pathlib import Path

from shapely import LineString, Point, Polygon, box, unary_union
from shapely.affinity import scale, translate
from shapely.geometry.polygon import orient

OUT = Path(__file__).parent
CHECKER = Path.home() / ".agents/skills/design-cricut/scripts/check_design.py"

# Finished tag (mm)
W, H = 60.0, 130.0
CX = W / 2
WHITE, GREEN = "#f2f2f2", "#2e7d32"  # cardstock colours in Design Space

# Hanging hole
HOLE_D = 5.0
HOLE_Y = 8.0
TIP_R = HOLE_Y  # rounded tip around the hole: 5.5 mm of card between hole and edge

# Name cut-out "Děda" (mm). Strokes are flat-capped, so the ink is STROKE wide.
STROKE = 2.6  # width of a letter stroke
GAP = 2.4 # stencil gap that lets a counter hang on the card (green, glued to white)
CAP = 15.0  # centreline height of D and d
XH = 11.0  # centreline height of e and a
LETTER_GAP = 4.5  # blank between two stacked letters
NAME_TOP = 28.0
ROUND = 0.8  # corner radius on every outline
STEP = 3  # degrees per arc segment: worst-case flattening error 0.004 mm

# Limits (mm), design choices for ~200 gsm cardstock
HOLE_MIN = 2.5  # narrowest cut-out: the caron arms
BRIDGE_MIN = 1.8
EDGE_MIN = 3.0  # cut-out to outline


def arc(cx, cy, rx, ry, a0, a1):
    n = max(2, round(abs(a1 - a0) / STEP))
    angles = [math.radians(a0 + (a1 - a0) * i / n) for i in range(n + 1)]
    return [(cx + rx * math.cos(a), cy + ry * math.sin(a)) for a in angles]


def ink(points):
    return LineString(points).buffer(STROKE / 2, cap_style="flat", join_style="round")


def stem_and_bowl(stem_top, height, width):
    """d-like letter: stem on the right, bowl open at the bottom right.

    The bowl is a C: it joins the stem at the top and stops GAP short of it at the bottom.
    """
    s, rx = STROKE / 2, 5.0
    y0 = height - XH  # top of the bowl
    stem = [(width, stem_top - s), (width, height + s)]
    bowl = (
        [(width, y0), (rx, y0)]
        + arc(rx, y0 + XH / 2, rx, XH / 2, -90, -270)[1:]
        + [(width - s - GAP, height)]
    )
    return unary_union([ink(stem), ink(bowl)])


def letter_d():
    return stem_and_bowl(0, CAP, XH)


def letter_a():
    return stem_and_bowl(CAP - XH, CAP, XH)  # same bowl, stem as tall as the bowl


def letter_cap_d():
    s, cw, rx = STROKE / 2, 12.0, 6.5
    stem = [(0, -s), (0, CAP + s)]
    bowl = (
        [(0, 0), (cw - rx, 0)]
        + arc(cw - rx, CAP / 2, rx, CAP / 2, -90, 90)[1:]
        + [(s + GAP, CAP)]
    )
    return unary_union([ink(stem), ink(bowl)])


def letter_e_caron():
    """e with its bar joined at the right and broken at the left, plus the caron."""
    s, r = STROKE / 2, XH / 2
    ring = arc(r, r, r, r, 0, -300)
    bar = [(2 * r, r), (s + GAP, r)]
    caron = [(r - 3.5, -9.0), (r, -5.2), (r + 3.5, -9.0)]
    return unary_union([ink(ring), ink(bar), ink(caron)])


LETTERS = [letter_cap_d, letter_e_caron, letter_d, letter_a]  # D ě d a


def name_shape():
    """Letters stacked top to bottom, each centred on the tag axis."""
    parts, y = [], NAME_TOP
    for build in LETTERS:
        shape = build()
        x0, y0, x1, y1 = shape.bounds
        parts.append(translate(shape, CX - (x0 + x1) / 2, y - y0))
        y += (y1 - y0) + LETTER_GAP
    shape = unary_union(parts)
    return shape.buffer(-ROUND / 2).buffer(ROUND / 2)  # round convex corners


# --- The tree --------------------------------------------------------------------------
def tree():
    tip = Point(CX, HOLE_Y).buffer(TIP_R, quad_segs=32)
    tiers = [
        unary_union([tip, Point(CX - 20, 50), Point(CX + 20, 50)]).convex_hull,
        Polygon([(CX, 18), (CX - 27, 88), (CX + 27, 88)]),
        Polygon([(CX, 45), (CX - 30, 118), (CX + 30, 118)]),
        box(CX - 6.5, 112, CX + 6.5, H),  # trunk
    ]
    shape = unary_union(tiers)
    shape = shape.buffer(ROUND).buffer(-2 * ROUND).buffer(ROUND)
    x0, y0, x1, y1 = shape.bounds  # rounding trims the corners: stretch back to W x H
    return scale(translate(shape, -x0, -y0), W / (x1 - x0), H / (y1 - y0), origin=(0, 0))


def hole():
    return Point(CX, HOLE_Y).buffer(HOLE_D / 2, quad_segs=32)


# --- SVG output ------------------------------------------------------------------------
def cut_d(shape):
    shape = orient(shape)
    rings = (shape.exterior, *shape.interiors)
    return " ".join(
        "M" + " L".join(f"{x:.3f} {y:.3f}" for x, y in r.coords[:-1]) + " Z" for r in rings
    )


def svg(width, height, *body):
    head = f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.3f}mm" height="{height:.3f}mm"'
    return "\n".join([f'{head} viewBox="0 0 {width:.3f} {height:.3f}">', *body, "</svg>", ""])


def path(ident, fill, shape, extra=""):
    return f'<path id="{ident}" fill="{fill}" {extra}d="{cut_d(shape)}"/>'


def main() -> int:
    outline = tree()
    assert abs(outline.bounds[2] - W) < 0.05 and abs(outline.bounds[3] - H) < 0.05, (
        f"tree is {outline.bounds[2]:.2f} x {outline.bounds[3]:.2f} mm"
    )
    cut_hole, letters = hole(), name_shape()
    white = outline.difference(cut_hole)
    green = white.difference(letters)
    margin = outline.boundary.distance(letters)
    assert margin >= EDGE_MIN, f"name is {margin:.2f} mm from the edge"
    assert letters.distance(cut_hole) >= EDGE_MIN, "name touches the hole"
    print(f"name is {margin:.2f} mm from the edge, {letters.bounds[3] - letters.bounds[1]:.1f} mm tall")

    pieces = OUT / "pieces"
    pieces.mkdir(exist_ok=True)
    failed = []
    for name, shape in (("white", white), ("green", green)):
        piece = pieces / f"{name}.svg"
        piece.write_text(svg(W, H, path("cut", WHITE if name == "white" else GREEN, shape)))
        limits = ["--hole-mm", HOLE_MIN, "--bridge-mm", BRIDGE_MIN, "--edge-mm", EDGE_MIN]
        check = subprocess.run(
            [sys.executable, CHECKER, piece, "--size-mm", str(W), str(H), "--mat", "12x12",
             "--usable-mm", "190", "270", *map(str, limits)],
            capture_output=True,
            text=True,
        )  # fmt: skip
        print(f"{name}: {'FAIL' if check.returncode else 'ok'}")
        print(check.stdout + check.stderr, end="")
        if check.returncode:
            failed.append(name)

    # Both layers sit at the same place. Design Space cuts each colour on its own mat.
    (OUT / "sheet.svg").write_text(
        svg(W, H, path("cut-white", WHITE, white), path("cut-green", GREEN, green)),
    )

    gap, pad = 12.0, 6.0
    total = 3 * W + 2 * gap + 2 * pad
    panels = []
    for i, (label, layers) in enumerate(
        (("1 white", [white]), ("2 green", [green]), ("glued: green on white", [white, green])),
    ):
        dx = pad + i * (W + gap)
        group = "".join(
            path(f"p{i}{j}", WHITE if layer is white else GREEN, translate(layer, dx, pad),
                 'stroke="#c0392b" stroke-width="0.3" ')
            for j, layer in enumerate(layers)
        )  # fmt: skip
        panels.append(
            group
            + f'<text x="{dx}" y="{H + pad + 5}" font-size="3" fill="#222222">{label}</text>',
        )
    legend = f"{W:g} x {H:g} mm | red edge: CUT | the name is cut out of the green layer | hole {HOLE_D:g} mm"
    (OUT / "preview.svg").write_text(
        svg(
            total, H + 2 * pad + 12,
            f'<rect width="{total}" height="{H + 2 * pad + 12}" fill="#b8c4cc"/>',
            f'<g font-family="Helvetica, Arial, sans-serif">{"".join(panels)}'
            f'<text x="{pad}" y="{H + pad + 10}" font-size="2.6" fill="#222222">{legend}</text></g>',
        ),
    )  # fmt: skip
    print("FAIL: " + ", ".join(failed) if failed else "PASS: both layers measured")
    return int(bool(failed))


if __name__ == "__main__":
    sys.exit(main())
