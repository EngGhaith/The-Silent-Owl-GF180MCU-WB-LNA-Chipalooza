"""Which cells hold the transistors, and what is inside them.

"The whole transistor with its guard ring" is a hierarchy question before it
is a geometry one.  If each device sits in its own cell and that cell also
holds the tap ring, the instance bbox is the right region to mark.  If the
ring lives one level up, it is not, and the region has to be built from the
geometry instead.  This prints both views: the cells that contain gate
geometry (COMP AND Poly2), how often each is placed, and what each instance
covers -- plus whether GUARD_RING_MK (167/5) exists at all.

usage: python3 device_cells.py <gds> <topcell>
"""
import sys

import klayout.db as kdb

SRC, TOP = sys.argv[1], sys.argv[2]

ly = kdb.Layout(); ly.read(SRC)
dbu = ly.dbu
top = ly.cell(TOP)
um2 = lambda r: r.area() * dbu * dbu

LC, LP = ly.find_layer(22, 0), ly.find_layer(30, 0)
LN, LPP, LNW = ly.find_layer(32, 0), ly.find_layer(31, 0), ly.find_layer(21, 0)
LGR = ly.find_layer(167, 5)

gr = kdb.Region(top.begin_shapes_rec(LGR)) if LGR is not None else kdb.Region()
gr.merge()
print("GUARD_RING_MK 167/5: %s"
      % ("absent" if LGR is None else "%d regions, %.1f um2" % (gr.count(), um2(gr))))

# cells that hold gate geometry in their own shapes
cells = []
for c in ly.each_cell():
    if LC is None or LP is None:
        break
    rc = kdb.Region(c.shapes(LC)); rc.merge()
    rp = kdb.Region(c.shapes(LP)); rp.merge()
    g = rc & rp
    if not g.is_empty():
        cells.append((c, g))

print("\ncells holding gate geometry (COMP AND Poly2) in their own shapes: %d" % len(cells))
print("%-34s %9s %9s %9s %9s %s"
      % ("cell", "gate um2", "COMP um2", "Nplus", "Pplus", "own bbox um"))
for c, g in sorted(cells, key=lambda t: -t[1].area()):
    rc = kdb.Region(c.shapes(LC)); rc.merge()
    rn = kdb.Region(c.shapes(LN)) if LN is not None else kdb.Region(); rn.merge()
    rp = kdb.Region(c.shapes(LPP)) if LPP is not None else kdb.Region(); rp.merge()
    b = c.dbbox()
    print("%-34s %9.1f %9.1f %9.1f %9.1f  %.1f x %.1f"
          % (c.name[:34], um2(g), um2(rc), um2(rn), um2(rp), b.width(), b.height()))

    # how many times is this cell placed below the top cell, and where
    n = 0
    for pi in c.each_parent_inst():
        n += pi.inst().size()
    print("      placed %d time(s) directly; parent cells: %s"
          % (n, ", ".join(sorted({ly.cell(pi.parent_cell_index()).name
                                  for pi in c.each_parent_inst()})[:4])))
