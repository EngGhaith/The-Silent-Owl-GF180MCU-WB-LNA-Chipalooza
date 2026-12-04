"""Does the chip rebuilt from the deliverable match the one we edited?

The real question behind "did the rebase work": the block was routed inside
the assembled chip with the slot_11 instance moved off the harness anchor.
gds/slot_11.gds.gz carries the geometry shifted so that the harness's own
getcell puts it back.  This compares the two chips layer by layer -- shape
count, merged area, and a geometric XOR, which is the one that cannot be
fooled by two different shapes happening to have the same area.

usage: python3 compare_chip.py <edited.gds.gz> <rebuilt.gds.gz> [--window X0 Y0 X1 Y1]
"""
import sys

import klayout.db as kdb

A, B = sys.argv[1], sys.argv[2]
WIN = None
if "--window" in sys.argv:
    i = sys.argv.index("--window")
    WIN = tuple(float(v) for v in sys.argv[i + 1:i + 5])

LAYERS = [(22, 0, "COMP"), (30, 0, "POLY"), (33, 0, "CONT"), (34, 0, "M1"), (35, 0, "V1"),
          (36, 0, "M2"), (38, 0, "V2"), (40, 0, "V3"), (41, 0, "V4"), (42, 0, "M3"),
          (46, 0, "M4"), (81, 0, "M5")]

print("A = %s" % A)
print("B = %s" % B)
la = kdb.Layout(); la.read(A)
lb = kdb.Layout(); lb.read(B)
ta, tb = la.top_cells()[0], lb.top_cells()[0]
print("top cells: %s / %s" % (ta.name, tb.name))
print("bbox     : %s / %s" % (ta.dbbox(), tb.dbbox()))
print("cells    : %d / %d" % (la.cells(), lb.cells()))


def clip(ly):
    if WIN is None:
        return None
    U = lambda v: int(round(v / ly.dbu))
    return kdb.Region(kdb.Box(U(WIN[0]), U(WIN[1]), U(WIN[2]), U(WIN[3])))


print()
print("%-5s %12s %12s   %12s %12s   %14s" %
      ("layer", "A shapes", "B shapes", "A area um2", "B area um2", "XOR area um2"))
total_xor = 0.0
bad = 0
for num, dt, nm in LAYERS:
    ra = kdb.Region(); rb = kdb.Region()
    na = nb = 0
    li = la.find_layer(num, dt)
    if li is not None:
        ra = kdb.Region(ta.begin_shapes_rec(li))
        for _ in ta.begin_shapes_rec(li).each():
            na += 1
        ra.merge()
    lj = lb.find_layer(num, dt)
    if lj is not None:
        rb = kdb.Region(tb.begin_shapes_rec(lj))
        for _ in tb.begin_shapes_rec(lj).each():
            nb += 1
        rb.merge()
    ca, cb = clip(la), clip(lb)
    if ca is not None:
        ra &= ca
        rb &= cb
    aa = ra.area() * la.dbu * la.dbu
    ab = rb.area() * lb.dbu * lb.dbu
    x = (ra ^ rb).area() * la.dbu * la.dbu
    total_xor += x
    flag = "" if x == 0 else "   <<< DIFFERS"
    if x:
        bad += 1
    print("%-5s %12d %12d   %12.1f %12.1f   %14.3f%s" % (nm, na, nb, aa, ab, x, flag))

print()
print("layers differing: %d   total XOR area: %.3f um2" % (bad, total_xor))
print("IDENTICAL" if bad == 0 else "NOT IDENTICAL")
