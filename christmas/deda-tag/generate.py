# /// script
# requires-python = ">=3.10"
# dependencies = ["shapely>=2.1,<3", "fonttools>=4.50"]
# ///
"""Generate a 60 x 130 mm Christmas tree tag in two layers, Cricut Maker 5, cut only.

Run: uv run --script generate.py
Layer 1 (white): the tree with a hanging hole.
Layer 2 (green): the same tree and hole, with the name cut out so the white shows through.
Writes the Design Space sheet, a labelled preview and one analysis file per layer,
then measures both layers with the design-cricut checker. Exits nonzero on any failure.
"""

import subprocess
import sys
from pathlib import Path

from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont
from shapely import Point, Polygon, box, unary_union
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

# Name cut-out (mm): Nunito ExtraBold (SIL OFL, see OFL.txt), the letters of NAME only.
NAME = "Děda"
FONT = OUT / "Nunito-ExtraBold-Deda.ttf"
CAP = 18.0  # height of the capital D
BRIDGE = 2.2  # width of the card that holds the inside of a letter (green, glued to white)
SLIT = {"D": "down", "ě": "right", "d": "left", "a": "left"}  # side of the stencil slit
MARK_CLEAR = 2.2  # card between the caron and the e
LETTER_GAP = 5.0# blank between two stacked letters
NAME_TOP = 27.0
ROUND = 0.8  # corner radius on every outline
FLATTEN = 0.02  # worst-case curve flattening error of a glyph, mm

# Limits (mm), design choices for ~200 gsm cardstock
HOLE_MIN = 2.5  # narrowest cut-out: the caron arms
BRIDGE_MIN = 1.8
EDGE_MIN = 3.0  # cut-out to outline


class FlatPen(BasePen):
    """Collect the contours of a glyph as lists of points, curves flattened."""

    def __init__(self, glyph_set):
        super().__init__(glyph_set)
        self.rings, self.ring = [], []

    def _moveTo(self, pt):
        self.ring = [pt]

    def _lineTo(self, pt):
        self.ring.append(pt)

    def _curveToOne(self, p1, p2, p3):
        p0 = self.ring[-1]
        for i in range(1, 17):  # 16 steps: error far below FLATTEN at this size
            t = i / 16
            k = ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t**3)
            self.ring.append(
                tuple(sum(w * p[j] for w, p in zip(k, (p0, p1, p2, p3))) for j in (0, 1)),
            )

    def _closePath(self):
        self.rings.append(self.ring)


def glyph(font, char):
    """Glyph outline in font units, y up, even-odd so counters stay holes."""
    glyph_set = font.getGlyphSet()
    pen = FlatPen(glyph_set)
    glyph_set[font.getBestCmap()[ord(char)]].draw(pen)
    polys = [Polygon(ring).buffer(0) for ring in pen.rings]  # buffer(0): repair overlaps
    # Nonzero winding: contours that turn like the biggest one add ink, the others are counters.
    turn = [Polygon(ring).exterior.is_ccw for ring in pen.rings]
    main = turn[max(range(len(polys)), key=lambda i: polys[i].area)]
    ink = unary_union([p for p, t in zip(polys, turn) if t == main])
    return ink.difference(unary_union([p for p, t in zip(polys, turn) if t != main]))


def bridged(shape, side):
    """Open every counter to the outside with a slit through the stroke on one side."""
    x0, _, x1, y1 = shape.bounds
    b = BRIDGE / 2
    slits = []
    for part in getattr(shape, "geoms", [shape]):
        for counter in part.interiors:
            cx, cy = Polygon(counter).centroid.coords[0]
            slits.append(
                {
                    "down": box(cx - b, cy, cx + b, y1 + 1),
                    "left": box(x0 - 1, cy - b, cx, cy + b),
                    "right": box(cx, cy - b, x1 + 1, cy + b),
                }[side],
            )
    return shape.difference(unary_union(slits)) if slits else shape


def name_shape():
    """Letters stacked top to bottom, each centred on the tag axis."""
    font = TTFont(FONT)
    k = CAP / glyph(font, NAME[0]).bounds[3]  # mm per font unit, from the capital
    parts, y = [], NAME_TOP
    for char in NAME:
        shape = scale(glyph(font, char), k, -k, origin=(0, 0))  # y down
        shape = bridged(shape, SLIT[char])
        marks = sorted(getattr(shape, "geoms", [shape]), key=lambda g: g.centroid.y)
        if len(marks) > 1:  # the caron: lift it clear of the letter so the card between holds
            body = unary_union(marks[1:])
            lift = max(0.0, MARK_CLEAR - marks[0].distance(body))
            shape = unary_union([translate(marks[0], 0, -lift), body])
        x0, y0, x1, y1 = shape.bounds
        parts.append(translate(shape, CX - (x0 + x1) / 2, y - y0))
        y += (y1 - y0) + LETTER_GAP
    return unary_union(parts).simplify(FLATTEN / 4)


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
    return scale(
        translate(shape, -x0, -y0), W / (x1 - x0), H / (y1 - y0), origin=(0, 0)
    )


def hole():
    return Point(CX, HOLE_Y).buffer(HOLE_D / 2, quad_segs=32)


# --- SVG output ------------------------------------------------------------------------
def cut_d(shape):
    shape = orient(shape)
    rings = (shape.exterior, *shape.interiors)
    return " ".join(
        "M" + " L".join(f"{x:.3f} {y:.3f}" for x, y in r.coords[:-1]) + " Z"
        for r in rings
    )


def svg(width, height, *body):
    head = f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.3f}mm" height="{height:.3f}mm"'
    return "\n".join(
        [f'{head} viewBox="0 0 {width:.3f} {height:.3f}">', *body, "</svg>", ""]
    )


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
    print(
        f"name is {margin:.2f} mm from the edge, {letters.bounds[3] - letters.bounds[1]:.1f} mm tall"
    )

    pieces = OUT / "pieces"
    pieces.mkdir(exist_ok=True)
    failed = []
    for name, shape in (("white", white), ("green", green)):
        piece = pieces / f"{name}.svg"
        piece.write_text(
            svg(W, H, path("cut", WHITE if name == "white" else GREEN, shape))
        )
        limits = [
            "--hole-mm",
            HOLE_MIN,
            "--bridge-mm",
            BRIDGE_MIN,
            "--edge-mm",
            EDGE_MIN,
        ]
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
        (
            ("1 white", [white]),
            ("2 green", [green]),
            ("glued: green on white", [white, green]),
        ),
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
