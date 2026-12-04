"""Mark the sensitive devices so dummy COMP / Poly2 fill keeps away from them.

IND_MK rather than NDMY or RES_MK: its keep-out is the tightest of the three
-- 3um on both COMP and Poly2, against NDMY's 29.7um on Poly2 and RES_MK's
19.7um -- it carries no rules of its own (no area cap like NDMY's DE.3, no
spacing minimum like DE.4, no alternative device rule set like OTP_MK's O.*
family), and unlike RES_MK it takes no part in device extraction, so it does
not disturb LVS.

Marked:
  * transistors           -- the whole device: its diffusion, its gates and
                             its guard ring, as one filled rectangle
  * signal-path MIM caps  -- every MIM except the bias-decoupling banks
  * coils, de-embedding   -- already carried in the source file's IND_MK

NOT marked: the RF lines.  They are allowed to be filled.

The transistor region is not COMP-AND-Poly2.  That is only the gates --
505.8 um2 on this block, scattered over 296 slivers -- and leaves the
diffusion and the tap ring exposed.  The device is instead built as: the
COMP islands that touch Poly2, plus every COMP island within --ring of one
of them, clustered and filled to the cluster's bounding box.  There is no
GUARD_RING_MK in this layout and the device cells hold only the finger
strip, so the ring has to be found this way.  Measured on slot_11
(integration/guard_ring.py): nothing extra within 3 um, then at 5 um two
COMP islands carrying 423 um2 of p-tap come into range, and nothing more
appears out to 20 um -- hence the 5 um default.

Which MIMs are decoupling is a schematic question, not a geometric one, and
the layout carries labels for the seven ports only -- the bias nodes inside
the core are unlabelled, so a net probe cannot tell them apart.  From
xschem/lna_core_parts_lvs.spice:

    XC9 vss net1     ... c_width=49.89u m=4   lna_core_cg   bias decoupling
    XC1 vss vbias_cas... c_width=49.89u m=4   lna_core_cs   bias decoupling
    XC1 vm2 output_cs .. c_width=58.22u       lna_core_cg   signal
    XC15 input_cg rf_in_pad   c_width=34.71u  input match   signal
    XC11 output_cs rf_out_pad c_width=28u     output match  signal
    XCPI input_cg vss         c_width=26.71u  input match   signal

`net1` is M2's gate, fed from vbias_cg through XR1, so XC9 decouples a bias
line even though neither plate is named vbias_*.  XCPI has a vss plate but
sits on the signal node, so it is NOT decoupling and does get marked.  The
two decoupling banks are the only 49.89 x 49.89 um plates, which is what
--decoup-area selects; the script asserts the expected count so a design
change cannot silently reclassify them.

usage: python3 add_ind_blockers.py <in.gds> <out.gds> <topcell>
                                   [--grow UM] [--ring UM]
                                   [--decoup-area UM2] [--decoup-count N]
"""
import sys

import klayout.db as kdb

SRC, DST, TOP = sys.argv[1], sys.argv[2], sys.argv[3]
GROW = 1.0
RING = 5.0                     # see guard_ring.py
DECOUP_AREA = 2489.01          # 49.89 x 49.89 um
DECOUP_COUNT = 8               # two banks of m=4
TOL = 1.0
if "--grow" in sys.argv:
    GROW = float(sys.argv[sys.argv.index("--grow") + 1])
if "--ring" in sys.argv:
    RING = float(sys.argv[sys.argv.index("--ring") + 1])
if "--decoup-area" in sys.argv:
    DECOUP_AREA = float(sys.argv[sys.argv.index("--decoup-area") + 1])
if "--decoup-count" in sys.argv:
    DECOUP_COUNT = int(sys.argv[sys.argv.index("--decoup-count") + 1])

FUSETOP = (75, 0)
RESMK = [(110, 5), (110, 11), (110, 12), (110, 13), (110, 14), (110, 15), (110, 16)]

ly = kdb.Layout(); ly.read(SRC)
dbu = ly.dbu
U = lambda v: int(round(v / dbu))
top = ly.cell(TOP)
bb = top.dbbox()
A = bb.width() * bb.height()
um2 = lambda r: r.area() * dbu * dbu


def R(n, d=0):
    li = ly.find_layer(n, d)
    if li is None:
        return kdb.Region()
    r = kdb.Region(top.begin_shapes_rec(li)); r.merge()
    return r


for num, dt in ((22, 4), (30, 4)):
    if not R(num, dt).is_empty():
        print("WARNING: %d/%d dummy fill present. New IND_MK needs it 3um clear "
              "(DCF.12 / DPF.14) -- run this on the unfilled layout." % (num, dt))

before = R(151, 5)
print("existing IND_MK %.0f um2 (%.1f%%) in %d regions -- the coils, and the"
      % (um2(before), 100 * um2(before) / A, before.count()))
print("   de-embedding structures where the variant has them:")
for p in sorted(before.each(), key=lambda q: -q.area()):
    b = p.bbox()
    print("     %9.0f um2  %6.1f x %-6.1f um  at (%.0f,%.0f)"
          % (p.area() * dbu * dbu, (b.right - b.left) * dbu, (b.top - b.bottom) * dbu,
             b.left * dbu, b.bottom * dbu))

comp, poly = R(22), R(30)
gates = (comp & poly).merged()
dev = comp.interacting(poly)
near = comp.interacting(dev.sized(U(RING)))
# Cluster what belongs to one device: grow until the ring touches the
# diffusion, merge, take each blob's bounding box, then shrink that box back
# by the same amount.  The result is one filled rectangle per transistor,
# covering diffusion, gates and ring -- not a ring with a hole in it.
blobs = (dev + near).merged().sized(U(RING)).merged()
devs = kdb.Region()
for p in blobs.each():
    b = p.bbox()
    devs.insert(kdb.Box(b.left + U(RING), b.bottom + U(RING),
                        b.right - U(RING), b.top - U(RING)))
devs.merge()
print("transistors: %d gate slivers (%.1f um2) in %d diffusion islands (%.1f um2);"
      % (gates.count(), um2(gates), dev.count(), um2(dev)))
print("   with guard ring within %.1f um: %d COMP islands, %.1f um2 of COMP,"
      % (RING, near.count(), um2(near)))
print("   %.1f um2 of it p-tap -> %d device rectangles, %.1f um2 total"
      % (um2(near & R(31)), devs.count(), um2(devs)))
for p in sorted(devs.each(), key=lambda q: -q.area()):
    b = p.bbox()
    print("     %9.1f um2  %6.1f x %-6.1f um  at (%.1f,%.1f)"
          % (p.area() * dbu * dbu, (b.right - b.left) * dbu, (b.top - b.bottom) * dbu,
             b.left * dbu, b.bottom * dbu))

fuse = R(*FUSETOP)
sig, dec = kdb.Region(), kdb.Region()
for p in fuse.each():
    a = p.area() * dbu * dbu
    (dec if abs(a - DECOUP_AREA) <= TOL else sig).insert(p)
print("MIM caps: %d total, %d decoupling (%.1f um2 each), %d signal path"
      % (fuse.count(), dec.count(), DECOUP_AREA, sig.count()))
for p in sorted(sig.each(), key=lambda q: -q.area()):
    c = p.bbox().center()
    print("   signal MIM %8.2f um2 at (%8.3f,%8.3f)"
          % (p.area() * dbu * dbu, c.x * dbu, c.y * dbu))
if dec.count() != DECOUP_COUNT:
    raise SystemExit("expected %d decoupling MIMs, found %d -- check the netlist "
                     "before shipping this" % (DECOUP_COUNT, dec.count()))

add = (devs + sig).merged().sized(U(GROW)).merged()
# keep the marker inside the block: growing a shape that reaches the edge
# would push IND_MK past the boundary and enlarge the cell bbox
add &= kdb.Region(kdb.Box(U(bb.left), U(bb.bottom), U(bb.right), U(bb.top)))
add = (add - before).merged()

ind = ly.layer(151, 5)
for p in add.each():
    top.shapes(ind).insert(p)
after = R(151, 5)
print()
print("added %.0f um2;  IND_MK %.0f -> %.0f um2  (%.1f%% -> %.1f%% of the block)"
      % (um2(add), um2(before), um2(after),
         100 * um2(before) / A, 100 * um2(after) / A))
print("bbox unchanged: %s" % (top.dbbox() == bb))

opt = kdb.SaveLayoutOptions()
opt.write_context_info = False
opt.gds2_max_vertex_count = 8000
ly.write(DST, opt)
print("wrote %s" % DST)
