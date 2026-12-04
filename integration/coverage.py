"""Layer coverage against the die-level density rules, and what each marker excludes.

The density rules (DCF.1b/1d, PL.8, M*.4) are "over the entire die", so a block
cannot pass or fail them alone -- but it can be measured against them to see
whether it carries its own weight once the integrator fills the chip.

usage: python3 coverage.py <gds> <topcell>
"""
import sys

import klayout.db as kdb

GDS, TOP = sys.argv[1], sys.argv[2]
ly = kdb.Layout(); ly.read(GDS)
dbu = ly.dbu
U = lambda v: int(round(v / dbu))
top = ly.cell(TOP)
bb = top.dbbox()
A = bb.width() * bb.height()


def R(n, d):
    li = ly.find_layer(n, d)
    r = kdb.Region(top.begin_shapes_rec(li)) if li is not None else kdb.Region()
    r.merge()
    return r


print("%s  %s" % (GDS.split('/')[-1], TOP))
print("area %.0f um2  (%.3f x %.3f mm)" % (A, bb.width() / 1000, bb.height() / 1000))
print()
print("%-14s %12s %9s   %s" % ("layer", "area um2", "coverage", "die rule"))
rows = [((22, 0), "COMP", ""), ((22, 4), "COMP_dummy", ""), ((30, 0), "Poly2", ""),
        ((30, 4), "Poly2_dummy", ""), ((34, 0), "Metal1", "M1.4 >30%"),
        ((36, 0), "Metal2", "M2.4 >30%"), ((42, 0), "Metal3", "M3.4 >30%"),
        ((46, 0), "Metal4", "M4.4 >30%"), ((81, 0), "Metal5", "M5.4 >30%")]
for (n, d), nm, rule in rows:
    r = R(n, d)
    a = r.area() * dbu * dbu
    print("%-14s %12.0f %8.1f%%   %s" % (nm, a, 100 * a / A, rule))

comp = R(22, 0) + R(22, 4); comp.merge()
poly = R(30, 0) + R(30, 4); poly.merge()
print()
print("COMP + dummy   %6.1f%%   (DCF.1b >=25%%, DCF.1d <=70%%)" % (100 * comp.area() * dbu * dbu / A))
print("Poly2 + dummy  %6.1f%%   (PL.8 14%%)" % (100 * poly.area() * dbu * dbu / A))

print()
print("%-10s %6s %12s %10s   %s" % ("marker", "GDS", "area um2", "coverage", "blocks"))
for (n, d), nm, blocks in (((151, 5), "IND_MK", "COMP+3, Poly2+3"),
                           ((110, 5), "RES_MK", "COMP+3.5, Poly2+19.7"),
                           ((111, 5), "NDMY", "COMP+3.5, Poly2+29.7"),
                           ((152, 5), "PMNDMY", "Poly2+8, Metal+6"),
                           ((173, 5), "OTP_MK", "Metal+6"),
                           ((122, 5), "MTPMK", "Poly2+3, Metal+6")):
    r = R(n, d)
    a = r.area() * dbu * dbu
    print("%-10s %3d/%-2d %12.0f %9.1f%%   %s" % (nm, n, d, a, 100 * a / A, blocks))
