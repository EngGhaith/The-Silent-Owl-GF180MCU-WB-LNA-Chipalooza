"""How much further up can slot_11 go before its metal reaches the frame?

The bounding box is the wrong thing to measure against: the top edge of the
rotated block is mostly empty, so the box comes within 1.2um of a frame
power strap while the nearest real metal is more than 40um away.  This
walks the block upwards and reports, for a set of required clearances, the
largest shift that still keeps every one of our shapes that far from
chipalooza_frame metal and from the slot wrapper pins.

usage: python3 max_lift.py <slot_11.gds> <chipalooza_top_dir>
"""
import sys

import klayout.db as kdb

GDS, TOPDIR = sys.argv[1], sys.argv[2]

FX, FY = 349.76, 3794.65
MAGSCALE = 200.0
SLOTY = {10: 413.00, 11: 0.0, 12: -413.00}
FRAME_TOP = 4720.245 - FY
MAGLAY = {"metal1": 34, "metal2": 36, "metal3": 42, "metal4": 46, "metal5": 81,
          "via1": 35, "via2": 38, "via3": 40, "via4": 41}
METALS = (34, 35, 36, 38, 40, 41, 42, 46, 81)

ly = kdb.Layout(); ly.read(GDS)
dbu = ly.dbu
U = lambda v: int(round(v / dbu))
top = ly.cell("slot_11")
BB = top.dbbox()

# Our metal, all layers merged, clipped to the top band -- nothing lower can
# reach the frame however far we lift, because the lift is bounded by the
# frame-top headroom anyway.
BAND = 200.0
ours = kdb.Region()
for num in METALS:
    li = ly.find_layer(num, 0)
    if li is None:
        continue
    ours += kdb.Region(top.begin_shapes_rec(li))
ours.merge()
tops = ours & kdb.Region(kdb.Box(U(BB.left - 1), U(BB.top - BAND),
                                 U(BB.right + 1), U(BB.top + 1)))
tb = tops.bbox()
print("our metal in the top %.0fum: %d polygons, highest at y = %.3f "
      "(bbox top is %.3f, so %.3f um of the box is empty)"
      % (BAND, tops.count(), tb.top * dbu, BB.top, BB.top - tb.top * dbu))

# chipalooza_frame metal anywhere above our current top, within our x span
frame = kdb.Region()
lay = None
for line in open("%s/magic/chipalooza_frame.mag" % TOPDIR, errors="replace"):
    if line.startswith("<< "):
        lay = line.strip()[3:-3].strip(); continue
    t = line.split()
    if not t or t[0] != "rect" or lay not in MAGLAY:
        continue
    a, b, c, d = (int(v) / MAGSCALE for v in t[1:5])
    x0, y0, x1, y1 = a - FX, b - FY, c - FX, d - FY
    if x1 < BB.left - 40 or x0 > BB.right + 40 or y1 < tb.top * dbu - 40:
        continue
    frame.insert(kdb.Box(U(x0), U(y0), U(x1), U(y1)))
frame.merge()
fb = frame.bbox()
print("frame metal above us: %d polygons, lowest at y = %.3f" % (frame.count(), fb.bottom * dbu))

# slot wrapper metal, which does not move with us but which we climb past
wrap = kdb.Region()
for n, dy in SLOTY.items():
    w = kdb.Layout(); w.read("%s/gds/slot%d_wrapper.gds" % (TOPDIR, n))
    c = w.top_cells()[0]
    for num in METALS:
        li = w.find_layer(num, 0)
        if li is None:
            continue
        r = kdb.Region(c.begin_shapes_rec(li))
        r.transform(kdb.Trans(0, False, 0, U(dy)))
        wrap += r
wrap.merge()

# Our whole metal matters against the wrappers (they span the slots), but the
# wrapper shapes are few, so clip to a corridor around them.
obstacles = frame + wrap
obstacles.merge()


def ok(lift, clear):
    m = tops.moved(0, U(lift))
    if not (m.sized(U(clear)) & frame).is_empty():
        return False
    # the full block against the wrappers
    f = ours.moved(0, U(lift))
    return (f.sized(U(clear)) & wrap).is_empty()


print()
print("required    max lift    resulting block        into slot 12")
print("clearance   (um)        top y      bottom y     (of 412.71 um)")
for clear in (1.0, 2.0, 3.0, 5.0, 10.0):
    lo, hi = 0.0, FRAME_TOP - BB.top        # never past the frame boundary
    if not ok(lo, clear):
        print("  %5.1f     (already violated at lift 0)" % clear)
        continue
    if ok(hi, clear):
        best = hi
    else:
        for _ in range(16):
            mid = (lo + hi) / 2
            if ok(mid, clear):
                lo = mid
            else:
                hi = mid
        best = lo
    best = int(best * 200) / 200.0          # snap down to the 0.005um grid
    t, b = BB.top + best, BB.bottom + best
    print("  %5.1f      %7.3f     %8.3f   %8.3f      %7.2f"
          % (clear, best, t, b, min(-0.29 - b, 412.71)))
print()
print("frame top edge is y = %.3f;  slot 10 top is 825.71" % FRAME_TOP)
