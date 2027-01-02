# /// script
# requires-python = ">=3.11"
# dependencies = ["shapely>=2.1,<3"]
# ///
"""Generate one row of four black vinyl numbers and check the individual cuts."""

import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

OUTPUT = Path(__file__).resolve().parent
CHECKER = Path.home() / ".agents/skills/design-cricut/scripts/check_design.py"
MAX_SIDE_MM = 8
HEIGHT_MM = 7.5
PITCH_MM = 9
MIN_STROKE_MM = 1.5
MIN_GAP_MM = 3
USABLE_MM = (40, 15)  # 50 x 25 mm vinyl, with space for placement
WIDTHS_MM = {"1": 5, "2": 6, "3": 6, "4": 6.5}

OUTLINES = {
    "1": (
        (0, 1.75), (2.15, 0), (3.3, 0), (3.3, 5.9),
        (5, 5.9), (5, 7.5), (0, 7.5), (0, 5.9),
        (1.7, 5.9), (1.7, 2.4), (0, 3.8),
    ),
    "2": (
        (0, 1.1), (1.1, 0), (4.9, 0), (6, 1.1), (6, 3.15),
        (5.15, 4), (2.05, 5.55), (1.7, 5.9), (6, 5.9), (6, 7.5),
        (0, 7.5), (0, 5.15), (0.95, 4.2), (4.1, 2.625),
        (4.4, 2.325), (4.4, 1.9), (4.1, 1.6), (1.9, 1.6),
        (1.6, 1.9), (1.6, 2.5), (0, 2.5),
    ),
    "3": (
        (0, 1.1), (1.1, 0), (4.9, 0), (6, 1.1), (6, 3),
        (5.5, 3.75), (6, 4.5), (6, 6.4), (4.9, 7.5), (1.1, 7.5),
        (0, 6.4), (0, 5.1), (1.6, 5.1), (1.6, 5.6),
        (1.9, 5.9), (4.1, 5.9), (4.4, 5.6), (4.4, 4.9),
        (4.05, 4.55), (2.4, 4.55), (2.4, 2.95), (4.05, 2.95),
        (4.4, 2.6), (4.4, 1.9), (4.1, 1.6), (1.9, 1.6),
        (1.6, 1.9), (1.6, 2.4), (0, 2.4),
    ),
    "4": (
        (2.35, 0), (4.2, 0), (1.85, 4.4), (4.1, 4.4), (4.1, 2.35),
        (5.7, 2.35), (5.7, 4.4), (6.5, 4.4), (6.5, 6),
        (5.7, 6), (5.7, 7.5), (4.1, 7.5), (4.1, 6),
        (0, 6), (0, 4.4),
    ),
}


def draw_digit(digit, x_offset=0, y_offset=0, layer="cut"):
    points = " L ".join(
        f"{x + x_offset:g} {y + y_offset:g}" for x, y in OUTLINES[digit]
    )
    return f'<path id="{layer}" fill="#000000" d="M {points} Z"/>'


def make_svg(width, height, elements):
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:g}mm" '
        f'height="{height:g}mm" viewBox="0 0 {width:g} {height:g}">',
        *elements,
        "</svg>",
        "",
    ])


def check_digit(digit, folder):
    width = WIDTHS_MM[digit]
    xs, ys = zip(*OUTLINES[digit], strict=True)
    if (min(xs), min(ys), max(xs), max(ys)) != (0, 0, width, HEIGHT_MM):
        raise ValueError(f"Unexpected size or origin for {digit}")
    if max(width, HEIGHT_MM) > MAX_SIDE_MM:
        raise ValueError(f"Number {digit} exceeds the {MAX_SIDE_MM} mm square")
    path = folder / f"{digit}.svg"
    path.write_text(make_svg(width, HEIGHT_MM, [draw_digit(digit)]), encoding="utf-8")
    subprocess.run(
        [
            sys.executable, str(CHECKER), str(path),
            "--size-mm", str(width), str(HEIGHT_MM),
            "--usable-mm", *map(str, USABLE_MM),
            "--bridge-mm", str(MIN_STROKE_MM),
        ],
        check=True,
    )


def make_preview():
    # The squares show the space on the controllers. Only the preview has them.
    cell = MAX_SIDE_MM + 2
    width = cell * len(WIDTHS_MM)
    elements = [f'<rect width="{width}" height="{cell}" fill="#f3f5f5"/>']
    for index, (digit, size) in enumerate(WIDTHS_MM.items()):
        left = index * cell
        elements.append(
            f'<rect x="{left + 1}" y="1" width="{MAX_SIDE_MM}" height="{MAX_SIDE_MM}" '
            'fill="#ffffff" stroke="#79999e" stroke-width="0.08"/>'
        )
        elements.append(
            draw_digit(digit, left + (cell - size) / 2, (cell - HEIGHT_MM) / 2, f"digit-{digit}")
        )
    return make_svg(width, cell, elements)


def generate():
    digits = tuple(WIDTHS_MM)
    width = (len(digits) - 1) * PITCH_MM + WIDTHS_MM[digits[-1]]
    usable_width, usable_height = USABLE_MM
    if width > usable_width or usable_height < HEIGHT_MM:
        raise ValueError("The row exceeds the usable vinyl")
    if any(PITCH_MM - WIDTHS_MM[digit] < MIN_GAP_MM for digit in digits[:-1]):
        raise ValueError("Too little space to separate the numbers")

    # Measure each shape in isolation. Keep only the complete row for upload.
    with TemporaryDirectory() as folder:
        for digit in digits:
            check_digit(digit, Path(folder))

    layers = [
        draw_digit(digit, index * PITCH_MM, layer=f"cut-{digit}")
        for index, digit in enumerate(digits)
    ]
    (OUTPUT / "sheet.svg").write_text(make_svg(width, HEIGHT_MM, layers), encoding="utf-8")
    (OUTPUT / "preview.svg").write_text(make_preview(), encoding="utf-8")
    print(f"PASS: four numbers, one {width:g} x {HEIGHT_MM:g} mm row")


if __name__ == "__main__":
    generate()
