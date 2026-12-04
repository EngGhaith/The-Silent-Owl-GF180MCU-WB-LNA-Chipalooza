"""List every text label in a layout, with layer and position.

The port names differ between the two branches -- rf_in vs rf_in_pad and so
on -- and guessing wrong makes add_rf_blockers.py silently mark nothing.

usage: python3 labels.py <gds> [topcell]
"""
import sys

import klayout.db as kdb

ly = kdb.Layout(); ly.read(sys.argv[1])
top = ly.cell(sys.argv[2]) if len(sys.argv) > 2 else ly.top_cells()[0]
dbu = ly.dbu
NUM = {34: "m1", 36: "m2", 42: "m3", 46: "m4", 81: "m5", 30: "poly", 22: "comp"}

seen = {}
for num, nm in NUM.items():
    lt = ly.find_layer(num, 10)
    if lt is None:
        continue
    for s in top.begin_shapes_rec(lt).each():
        if not s.shape().is_text():
            continue
        t = s.shape().text.transformed(s.trans())
        seen.setdefault((t.string, nm), []).append((t.x * dbu, t.y * dbu))

print("%s: %d distinct label/layer pairs" % (top.name, len(seen)))
for (name, nm), pts in sorted(seen.items()):
    x, y = pts[0]
    print("   %-16s %-5s x%-4d first at (%9.3f,%9.3f)" % (name, nm, len(pts), x, y))
