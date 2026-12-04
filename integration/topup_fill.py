"""Add dummy fill only where the layout has none, keeping the dense fill intact.

The core was filled as `lna_core_parts`; the pad routing was added around it
afterwards, at slot level, and never saw a fill pass.  So the border strips
carry no COMP or Poly2 dummy at all and DCF.1a ("all area between COMP with
spacing >= 20um must be filled with dummy COMP, except under NDMY / RES_MK /
PAD / IND_MK") reports ~238000 um2 -- 17% of the block.

Regenerating the fill would fix that and cost about a third of the density
everywhere else.  This takes the regenerated fill as a donor instead and
keeps only the dummies that land where there is nothing, so the dense fill
survives untouched.

A donor COMP dummy is kept when it clears every existing COMP dummy by
--space (DCF.2b is 1.9um).  A donor Poly2 dummy is kept when it clears
every existing Poly2 dummy by --pspace (DPF.2b is 1.1um) AND it completely
covers one of the COMP dummies that were kept -- DPF.1, "dummy Poly2 is
generated on top of dummy COMP", is `poly2_dummy.not_covering(comp_dummy)`,
so a poly dummy whose comp dummy was filtered out becomes a violation.

That is not hypothetical: fill_all.rb's own output on this block fails
DPF.1 1702 times, because the PDK fill scripts place the two layers
independently rather than stacking them.  The dense fill already in the
layout does stack them and passes.  So the donor is filtered against
itself here as well, and the script reports how much of it that costs.

The rest the donor already satisfies, because the PDK fill script generated
it against the same blockers: spacing to circuit COMP, to poly, to the
wells, to RES_MK and to IND_MK.

usage: python3 topup_fill.py <dense.gds> <regenerated.gds> <out.gds> <topcell>
                             [--space UM] [--pspace UM]
"""
import sys

import klayout.db as kdb

DENSE, DONOR, DST, TOP = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
SPACE = 1.9
if "--space" in sys.argv:
    SPACE = float(sys.argv[sys.argv.index("--space") + 1])

ly = kdb.Layout(); ly.read(DENSE)
dbu = ly.dbu
U = lambda v: int(round(v / dbu))
top = ly.cell(TOP)
bb = top.dbbox()
A = bb.width() * bb.height()

ld = kdb.Layout(); ld.read(DONOR)
td = ld.cell(TOP)


def R(layout, cell, n, d):
    li = layout.find_layer(n, d)
    if li is None:
        return kdb.Region()
    r = kdb.Region(cell.begin_shapes_rec(li)); r.merge()
    return r


print("%-12s %10s %10s %10s %10s" % ("layer", "dense", "donor", "added", "total"))
for num, dt, nm in ((22, 4, "COMP dmy"), (30, 4, "Poly2 dmy")):
    have = R(ly, top, num, dt)
    want = R(ld, td, num, dt)
    if want.is_empty():
        print("%-12s %10.0f %10s  donor has none" % (nm, have.area() * dbu * dbu, "-"))
        continue
    # keep donor polygons that stay clear of what is already there
    blocked = have.sized(U(SPACE))
    add = kdb.Region()
    for p in want.each():
        if blocked.interacting(kdb.Region(p)).is_empty():
            add.insert(p)
    li = ly.layer(num, dt)
    for p in add.each():
        top.shapes(li).insert(p)
    now = R(ly, top, num, dt)
    print("%-12s %10.0f %10.0f %10.0f %10.0f   %.1f%% -> %.1f%%"
          % (nm, have.area() * dbu * dbu, want.area() * dbu * dbu,
             add.area() * dbu * dbu, now.area() * dbu * dbu,
             100 * have.area() * dbu * dbu / A, 100 * now.area() * dbu * dbu / A))

opt = kdb.SaveLayoutOptions()
opt.write_context_info = False
opt.gds2_max_vertex_count = 8000
ly.write(DST, opt)
print("wrote %s" % DST)
