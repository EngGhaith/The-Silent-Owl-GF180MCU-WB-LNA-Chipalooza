"""Which cell owns the shapes fully inside a box, and is that cell shared?

The safety check before deleting geometry by hand.  A shape drawn in the top
cell can be deleted outright; a shape that lives in a PG grid cell placed 200
times cannot -- erasing it there removes a piece of every placement.  This
prints, per layer, each owning cell, how many of its shapes fall in the box,
and how many times that cell appears under the top cell.

Only shapes whose transformed box is ENTIRELY inside the window are listed,
so a plane that merely passes through is not reported as a candidate.

usage: python3 own_shapes.py <gds> <topcell> X0 Y0 X1 Y1 [--layers n/d,...]
"""
import sys

import klayout.db as kdb

SRC, TOP = sys.argv[1], sys.argv[2]
X0, Y0, X1, Y1 = (float(v) for v in sys.argv[3:7])
LAYERS = [(42, 0, "metal3"), (40, 0, "via3"), (46, 0, "metal4"),
          (41, 0, "via4"), (81, 0, "metal5")]
if "--layers" in sys.argv:
    sel = sys.argv[sys.argv.index("--layers") + 1].split(",")
    want = {tuple(int(x) for x in s.split("/")) for s in sel}
    LAYERS = [t for t in LAYERS if (t[0], t[1]) in want]

ly = kdb.Layout(); ly.read(SRC)
dbu = ly.dbu
U = lambda v: int(round(v / dbu))
top = ly.cell(TOP)
box = kdb.Box(U(X0), U(Y0), U(X1), U(Y1))


def placements(ci):
    """How many times this cell appears anywhere below the top cell."""
    if ci == top.cell_index():
        return 1
    n, seen, stack = 0, set(), [(ci, 1)]
    while stack:
        k, mult = stack.pop()
        for pi in ly.cell(k).each_parent_inst():
            m = mult * pi.inst().size()
            if pi.parent_cell_index() == top.cell_index():
                n += m
            elif (pi.parent_cell_index(), m) not in seen:
                seen.add((pi.parent_cell_index(), m))
                stack.append((pi.parent_cell_index(), m))
    return n


print("%s  %s   box (%.2f,%.2f)-(%.2f,%.2f)" % (SRC.split("/")[-1], TOP, X0, Y0, X1, Y1))
for num, dt, name in LAYERS:
    li = ly.find_layer(num, dt)
    if li is None:
        continue
    own = {}
    it = top.begin_shapes_rec_touching(li, box)
    while not it.at_end():
        sh = it.shape()
        if sh.polygon is not None:
            bb = sh.polygon.transformed(it.trans()).bbox()
            if box.contains(bb.p1) and box.contains(bb.p2):
                k = it.cell().cell_index()
                a = own.setdefault(k, [0, 0.0])
                a[0] += 1
                a[1] += bb.area() * dbu * dbu
        it.next()
    if not own:
        continue
    print("\n%-8s %d/%d" % (name, num, dt))
    for ci, (n, a) in sorted(own.items(), key=lambda kv: -kv[1][1]):
        p = placements(ci)
        flag = "  <- top cell, safe to edit" if ci == top.cell_index() else \
               ("  <- SHARED, placed %d times" % p if p > 1 else "  <- placed once")
        print("   %-40s %5d shape(s)  %9.1f um2%s" % (ly.cell(ci).name[:40], n, a, flag))
