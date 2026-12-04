"""Keep the dense original fill, and remove only the dummies that clash with new blockers.

Regenerating the fill from the PDK script costs about a third of the COMP and
Poly2 density (19.2 -> 12.6% and 17.4 -> 11.3% measured on this block).  The
only reason to regenerate was that new IND_MK needs existing dummies 3um
clear of it (DCF.12 / DPF.14).  Deleting just the offending dummies keeps the
rest of the dense fill: here that is ~2.7% of each layer rather than ~35%.

A dummy is CLIPPED back to the keep-out edge, not deleted.  Deleting whole
shapes was the first attempt, on the theory that a clipped remnant might
trip a minimum-area or spacing rule; the fill here is 973 rectangles of
~270um2 each, not a dot pattern, so deleting one to honour a 3um keep-out
opened a 20um+ bare gap and DCF.1a ("all area between COMP with spacing >=
20um must be filled with dummy COMP, except under NDMY / RES_MK / PAD /
IND_MK") fired on two of them.  The rules that dummy_comp.rb actually runs
are DCF.1a, 2b, 4, 5, 6a-d, 8a, 11a and 12 -- a minimum space of 1.9um, and
no minimum width or area at all -- and clipping only ever increases a
space.  Fragments too narrow to survive a 0.5um opening are dropped anyway,
so nothing sliver-like is left.

The keep-out is drawn with square sizing, so a clipped edge sits 3.0um from
the marker orthogonally and 3*sqrt(2) um diagonally; DCF.12's euclidian
separation of 3um is met with margin at the corners rather than exactly.

usage: python3 trim_fill_for_blockers.py <filled.gds> <blockers.gds> <out.gds> <topcell>
                                         [--mode clip|delete] [--minw UM]
"""
import sys

import klayout.db as kdb

FILLED, BLK, DST, TOP = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
SEP = 3.0
MODE = "clip"
MINW = 0.5
if "--mode" in sys.argv:
    MODE = sys.argv[sys.argv.index("--mode") + 1]
if "--minw" in sys.argv:
    MINW = float(sys.argv[sys.argv.index("--minw") + 1])
if MODE not in ("clip", "delete"):
    raise SystemExit("--mode must be clip or delete")

ly = kdb.Layout(); ly.read(FILLED)
dbu = ly.dbu
U = lambda v: int(round(v / dbu))
top = ly.cell(TOP)

lb = kdb.Layout(); lb.read(BLK)
tb = lb.cell(TOP)


def R(layout, cell, n, d):
    li = layout.find_layer(n, d)
    r = kdb.Region(cell.begin_shapes_rec(li)) if li is not None else kdb.Region()
    r.merge()
    return r



def transforms_to_top(cell):
    """Every transform placing `cell` inside the top cell, at any depth.

    The fill cell here is nested, not a direct child, so a single-level
    parent lookup finds nothing and silently deletes no shapes at all."""
    if cell.cell_index() == top.cell_index():
        return [kdb.Trans()]
    out, seen, stack = [], set(), [(cell.cell_index(), kdb.Trans())]
    while stack:
        ci, tr = stack.pop()
        key = (ci, str(tr))
        if key in seen or len(out) > 64:
            continue
        seen.add(key)
        for pi in ly.cell(ci).each_parent_inst():
            for t in pi.inst().each_trans():
                t2 = t * tr
                if pi.parent_cell_index() == top.cell_index():
                    out.append(t2)
                else:
                    stack.append((pi.parent_cell_index(), t2))
    return out


new_mk = R(lb, tb, 151, 5) - R(ly, top, 151, 5)
new_mk.merge()
print("new IND_MK to add: %.0f um2" % (new_mk.area() * dbu * dbu))
forbidden = new_mk.sized(U(SEP))

ind = ly.layer(151, 5)
for p in new_mk.each():
    top.shapes(ind).insert(p)

# Delete via the recursive iterator's own transforms.  Composing the
# instance path by hand got the wrong shapes -- it deleted 61 dummies and
# left the overlap at exactly its original 7429um2, which is the signature
# of having transformed into the wrong frame.
removed = {}
for num, dt in ((22, 4), (30, 4)):
    li = ly.find_layer(num, dt)
    if li is None:
        continue
    doomed = []
    it = top.begin_shapes_rec(li)
    while not it.at_end():
        sh = it.shape()
        poly = sh.polygon
        if poly is not None:
            if not forbidden.interacting(kdb.Region(poly.transformed(it.trans()))).is_empty():
                doomed.append((it.cell().cell_index(), sh, it.trans()))
        it.next()
    gone = kept = 0
    for ci, sh, tr in doomed:
        cell = ly.cell(ci)
        poly = sh.polygon
        cell.shapes(li).erase(sh)
        if MODE == "delete":
            gone += 1
            continue
        rest = kdb.Region(poly.transformed(tr)) - forbidden
        inv = tr.inverted()
        n = 0
        for p in rest.merged().each():
            if kdb.Region(p).sized(U(-MINW)).is_empty():
                continue                       # too narrow to be worth keeping
            cell.shapes(li).insert(p.transformed(inv))
            n += 1
        gone += 1 if n == 0 else 0
        kept += n
    removed["%d/%d" % (num, dt)] = "%d touched, %d clipped away entirely, %d fragments kept" \
        % (len(doomed), gone, kept)

after = {}
for num, dt in ((22, 4), (30, 4)):
    after["%d/%d" % (num, dt)] = R(ly, top, num, dt).area() * dbu * dbu
print("removed shapes:", removed)
bb = top.dbbox(); A = bb.width() * bb.height()
for k, v in after.items():
    print("  %s now %.0f um2  (%.1f%%)" % (k, v, 100 * v / A))

opt = kdb.SaveLayoutOptions()
opt.write_context_info = False
opt.gds2_max_vertex_count = 8000
ly.write(DST, opt)
print("wrote %s" % DST)
