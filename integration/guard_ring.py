"""Find each transistor's guard ring, by looking at what COMP surrounds it.

There is no GUARD_RING_MK in this layout and the device cells hold only the
finger strip, so the ring has to be found geometrically: it is the COMP that
sits near a device island and carries the tap implant rather than the gate.

Prints, for a range of search distances, how much extra COMP comes into
range -- a ring shows up as a jump that then flattens, and that is the
distance to use for --ring in add_ind_blockers.py.

usage: python3 guard_ring.py <gds> <topcell>
"""
import sys

import klayout.db as kdb

SRC, TOP = sys.argv[1], sys.argv[2]

ly = kdb.Layout(); ly.read(SRC)
dbu = ly.dbu
U = lambda v: int(round(v / dbu))
top = ly.cell(TOP)
um2 = lambda r: r.area() * dbu * dbu


def R(n, d=0):
    li = ly.find_layer(n, d)
    if li is None:
        return kdb.Region()
    r = kdb.Region(top.begin_shapes_rec(li)); r.merge()
    return r


comp, poly = R(22), R(30)
pplus, nplus = R(31), R(32)
dev = comp.interacting(poly)
print("device COMP (interacting Poly2): %d islands, %.1f um2" % (dev.count(), um2(dev)))
print("all COMP: %d islands, %.1f um2   Pplus %.1f   Nplus %.1f"
      % (comp.count(), um2(comp), um2(pplus), um2(nplus)))

print()
print("%6s %10s %10s %10s %12s" % ("d um", "islands", "COMP um2", "of which", "bbox hull"))
print("%6s %10s %10s %10s %12s" % ("", "in range", "in range", "p-tap", "area um2"))
prev = None
for d in (0, 1, 2, 3, 5, 8, 12, 20):
    near = comp.interacting(dev.sized(U(d))) if d else dev
    ptap = near & pplus
    hull = kdb.Region()
    for p in near.merged().each():
        hull.insert(p.bbox())
    hull.merge()
    mark = ""
    if prev is not None and um2(near) - prev < 1.0:
        mark = "   <- no more COMP comes into range"
    print("%6.0f %10d %10.1f %10.1f %12.1f%s"
          % (d, near.count(), um2(near), um2(ptap), um2(hull), mark))
    prev = um2(near)
