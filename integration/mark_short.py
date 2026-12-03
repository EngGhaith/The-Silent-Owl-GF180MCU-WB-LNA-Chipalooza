"""Write marker GDS files pointing at the vbias_cs/vdd short.

Two files, because the short has two addresses:  one in slot_11 cell
coordinates (for editing gds/slot_11_edited.gds) and one in top-level chip
coordinates (for editing the assembled chip, where slot_11 sits at
318.96, 3875.65).

Markers go on layer 1003/0 -- unused by the PDK -- as a filled box over the
offending shape plus a large crosshair so it can be found when zoomed out.

usage: python3 mark_short.py <outdir>
"""
import os
import sys

import klayout.db as kdb

OUT = sys.argv[1] if len(sys.argv) > 1 else "."
SHORT = (90.000, 595.000, 95.000, 597.000)      # slot_11 cell coordinates
ANCHOR = (318.96, 3875.65)                      # slot_11 origin in the chip
ARM = 150.0                                     # crosshair half-length, um


def write(path, box, label):
    ly = kdb.Layout()
    ly.dbu = 0.001
    U = lambda v: int(round(v / ly.dbu))
    top = ly.create_cell("SHORT_MARKER")
    mark = ly.layer(1003, 0)
    cross = ly.layer(1004, 0)
    txt = ly.layer(1003, 10)

    x0, y0, x1, y1 = box
    top.shapes(mark).insert(kdb.Box(U(x0), U(y0), U(x1), U(y1)))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    top.shapes(cross).insert(kdb.Box(U(cx - ARM), U(cy - 0.5), U(cx + ARM), U(cy + 0.5)))
    top.shapes(cross).insert(kdb.Box(U(cx - 0.5), U(cy - ARM), U(cx + 0.5), U(cy + ARM)))
    top.shapes(txt).insert(kdb.Text("vbias_cs-vdd SHORT", U(cx + 3), U(cy + 3)))

    opt = kdb.SaveLayoutOptions()
    opt.write_context_info = False
    ly.write(path, opt)
    print("%-44s  marker box (%.3f,%.3f)-(%.3f,%.3f)   %s"
          % (os.path.basename(path), x0, y0, x1, y1, label))


write(os.path.join(OUT, "short_marker_slot11.gds"), SHORT,
      "slot_11 cell coordinates")
write(os.path.join(OUT, "short_marker_chip.gds"),
      (SHORT[0] + ANCHOR[0], SHORT[1] + ANCHOR[1],
       SHORT[2] + ANCHOR[0], SHORT[3] + ANCHOR[1]),
      "top-level chip coordinates")
