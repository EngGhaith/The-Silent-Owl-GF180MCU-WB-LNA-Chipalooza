"""How the dummy fill is stored: which cells hold it, and how often they are placed.

This is the question that decides whether a dummy can be deleted shape by
shape.  If the fill lives in a cell that is instantiated more than once,
erasing a shape from that cell deletes a dummy at every placement, not the
one that is in the way.

usage: python3 fill_struct.py <gds> <topcell>
"""
import sys

import klayout.db as kdb

ly = kdb.Layout(); ly.read(sys.argv[1])
top = ly.cell(sys.argv[2])
dbu = ly.dbu

for num, dt, nm in ((22, 4, "COMP dummy"), (30, 4, "Poly2 dummy"), (34, 4, "M1 dummy")):
    li = ly.find_layer(num, dt)
    if li is None:
        print("%s: layer absent" % nm)
        continue
    holders = {}
    it = top.begin_shapes_rec(li)
    while not it.at_end():
        holders[it.cell().cell_index()] = holders.get(it.cell().cell_index(), 0) + 1
        it.next()
    print("%s (%d/%d): %d shape instances in %d cell(s)"
          % (nm, num, dt, sum(holders.values()), len(holders)))
    for ci, n in sorted(holders.items(), key=lambda kv: -kv[1]):
        c = ly.cell(ci)
        own = c.shapes(li).size()
        # how many times does this cell appear below the top cell
        placements = 0
        stack = [ci]
        seen = set()
        while stack:
            k = stack.pop()
            if k == top.cell_index():
                continue
            for pi in ly.cell(k).each_parent_inst():
                placements += pi.inst().size() if pi.parent_cell_index() == top.cell_index() else 0
                if pi.parent_cell_index() != top.cell_index() and pi.parent_cell_index() not in seen:
                    seen.add(pi.parent_cell_index())
                    stack.append(pi.parent_cell_index())
        print("   %-26s %7d own shapes, %7d flattened, placed %d time(s) (direct arrays)"
              % (c.name, own, n, placements))
