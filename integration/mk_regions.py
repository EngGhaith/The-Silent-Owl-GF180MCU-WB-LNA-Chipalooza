"""What does each marker layer actually cover?

A marker total in um2 says nothing about which structures it protects.  This
lists the individual regions of a marker, largest first, with the nearest
text label inside or near each one -- enough to say "this is the de-embedding
open" or "this is the LEQ coil" without opening the layout.

usage: python3 mk_regions.py <gds> <topcell> [--layer NUM DT] [--n N]
"""
import sys

import klayout.db as kdb

SRC, TOP = sys.argv[1], sys.argv[2]
LAYER = (151, 5)
N = 20
if "--layer" in sys.argv:
    i = sys.argv.index("--layer")
    LAYER = (int(sys.argv[i + 1]), int(sys.argv[i + 2]))
if "--n" in sys.argv:
    N = int(sys.argv[sys.argv.index("--n") + 1])

TEXTL = [(34, 10), (36, 10), (42, 10), (46, 10), (81, 10), (30, 10), (22, 10)]

ly = kdb.Layout(); ly.read(SRC)
dbu = ly.dbu
top = ly.cell(TOP)
bb = top.dbbox()
A = bb.width() * bb.height()


def R(n, d):
    li = ly.find_layer(n, d)
    if li is None:
        return kdb.Region()
    r = kdb.Region(top.begin_shapes_rec(li)); r.merge()
    return r


labels = []
for n, d in TEXTL:
    lt = ly.find_layer(n, d)
    if lt is None:
        continue
    for s in top.begin_shapes_rec(lt).each():
        if s.shape().is_text():
            t = s.shape().text.transformed(s.trans())
            labels.append((t.string, t.x * dbu, t.y * dbu))

mk = R(*LAYER)
print("%s  layer %d/%d: %d regions, %.0f um2 (%.1f%% of the block)"
      % (SRC.split("/")[-1], LAYER[0], LAYER[1], mk.count(),
         mk.area() * dbu * dbu, 100 * mk.area() * dbu * dbu / A))
print()
print("%-4s %12s %-30s %s" % ("#", "area um2", "bbox", "labels inside / nearest"))
for i, p in enumerate(sorted(mk.each(), key=lambda q: -q.area())):
    if i >= N:
        print("   ... %d more" % (mk.count() - N))
        break
    b = p.dbbox() if hasattr(p, "dbbox") else p.bbox()
    x0, y0 = b.left * dbu, b.bottom * dbu
    x1, y1 = b.right * dbu, b.top * dbu
    inside = [nm for nm, lx, ly_ in labels if x0 <= lx <= x1 and y0 <= ly_ <= y1]
    if inside:
        tag = ", ".join(sorted(set(inside))[:4])
    else:
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        near = sorted(labels, key=lambda t: (t[1] - cx) ** 2 + (t[2] - cy) ** 2)[:2]
        tag = "near " + ", ".join("%s (%.0f um)" % (nm, ((lx - cx) ** 2 + (ly_ - cy) ** 2) ** 0.5)
                                  for nm, lx, ly_ in near)
    print("%-4d %12.1f %-30s %s"
          % (i, p.area() * dbu * dbu, "(%.0f,%.0f)-(%.0f,%.0f)" % (x0, y0, x1, y1), tag))
