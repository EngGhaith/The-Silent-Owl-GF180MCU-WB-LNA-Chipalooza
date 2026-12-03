"""Pull the slot_11 cell back out of the assembled chip GDS.

The chip top level is regenerated from scratch by "make gds-prefill", so
edits made there are not a deliverable until they are back in
gds/slot_11.gds, which is the file the harness actually reads.  This lifts
the cell and its whole subtree out, writes it with slot_11 as the only top
cell, and checks that nothing was lost on the way.

Written without KLayout PCell context information, like every other
sign-off file in this repository.

usage: python3 extract_slot11.py <chip.gds.gz> <out.gds>
"""
import sys

import klayout.db as kdb

SRC, DST = sys.argv[1], sys.argv[2]
CELL = "slot_11"

src = kdb.Layout()
src.read(SRC)
sc = src.cell(CELL)
if sc is None:
    raise SystemExit("no cell %s in %s" % (CELL, SRC))


def census(ly, cell):
    out = {}
    for li in ly.layer_indexes():
        i = ly.get_info(li)
        n = 0
        for s in cell.begin_shapes_rec(li).each():
            n += 1
        r = kdb.Region(cell.begin_shapes_rec(li))
        r.merge()
        if n or not r.is_empty():
            out[(i.layer, i.datatype)] = (n, round(r.area() * ly.dbu * ly.dbu, 3))
    return out


before = census(src, sc)
bb = sc.dbbox()

dst = kdb.Layout()
dst.dbu = src.dbu
dc = dst.create_cell(CELL)
dc.copy_tree(sc)                       # the cell and everything under it

after = census(dst, dst.cell(CELL))

print("slot_11 bbox (%.3f,%.3f)-(%.3f,%.3f)  %.3f x %.3f"
      % (bb.left, bb.bottom, bb.right, bb.top, bb.width(), bb.height()))
print("cells carried over: %d" % dst.cells())
bad = 0
for k in sorted(set(before) | set(after)):
    if before.get(k) != after.get(k):
        print("  MISMATCH %d/%d  chip %s  extracted %s"
              % (k[0], k[1], before.get(k), after.get(k)))
        bad += 1
print("layers compared: %d   differences: %d" % (len(set(before) | set(after)), bad))
if bad:
    raise SystemExit("extraction lost geometry -- not writing")

tops = [c.name for c in dst.top_cells()]
if tops != [CELL]:
    raise SystemExit("unexpected top cells after extraction: %s" % tops)

opt = kdb.SaveLayoutOptions()
opt.write_context_info = False
opt.gds2_max_vertex_count = 8000
dst.write(DST, opt)
print("wrote %s" % DST)
print("pcell proxies: %d" % sum(1 for c in dst.each_cell() if c.is_pcell_variant()))
