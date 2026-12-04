"""Check dummy fill against every blocker keep-out this project uses.

The standard DRC invocation here runs `decks=all,-density,-dummy_comp`, so
the DCF.* family is not checked at all -- including DCF.12, the 3um COMP
dummy keep-out from IND_MK that the RF/device markers depend on.  This
reproduces the relevant rules directly, as an area, so a failure says how
much is in the way and not just that something is.

| rule    | layer    | marker  | keep-out |
|---------|----------|---------|----------|
| DCF.11a | COMP dmy | NDMY    | 3.5 um   |
| DCF.12  | COMP dmy | IND_MK  | 3.0 um   |
| DPF.11  | Poly dmy | NDMY    | 29.7 um  |
| DPF.14  | Poly dmy | IND_MK  | 3.0 um   |
| DPF.19  | Poly dmy | PMNDMY  | 8.0 um   |
| DM.8    | metal dmy| PMNDMY  | 6.0 um   |
| DM.8    | metal dmy| OTP_MK  | 6.0 um   |

usage: python3 check_blockers.py <gds> <topcell>
"""
import sys

import klayout.db as kdb

SRC, TOP = sys.argv[1], sys.argv[2]

ly = kdb.Layout(); ly.read(SRC)
dbu = ly.dbu
U = lambda v: int(round(v / dbu))
top = ly.cell(TOP)
um2 = lambda r: r.area() * dbu * dbu


def R(n, d):
    li = ly.find_layer(n, d)
    if li is None:
        return kdb.Region()
    r = kdb.Region(top.begin_shapes_rec(li)); r.merge()
    return r


MK = {"NDMY": (111, 5), "IND_MK": (151, 5), "PMNDMY": (152, 5), "OTP_MK": (173, 5)}
mk = {k: R(*v) for k, v in MK.items()}

COMPD = [(22, 4)]
POLYD = [(30, 4)]
METALD = [(34, 4), (36, 4), (42, 4), (46, 4), (81, 4)]


def dmy(pairs):
    r = kdb.Region()
    for n, d in pairs:
        r += R(n, d)
    r.merge()
    return r


CHECKS = [("DCF.11a", "COMP dummy", COMPD, "NDMY", 3.5),
          ("DCF.12", "COMP dummy", COMPD, "IND_MK", 3.0),
          ("DPF.11", "Poly2 dummy", POLYD, "NDMY", 29.7),
          ("DPF.14", "Poly2 dummy", POLYD, "IND_MK", 3.0),
          ("DPF.19", "Poly2 dummy", POLYD, "PMNDMY", 8.0),
          ("DM.8", "metal dummy", METALD, "PMNDMY", 6.0),
          ("DM.8", "metal dummy", METALD, "OTP_MK", 6.0)]

print("%s   top %s" % (SRC, TOP))
for k in sorted(mk):
    print("   %-7s %10.0f um2" % (k, um2(mk[k])))
print()
bad = 0
for rule, what, pairs, marker, sep in CHECKS:
    d = dmy(pairs)
    m = mk[marker]
    if d.is_empty() or m.is_empty():
        print("   %-8s %-12s vs %-7s  -- nothing to check" % (rule, what, marker))
        continue
    over = (d & m.sized(U(sep))).area() * dbu * dbu
    if over:
        bad += 1
    print("   %-8s %-12s vs %-7s %5.1fum  %10.3f um2 %s"
          % (rule, what, marker, sep, over, "OK" if over == 0 else "<<< VIOLATION"))
print()
print("CLEAR" if bad == 0 else "%d keep-out(s) violated" % bad)
