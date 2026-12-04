"""One line per GDS: top cell, and the area of every marker / dummy layer.

Keeping the fill variants straight by filename alone stopped working once
there were seven of them.

Pass --top when the file has more than one top cell.  The PDK fill scripts
leave their `*_fill_cell` prototypes unplaced, so `top_cells()[0]` lands on
a 4um2 stub and every density below reads 0.0% -- see integration/tops.py.

usage: python3 inventory.py [--top NAME] <gds> [<gds>...]
"""
import sys

import klayout.db as kdb

LAY = [("OTP", 173, 5), ("IND", 151, 5), ("PMNDMY", 152, 5), ("NDMY", 111, 5),
       ("RES", 110, 5), ("COMPd", 22, 4), ("Polyd", 30, 4), ("M1d", 34, 4),
       ("M2d", 36, 4), ("M3d", 42, 4), ("M4d", 46, 4), ("M5d", 81, 4)]

args = sys.argv[1:]
TOP = None
if "--top" in args:
    i = args.index("--top")
    TOP = args[i + 1]
    del args[i:i + 2]

for f in args:
    ly = kdb.Layout(); ly.read(f)
    tops = ly.top_cells()
    if TOP is not None:
        t = ly.cell(TOP)
    else:
        t = max(tops, key=lambda c: c.dbbox().width() * c.dbbox().height())
        if len(tops) > 1:
            print("   (%d top cells, taking the largest: %s)" % (len(tops), t.name))
    d = ly.dbu
    bb = t.dbbox()
    A = bb.width() * bb.height()

    def a(n, dt):
        li = ly.find_layer(n, dt)
        if li is None:
            return 0.0
        r = kdb.Region(t.begin_shapes_rec(li)); r.merge()
        return r.area() * d * d

    print("%-30s %-18s %.0f um2" % (f.split("/")[-1], t.name, A))
    print("   " + "  ".join("%s %.1f%%" % (nm, 100 * a(n, dt) / A) for nm, n, dt in LAY))
