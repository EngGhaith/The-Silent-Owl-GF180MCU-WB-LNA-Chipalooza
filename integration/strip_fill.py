"""Remove the dummy fill from a layout, leaving everything else untouched.

Filled and unfilled variants of this design differ only on 22/4 (COMP dummy)
and 30/4 (Poly2 dummy) -- verified by a per-layer area comparison.  So the
unfilled variant of a block that only exists in filled form can be recovered
by deleting those two layers, without having to redo the work that was done
on the filled one.

usage: python3 strip_fill.py <in.gds> <out.gds> <topcell>
"""
import sys

import klayout.db as kdb

SRC, DST, TOP = sys.argv[1], sys.argv[2], sys.argv[3]
FILL = [(22, 4), (30, 4), (34, 4), (36, 4), (42, 4), (46, 4), (81, 4)]

ly = kdb.Layout(); ly.read(SRC)
dbu = ly.dbu
top = ly.cell(TOP)
for num, dt in FILL:
    li = ly.find_layer(num, dt)
    if li is None:
        continue
    r = kdb.Region(top.begin_shapes_rec(li)); r.merge()
    a = r.area() * dbu * dbu
    if a:
        print("  removing %d/%d  %.1f um2" % (num, dt, a))
    ly.clear_layer(li)
opt = kdb.SaveLayoutOptions()
opt.write_context_info = False
opt.gds2_max_vertex_count = 8000
ly.write(DST, opt)
print("wrote %s" % DST)
