"""Remove the slot-12 supply stubs on the right edge of the block.

The block reaches the frame's right-edge pins through nine identical via
stacks -- three per slot -- each one instance of the cell NP_via_dev$2:
a 153.72 x 30 um metal3/metal4/metal5 bar with ~11856 via3 and ~11856 via4
between them, plus a 5.02 um metal5 tail drawn in slot_11 itself that
carries the bar out to the block edge at x 1271.94.

Slot 12 is shared with another project, so its three stubs come out.

**The cell must not be edited.**  NP_via_dev$2 is placed nine times, so
erasing a shape inside it would remove a piece of the slot-10 and slot-11
stacks as well.  What is deleted here is three *instances* of it, plus the
three top-level metal5 tails that belong to them.  No PG grid cell is
touched -- the grid is NP_E2_PG_PLAIN_10* and nothing in this script
refers to it.

usage: python3 remove_slot12_stubs.py <in.gds> <out.gds> <topcell>
                                      [--below Y] [--cell NAME] [--dry-run]
"""
import sys

import klayout.db as kdb

SRC, DST, TOP = sys.argv[1], sys.argv[2], sys.argv[3]
BELOW = 0.0
CELL = "NP_via_dev$2"
DRY = "--dry-run" in sys.argv
if "--below" in sys.argv:
    BELOW = float(sys.argv[sys.argv.index("--below") + 1])
if "--cell" in sys.argv:
    CELL = sys.argv[sys.argv.index("--cell") + 1]

ly = kdb.Layout(); ly.read(SRC)
dbu = ly.dbu
top = ly.cell(TOP)
bb0 = top.dbbox()

c = ly.cell(CELL)
if c is None:
    raise SystemExit("no cell named %s" % CELL)
tgt = c.cell_index()

doomed, kept = [], []
for i in top.each_inst():
    if i.cell_index != tgt:
        continue
    b = i.bbox()
    (doomed if b.top * dbu < BELOW else kept).append((i, b))
print("%s: %d instance(s) below y=%.3f, %d kept"
      % (CELL, len(doomed), BELOW, len(kept)))
for i, b in doomed:
    print("   DELETE instance (%9.3f,%9.3f)-(%9.3f,%9.3f)"
          % (b.left * dbu, b.bottom * dbu, b.right * dbu, b.top * dbu))
for i, b in kept:
    print("   keep   instance (%9.3f,%9.3f)-(%9.3f,%9.3f)"
          % (b.left * dbu, b.bottom * dbu, b.right * dbu, b.top * dbu))

# Top-cell geometry that belongs to a deleted instance, matched by sitting in
# the same 30um band -- not by a hard-coded coordinate list.  Two kinds:
#   tail  -- the metal5 run from the bar out to the block edge, on its right
#   tab   -- the 5um bridge from the grid edge to the bar start, on its left.
#            Leaving the tabs behind is what showed up as three small notches
#            poking out of the via field after the first pass.
LAYERS = [(34, 0, "M1"), (35, 0, "V1"), (36, 0, "M2"), (38, 0, "V2"),
          (42, 0, "M3"), (40, 0, "V3"), (46, 0, "M4"), (41, 0, "V4"), (81, 0, "M5")]
REACH = 8.0                                   # how far left of the bar a tab may start
bits = []
for num, dt, nm in LAYERS:
    li = ly.find_layer(num, dt)
    if li is None:
        continue
    for s in top.shapes(li).each():
        p = s.polygon
        if p is None:
            continue
        b = p.bbox()
        for _, db in doomed:
            if not (b.bottom >= db.bottom and b.top <= db.top):
                continue
            if b.left >= db.right:
                bits.append((li, s, b, nm, "tail")); break
            if b.right <= db.left and b.right >= db.left - int(round(REACH / dbu)):
                bits.append((li, s, b, nm, "tab")); break

print("top-cell pieces to delete: %d" % len(bits))
area = 0.0
for li, s, b, nm, kind in sorted(bits, key=lambda t: (t[4], t[3])):
    a = s.polygon.area() * dbu * dbu
    area += a
    print("   DELETE %-4s %-2s  (%9.3f,%9.3f)-(%9.3f,%9.3f)  %7.1f um2"
          % (kind, nm, b.left * dbu, b.bottom * dbu, b.right * dbu, b.top * dbu, a))
print("   total %.1f um2" % area)

if DRY:
    print("\n--dry-run: nothing written")
    raise SystemExit(0)

for li, s, _, _, _ in bits:
    top.shapes(li).erase(s)
for i, _ in doomed:
    top.erase(i)

# the cell itself must survive for the other six placements
left = sum(1 for i in top.each_inst() if i.cell_index == tgt)
print()
print("%s still placed %d time(s)" % (CELL, left))
print("cell %s still in the layout: %s" % (CELL, ly.cell(CELL) is not None))
print("bbox %s -> %s" % (bb0, top.dbbox()))

opt = kdb.SaveLayoutOptions()
opt.write_context_info = False
opt.gds2_max_vertex_count = 8000
ly.write(DST, opt)
print("wrote %s" % DST)
