"""What is inside a given rectangle, layer by layer, in two layouts.

Written to answer "why did DCF.1a appear here after the trim" without
guessing: it prints the area each layer occupies in the box for a before
and an after file, so a gap that the trim opened is distinguishable from
one that was always there.

usage: python3 probe_box.py <before.gds> <after.gds> <topcell> X0 Y0 X1 Y1
"""
import sys

import klayout.db as kdb

A, B, TOP = sys.argv[1], sys.argv[2], sys.argv[3]
X0, Y0, X1, Y1 = (float(v) for v in sys.argv[4:8])

LAY = [("COMP", 22, 0), ("COMPdmy", 22, 4), ("Poly2", 30, 0), ("Polydmy", 30, 4),
       ("IND_MK", 151, 5), ("RES_MK", 110, 5), ("NDMY", 111, 5), ("OTP_MK", 173, 5),
       ("M1", 34, 0), ("M2", 36, 0)]

print("box (%.3f,%.3f)-(%.3f,%.3f)   %.1f x %.1f = %.1f um2"
      % (X0, Y0, X1, Y1, X1 - X0, Y1 - Y0, (X1 - X0) * (Y1 - Y0)))
print("%-10s %12s %12s" % ("layer", "before", "after"))

res = {}
for tag, f in (("before", A), ("after", B)):
    ly = kdb.Layout(); ly.read(f)
    d = ly.dbu
    U = lambda v: int(round(v / d))
    top = ly.cell(TOP)
    box = kdb.Region(kdb.Box(U(X0), U(Y0), U(X1), U(Y1)))
    for nm, n, dt in LAY:
        li = ly.find_layer(n, dt)
        if li is None:
            res[(tag, nm)] = 0.0
            continue
        r = kdb.Region(top.begin_shapes_rec(li)); r.merge()
        res[(tag, nm)] = (r & box).area() * d * d

for nm, _, _ in LAY:
    a, b = res[("before", nm)], res[("after", nm)]
    mark = "" if abs(a - b) < 1e-6 else "   <<< changed"
    print("%-10s %12.2f %12.2f%s" % (nm, a, b, mark))
