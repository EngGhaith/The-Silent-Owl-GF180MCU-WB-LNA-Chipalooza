"""How close does slot_11.gds come to anything it must not touch?

Compares our real metal -- not the bounding box, which is mostly empty at
the corners -- against, per layer:

  * chipalooza_frame's own geometry (the power straps above slot 10)
  * the slot 10 / 11 / 12 wrapper geometry

and reports the separation, by bisection on an enlarged region so that
merged chip-wide planes cannot fake a zero through their bounding boxes.

Everything is in slot coordinates: (0,0) is the slot 11 wrapper's lower-left
corner, which is where the harness anchors the cell origin.  If the cell has
been moved inside the chip rather than having its contents moved, pass
--shift DX DY to say where the origin actually sits relative to that corner,
or the comparison is against the wrong place.

usage: python3 clearance.py <slot_11.gds> <chipalooza_top_dir> [--shift DX DY]
"""
import sys

import klayout.db as kdb

GDS, TOPDIR = sys.argv[1], sys.argv[2]
SHIFT = (0.0, 0.0)
if len(sys.argv) > 3:
    if sys.argv[3] != "--shift":
        raise SystemExit("unknown argument %s" % sys.argv[3])
    SHIFT = (float(sys.argv[4]), float(sys.argv[5]))

FX, FY = 349.76, 3794.65
MAGSCALE = 200.0
SLOTY = {10: 413.00, 11: 0.0, 12: -413.00}
NAME = {34: "M1", 35: "V1", 36: "M2", 38: "V2", 40: "V3", 41: "V4",
        42: "M3", 46: "M4", 81: "M5"}
MAGLAY = {v: k for k, v in
          {34: "metal1", 36: "metal2", 42: "metal3", 46: "metal4", 81: "metal5",
           35: "via1", 38: "via2", 40: "via3", 41: "via4"}.items()}

ly = kdb.Layout(); ly.read(GDS)
dbu = ly.dbu
top = ly.cell("slot_11")
U = lambda v: int(round(v / dbu))
SH = kdb.Trans(0, False, U(SHIFT[0]), U(SHIFT[1]))
BB = top.dbbox().moved(SHIFT[0], SHIFT[1])
print("our block  (%.3f,%.3f)-(%.3f,%.3f)  %.3f x %.3f   (shift %+.2f %+.2f)\n"
      % (BB.left, BB.bottom, BB.right, BB.top, BB.width(), BB.height(),
         SHIFT[0], SHIFT[1]))

ours = {}
for num in NAME:
    li = ly.find_layer(num, 0)
    if li is None:
        continue
    r = kdb.Region(top.begin_shapes_rec(li)); r.transform(SH); r.merge()
    if not r.is_empty():
        ours[num] = r

# ------------------------------------------------------------ frame geometry
frame = {}
lay = None
for line in open("%s/magic/chipalooza_frame.mag" % TOPDIR, errors="replace"):
    if line.startswith("<< "):
        lay = line.strip()[3:-3].strip(); continue
    t = line.split()
    if not t or t[0] != "rect" or lay not in MAGLAY:
        continue
    a, b, c, d = (int(v) / MAGSCALE for v in t[1:5])
    x0, y0, x1, y1 = a - FX, b - FY, c - FX, d - FY
    if x1 < BB.left - 60 or x0 > BB.right + 60 or y1 < BB.bottom - 60 or y0 > BB.top + 60:
        continue
    frame.setdefault(MAGLAY[lay], kdb.Region()).insert(
        kdb.Box(U(x0), U(y0), U(x1), U(y1)))
for r in frame.values():
    r.merge()

# ---------------------------------------------------------- wrapper geometry
wrap = {}
for n, dy in SLOTY.items():
    w = kdb.Layout(); w.read("%s/gds/slot%d_wrapper.gds" % (TOPDIR, n))
    c = w.top_cells()[0]
    for num in NAME:
        li = w.find_layer(num, 0)
        if li is None:
            continue
        r = kdb.Region(c.begin_shapes_rec(li))
        r.transform(kdb.Trans(0, False, 0, U(dy)))
        r.merge()
        if not r.is_empty():
            wrap.setdefault((n, num), kdb.Region()).insert(r)


def gap(a, b, hi=40.0):
    """Separation between two regions, microns, by bisection.  None if they
    already intersect, hi+1 if nothing is found within hi.

    Our metal is clipped to a band around b first.  Sizing a region with a
    few thousand polygons eighteen times over is minutes of work;  sizing
    the handful that are anywhere near b is instant, and the answer is the
    same because nothing outside the band can be the nearest shape."""
    if not (a & b).is_empty():
        return None
    best = hi + 1
    for poly in b.each():
        one = kdb.Region(poly)
        near = a & kdb.Region(poly.bbox().enlarged(U(best), U(best)))
        if near.is_empty() or (near.sized(U(best)) & one).is_empty():
            continue
        lo, high = 0.0, best
        for _ in range(14):
            mid = (lo + high) / 2
            if (near.sized(U(mid)) & one).is_empty():
                lo = mid
            else:
                high = mid
        best = min(best, high)
    return best


print("=== our metal vs chipalooza_frame geometry ===")
hits = []
for num, r in sorted(ours.items()):
    for fnum, fr in sorted(frame.items()):
        g = gap(r, fr)
        if g is None:
            hits.append(("OVERLAP", NAME[num], NAME[fnum], 0.0))
        elif g <= 40.0:
            hits.append(("", NAME[num], NAME[fnum], g))
if not hits:
    print("   nothing within 40 um")
for tag, a, b, g in sorted(hits, key=lambda h: h[3]):
    print("   our %-3s  vs frame %-3s   %s" % (a, b, tag if tag else "%.3f um" % g))

print()
print("=== our metal vs slot wrapper geometry ===")
hits = []
for num, r in sorted(ours.items()):
    for (n, wnum), wr in sorted(wrap.items()):
        g = gap(r, wr)
        if g is None:
            hits.append(("OVERLAP", NAME[num], "slot%d %s" % (n, NAME[wnum]), 0.0))
        elif g <= 40.0:
            hits.append(("", NAME[num], "slot%d %s" % (n, NAME[wnum]), g))
if not hits:
    print("   nothing within 40 um")
for tag, a, b, g in sorted(hits, key=lambda h: h[3]):
    print("   our %-3s  vs %-12s   %s" % (a, b, tag if tag else "%.3f um" % g))
