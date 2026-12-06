"""List the individual shapes of each layer inside a window, with their cell.

Needed before deleting anything by hand: it says what is in the region, how
big each piece is, and -- importantly -- which cell owns it, so a shape that
belongs to a shared child cell is not deleted at every other placement too.

usage: python3 region_shapes.py <gds> <topcell> X0 Y0 X1 Y1 [--layers n/d,...]
"""
import sys

import klayout.db as kdb

SRC, TOP = sys.argv[1], sys.argv[2]
X0, Y0, X1, Y1 = (float(v) for v in sys.argv[3:7])
LAYERS = [(34, 0, "metal1"), (35, 0, "via1"), (36, 0, "metal2"), (38, 0, "via2"),
          (42, 0, "metal3"), (40, 0, "via3"), (46, 0, "metal4"), (41, 0, "via4"),
          (81, 0, "metal5"), (22, 0, "COMP"), (30, 0, "poly2"), (75, 0, "fusetop")]
if "--layers" in sys.argv:
    sel = sys.argv[sys.argv.index("--layers") + 1].split(",")
    want = {tuple(int(x) for x in s.split("/")) for s in sel}
    LAYERS = [t for t in LAYERS if (t[0], t[1]) in want]

ly = kdb.Layout(); ly.read(SRC)
dbu = ly.dbu
U = lambda v: int(round(v / dbu))
top = ly.cell(TOP)
box = kdb.Box(U(X0), U(Y0), U(X1), U(Y1))
clip = kdb.Region(box)

print("%s  %s   window (%.2f,%.2f)-(%.2f,%.2f)" % (SRC.split("/")[-1], TOP, X0, Y0, X1, Y1))
for num, dt, name in LAYERS:
    li = ly.find_layer(num, dt)
    if li is None:
        continue
    # per-shape, with the owning cell
    owners = {}
    n = 0
    it = top.begin_shapes_rec_touching(li, box)
    while not it.at_end():
        sh = it.shape()
        p = sh.polygon
        if p is not None:
            owners[it.cell().name] = owners.get(it.cell().name, 0) + 1
            n += 1
        it.next()
    r = kdb.Region(top.begin_shapes_rec(li)); r.merge(); r &= clip
    if n == 0 and r.is_empty():
        continue
    print("\n%-8s %d/%d : %d shapes touching, %.1f um2 merged inside, %d merged polygons"
          % (name, num, dt, n, r.area() * dbu * dbu, r.count()))
    for cn, c in sorted(owners.items(), key=lambda kv: -kv[1])[:6]:
        print("     owner cell %-34s %d shape(s)" % (cn, c))
    for p in sorted(r.each(), key=lambda q: -q.area())[:8]:
        b = p.bbox()
        print("     %10.2f um2   (%9.3f,%9.3f)-(%9.3f,%9.3f)  %.2f x %.2f"
              % (p.area() * dbu * dbu, b.left * dbu, b.bottom * dbu, b.right * dbu, b.top * dbu,
                 (b.right - b.left) * dbu, (b.top - b.bottom) * dbu))
