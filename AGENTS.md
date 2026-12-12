# Repository instructions

Read README.md for the project's purpose. Before editing, read applicable
nested AGENTS.md files; their instructions apply to their directory trees.

Keep one authored source for each concern. Preserve native package layouts.
Name commands and executable helpers with verbs. Document actual commands
and project invariants here as they are introduced.

## Layout

One folder per project: `<category>/<project>/`. A category is an occasion, for example `christmas`.
Do not repeat the category in the project name. List each project in README.md under its category.

A generated project holds `generate.py` and the files that it writes.

- Tracked: `generate.py`, `sheet.svg`, `preview.svg`.
- Ignored: `pieces/` and `*.png`. The generator or a renderer makes them again.

A project without a generator (for example `christmas/advent-tree`) holds its SVG files as the source.

Store only the final files. Do not put a version in a file name or in the text. Git keeps the history.

## Instructions for the user

The repository is public. README.md is for people who download the SVG files and cut them.
They do not run the generator, so keep generator details in this file, not in README.md.

README.md holds the one procedure to draw and cut in one load. The author had a failed cut on 2026-12-11.
When a project is added or changed, update its row in the README table: file, size, pen layers, cut layer.
Also add or update its picture above the table.
When the procedure changes, say in "Where each step comes from" where each fact comes from.

The files are under CC BY-NC 4.0 (`LICENSE`): use with the author's name, no sale.
Do not add material that the author cannot license in this way.

## Commands

- Make and check a project: `uv run --script <category>/<project>/generate.py`.
  It writes `sheet.svg`, `preview.svg` and `pieces/` next to itself.
  It exits nonzero when a piece fails `check_design.py`.
- Render a preview on macOS:
  `sips -s format png -Z 2400 <category>/<project>/preview.svg --out <category>/<project>/preview.png`.

## Invariants

- Design with the `design-cricut` skill. The generator needs its checker at
  `~/.agents/skills/design-cricut/scripts/check_design.py`.
- Geometry is in millimetres, from named parameters at the top of `generate.py`.
- The pen layer and the cut layer of a sheet have the same bounding box.
  Design Space places layers that are not attached by their own size.
  This is the probable cause of the shifted numbers in `christmas/numbers` on 2026-12-11.
  The Design Space log confirms that the failed run was two jobs with an unload between them.
- The repository cannot hold a finished Design Space project. Design Space saves projects in the Cricut cloud
  and has no export. Cricut keeps a project with an uploaded image private, so a share link is not possible
  (checked 2026-12-12). The SVG file and the README procedure are the deliverable.
- This repository has no releases and no CHANGELOG.
