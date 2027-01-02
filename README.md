# cricut-projects

Vinyl and cardstock projects for the Cricut Maker 5. Upload one SVG file per project to Design Space.
You can use the files if you name the author and do not sell them. See [Licence](#licence).

## Projects

To get a file, click its name in the table. Then click the download button.
For vinyl, click the project name to open its cutting instructions. Leave the pen holder empty.

### christmas

<img src="christmas/secret-santa-numbers/preview.svg" alt="Numbers 1 to 20 on Christmas tags" width="330"> <img src="christmas/advent-tree/advent-tree.svg" alt="Advent tree with ornaments 1 to 24" width="330">

<img src="christmas/deda-tag/preview.svg" alt="Two-layer tree tag with the name Děda" width="500">

<img src="christmas/dress-voucher/preview.svg" alt="Czech Christmas gift voucher for clothing" width="500">

<img src="christmas/spa-voucher/preview.svg" alt="Czech money card for a lavender spa weekend that holds a banknote" width="500">

| Project | File to upload | Size in Design Space | Pen layers | Cut layer |
|---|---|---|---|---|
| **[secret-santa-numbers](christmas/secret-santa-numbers/README.md)**: 1 to 20 on 20 tags, one A4 sheet | [sheet.svg](christmas/secret-santa-numbers/sheet.svg) | W 19.07 cm, H 27.75 cm | 1: the numbers | the tag shapes |
| **[advent-tree](christmas/advent-tree/README.md)**: tree with ornaments 1 to 24, one A4 sheet | [advent-tree.svg](christmas/advent-tree/advent-tree.svg) | W 19.6 cm, H 27.6 cm | 8: black, dark green, green, light green, brown, gold, red, blue | the tree |
| **[deda-tag](christmas/deda-tag/README.md)**: tree tag with the name Děda cut out, two layers (white, green) that you glue | [sheet.svg](christmas/deda-tag/sheet.svg) | W 6 cm, H 13 cm | none | 2: white tree, green tree with the name |
| **[dress-voucher](christmas/dress-voucher/README.md)**: Czech gift voucher for clothing with a lace edge and cut-out trees, stars and snowflakes, valid in any shop for any amount, for a 21 x 10 cm envelope, one A4 sheet | [sheet.svg](christmas/dress-voucher/sheet.svg) | W 9.5 cm, H 20.5 cm (the card lies on its side) | 3: black, dark green, red | the card with its holes |
| **[spa-voucher](christmas/spa-voucher/README.md)**: Czech money card towards a lavender spa weekend, holds a 16.5 x 7.5 cm banknote by its corners, for a 22 x 11 cm envelope, one A4 sheet, light blue cardstock | [sheet.svg](christmas/spa-voucher/sheet.svg) | W 10.5 cm, H 21.5 cm (the card lies on its side) | 3: blue, purple, green | the card |
| **advent-tree test tag**: small practice piece (optional) | [advent-tree-test-tag.svg](christmas/advent-tree/advent-tree-test-tag.svg) | W 11 cm, H 3.4 cm | 2: black, green | the tag |

### home

<img src="home/name-labels/preview.svg" alt="Stickers with the names Janička, Lulu and Leni, a star and a heart" width="330">

<img src="home/controller-numbers/preview.svg" alt="Black numbers 1 to 4 for game controllers, each in an 8 mm square" width="330">

| Project | File to upload | Size in Design Space | Pen layers | Cut layer |
|---|---|---|---|---|
| **[name-labels](home/name-labels/README.md)**: five stickers 1 cm high, the names Janička, Lulu and Leni, a star and a heart, permanent vinyl in black, white and gold, cuts only | [sheet.svg](home/name-labels/sheet.svg) | W 4.5 cm, H 6.2 cm | none | 4: black (Janička alone), black (Lulu, the heart), white (the letters of Leni), gold (the star) |
| **[controller-numbers](home/controller-numbers/README.md)**, black permanent vinyl numbers 1 to 4 for four controllers. Each fits an 8 × 8 mm space. | [sheet.svg](home/controller-numbers/sheet.svg) | W 3.35 cm, H 0.75 cm for the row | none | 4 black Basic Cut layers in one Attach group |

Design Space has no project file that you can download or share.
Your saved project is a copy that you make from the SVG file.
If a file here changes after you made your project, your project is old.
Then delete your saved project and the old upload, and make the project again.

Each project folder has a `README.md` with the layers: which pen draws each one, and which material to cut.
Click the project name in the table to open it.

All pen lines are for a 0.4 mm pen.
Design Space can show all its lines in black after the upload. Click one line layer to see which lines it holds.
A `generate.py` file is the author's tool. You do not need it.

## Draw and cut in one load

Use these steps for cardstock projects with pen layers.

**The rule: put all layers in one Attach set. Start only when Design Space shows one load.**

If the pen and the cut run as two loads, Design Space puts each layer on the mat by its own size.
Then the drawing does not match the cut.

You need:

- A4 cardstock and a 30.5 × 30.5 cm mat.
- The cutting blade in the Tool Clamp (2).
- One 0.4 mm pen for the Maker 5 for each pen colour that you use.

### In Design Space

1. Start a new project. Make sure that the machine is Maker 5.
2. Click Upload in the panel to the left of the Canvas. Click Upload Image.
3. Click Browse and select the file that you downloaded. Click Continue, then click Upload.
   Expected result: the design is on the Canvas as one group.
   If it is not on the Canvas, select it in your uploads and click Add to Canvas.
4. Select the design. Compare W and H above the Canvas with the size in the table.
   If the size is different, keep the lock between W and H closed and type the W from the table.
5. In the Layers panel, click a layer that shows only thin lines. This is a pen layer.
6. If the table shows more than one pen layer, hold Shift and click each of the other line layers.
7. Open the Operation list above the Canvas. Select Pen.
   Expected result: each line layer shows Pen. The filled layer shows Basic Cut.
8. Click one pen layer. Click the colour square next to Operation. Select the pen from the project's `README.md`.
   Do this step for each pen layer. Design Space asks for each different pen.
   To use fewer pens, give more layers the same pen.
9. Press Cmd+A (Ctrl+A on Windows). Click Attach in the Layers panel.
   Expected result: the Layers panel shows one set with the name Attach. All layers are in it.
10. Save the project.
    The next time, open the saved project and start at step 11.
11. Click Make. Do not touch the machine.
12. Look at the list of loads.
    Expected result: there is only Load 1. Its picture shows the pen lines on the cut shapes.
13. If there is a Load 2, do not continue. Go back to the Canvas and do step 9 again.
14. Make sure that the load type is On Mat, the size is 30.5 cm x 30.5 cm, and Mirror is off.
15. Make sure that the design is fully in the top-left 21 x 29.7 cm of the mat picture.
    If it is not, move the design there. Do not turn it.
16. Go on to the material step. Select your cardstock as the material.

### At the machine

To stop a job at any time, click Cancel in Design Space. Wait until the machine stops. Then press Unload.

17. Put the A4 sheet on the mat. Use portrait direction and the top-left corner of the grid.
18. When Design Space shows the tools, push the pen into the Pen Holder (1) until it clicks.
    Keep the blade in the Tool Clamp (2).
19. Warning: the machine starts to draw immediately after it loads the mat. Do steps 17 and 18 first.
20. Put the mat under the two guides and against the rollers. Press the flashing Go/Pause button one time.
    Expected result: the machine loads the mat, measures it, and draws.
21. The machine stops after the drawing. Do not press Unload. Do not move the mat.
22. If Design Space asks for a different pen, change the pen. Then press Go/Pause.
    Do this step again for each pen.
23. When Design Space tells you to remove the pen, remove it.
    If the pen stays in the Pen Holder, it draws along the cut lines.
24. Press Go/Pause. The machine cuts.
25. When Design Space shows that the cut is complete, press Unload.

### Where each step comes from

| Steps | Source |
|---|---|
| 2, 3 | Cricut help: [How to upload images](https://help.cricut.com/hc/en-us/articles/360009556313-How-to-upload-images-into-Design-Space) |
| 5, 7, 8 | Cricut help: [Selecting Operation](https://help.cricut.com/hc/en-us/articles/26922998476183-Design-Space-Selecting-Operation) |
| 6 | A tutorial, not Cricut. If Shift does not add a layer, do step 7 for one layer at a time. |
| 9 | Cricut help: [How to use Attach](https://help.cricut.com/hc/en-us/articles/360009380514-How-to-use-Attach-in-Design-Space) |
| 12, 13, 14 | The author's Design Space screen on 2026-12-11. It showed Load 1 and Load 2, On Mat, 30.5 cm x 30.5 cm. |
| 18, 22, 23 | Cricut help: [Change tools in Maker 5](https://help.cricut.com/hc/en-us/articles/42954444882583-How-to-install-remove-and-change-tools-in-Cricut-Maker-5) |
| 20, 25 and the Cancel rule | Cricut help: [How to use Maker 5](https://help.cricut.com/hc/en-us/articles/42865106448279-How-to-use-Cricut-Maker-5) |
| 20, 21, 24 | The Design Space log of the author's Maker 5, 2026-12-11: load, draw, stop, Go/Pause, cut, in one job. |

Not confirmed:

- Step 15. The position where Design Space puts the design on the mat picture is not documented. Do the check.
- Step 22 on the author's machine. No job with more than one pen colour is in its log.
- That Design Space can show all lines in black comes from the author's screen on 2026-12-22.
- The Cricut help pages were read through a search summary, not directly.
- The steps at the machine are for the Maker 5 only.

The rule comes from a failed cut on 2026-12-11. The log shows two jobs: the pen job, an unload, then the knife job.
The numbers were cut off their tags.

## Licence

Copyright © 2026 Tomáš Bouška. The files are under [CC BY-NC 4.0](LICENSE).
You can use, change and share them if you name the author and link to this repository.
Do not sell the files or the things that you make from them.

The letters of deda-tag come from the font Nunito (weight 650). Nunito is under the SIL Open Font License 1.1 (`christmas/deda-tag/OFL.txt`).

The letters of dress-voucher, spa-voucher and name-labels come from the font [Relief SingleLine](https://github.com/isdat-type/Relief-SingleLine), under the SIL Open Font License 1.1 (`christmas/dress-voucher/OFL.txt`).
