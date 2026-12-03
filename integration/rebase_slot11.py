"""Move the slot_11 contents so the harness's own anchor puts them where we drew them.

The placement currently lives in the instance transform inside the assembled
chip (origin at 318.96, 3875.65).  That transform is not part of the
deliverable:  scripts/get_project_gds.sh always emits

    getcell slot_11 child 0 0 parent 375.76 3820.65

so the geometry has to move by (anchor_current - anchor_harness) to land in
the same place.  The origin moves one way and the contents the other, which
is easy to get backwards -- the check is that the result sits inside the
slot's 0..1274.25 and below the frame edge at 925.595.

usage: python3 rebase_slot11.py <in.gds> <out.gds> [--from X Y] [--to X Y]
"""
import sys

import klayout.db as kdb

SRC, DST = sys.argv[1], sys.argv[2]
CUR = (318.96, 3875.65)          # where the cell origin sits in the edited chip
ANCHOR = (375.76, 3820.65)       # where the harness will put it
a = sys.argv[3:]
while a:
    if a[0] == "--from":
        CUR = (float(a[1]), float(a[2])); a = a[3:]
    elif a[0] == "--to":
        ANCHOR = (float(a[1]), float(a[2])); a = a[3:]
    else:
        raise SystemExit("unknown argument %s" % a[0])

DX, DY = CUR[0] - ANCHOR[0], CUR[1] - ANCHOR[1]
print("origin now at (%.2f, %.2f);  harness anchors at (%.2f, %.2f)"
      % (CUR[0], CUR[1], ANCHOR[0], ANCHOR[1]))
print("contents shift by (%+.2f, %+.2f)" % (DX, DY))

ly = kdb.Layout()
ly.read(SRC)
dbu = ly.dbu
top = ly.cell("slot_11")
if top is None:
    raise SystemExit("no slot_11 in %s" % SRC)


def census(cell):
    out = {}
    for li in ly.layer_indexes():
        i = ly.get_info(li)
        n = 0
        for s in cell.begin_shapes_rec(li).each():
            n += 1
        r = kdb.Region(cell.begin_shapes_rec(li))
        r.merge()
        if n:
            out[(i.layer, i.datatype)] = (n, round(r.area() * dbu * dbu, 3))
    return out


before = census(top)
bb0 = top.dbbox()

# NOT Cell#transform_into: that rewrites the child cells in place, and the
# children here are instantiated many times over, so their shapes end up in
# the wrong places relative to each other.  Measured: identical shape counts
# but ~23000 um2 less merged metal per layer.
#
# Wrapping slot_11 in a new translated parent is lossless but adds a level
# of hierarchy, which would push the pad-routing labels one cell further
# from the top and make the LVS port problem worse.  So shift in place:
# slot_11's OWN shapes, and the transforms of its direct instances.  The
# child cells are not touched, so nothing can be double-applied.
t = kdb.Trans(0, False, int(round(DX / dbu)), int(round(DY / dbu)))
for li in ly.layer_indexes():
    top.shapes(li).transform(t)
for inst in list(top.each_inst()):
    top.transform(inst, t)

bb1 = top.dbbox()
after = census(top)

print()
print("before (%9.3f,%9.3f)-(%9.3f,%9.3f)" % (bb0.left, bb0.bottom, bb0.right, bb0.top))
print("after  (%9.3f,%9.3f)-(%9.3f,%9.3f)" % (bb1.left, bb1.bottom, bb1.right, bb1.top))

bad = 0
for k in sorted(set(before) | set(after)):
    if before.get(k) != after.get(k):
        print("   MISMATCH %d/%d  %s -> %s" % (k[0], k[1], before.get(k), after.get(k)))
        bad += 1
print("layers compared: %d   differences: %d" % (len(set(before) | set(after)), bad))
if bad:
    raise SystemExit("the shift changed geometry -- not writing")

# sanity: the slot column is 0..1274.25 wide and the frame edge is at 925.595
ok = bb1.left >= 0 and bb1.right <= 1274.25 and bb1.top <= 925.595
print("inside the slot column and below the frame edge: %s" % ("yes" if ok else "NO"))
if not ok:
    raise SystemExit("result is outside the slot -- check the shift direction")

opt = kdb.SaveLayoutOptions()
opt.write_context_info = False
opt.gds2_max_vertex_count = 8000
ly.write(DST, opt)
print("wrote %s" % DST)
print("pcell proxies: %d" % sum(1 for c in ly.each_cell() if c.is_pcell_variant()))
