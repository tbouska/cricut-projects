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
Each project folder has a `README.md`: file, size, material, one table row for each layer
(operation, pen or cardstock colour, what it draws or cuts) and numbered steps. No project is done without it.
The author is a Maker 5 beginner: those steps are complete, from upload to Unload, with no step behind a link.
When the README.md procedure changes, change the project steps too.
When a layer changes, update that table and give the author the layer colours in the report.
When a project is added or changed, update its row in the README table: file, size, pen layers, cut layer. Also add or update its picture above the table.
When the procedure changes, say in "Where each step comes from" where each fact comes from.

The files are under CC BY-NC 4.0 (`LICENSE`): use with the author's name, no sale.
Do not add material that the author cannot license in this way.

## Sync with Design Space

The repository is the source. A saved Design Space project is a copy that a person makes by hand with
README steps 1 to 10. Nothing syncs it. Design Space saves projects in the Cricut cloud and has no export
and no import. Cricut keeps a project with an uploaded image private, so a share link is not possible
(checked 2026-12-12).

- The README gives no name for the copy. Each person names their own project. The author removed a
  "Save as" column on 2026-12-13 because it could confuse. Do not add it again.
- The author's saved projects are copied to the private repository `tbouska/cricut-projects-private`.
  Its README lists which Design Space project belongs to which file here.
- When you change a tracked SVG file, tell the author in the report, as a required step: delete the
  Design Space project and the old upload, and make the project again from the new file.
- Change shapes only in this repository. In Design Space, set only operation, pen and Attach.
- To check a saved project against a file here, use the `compare` command of the `backup-cricut-projects` skill.
  It checks layer names, operations, hidden layers, Attach, mirror, and the place and size of each layer.
  This check is the sync check. Do not add dates or version text for it.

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
  This is the probable cause of the shifted numbers in `christmas/secret-santa-numbers` on 2026-12-11.
  The Design Space log confirms that the failed run was two jobs with an unload between them.
- The SVG file and the README procedure are the deliverable. See "Sync with Design Space".
- This repository has no releases and no CHANGELOG.
