"""Put OTP_MK over the block but cut it back from the transistors.

OTP_MK (173/5) is the one marker that blocks metal fill without also
blocking COMP or Poly2 fill, but inside it the deck swaps in an alternative
FEOL rule set (otp_mk.rb) and that set contains one rule with no normal
counterpart:

    O.PL.ORT : comp_otp.not(poly_otp).edges.and(tgate_edges)
               .without_angle(0).not_interacting(v5_xtor)

i.e. every source/drain edge that coincides with a gate edge and is not
horizontal.  Gates running vertically are illegal under OTP_MK and legal
without it.  The Chipalooza copy is m135-rotated so its gates lie
horizontally and a blanket marker is clean; the Chipathon copy is not, and
a blanket marker gives 208 O.PL.ORT.

The fix is geometric, not a rule waiver: keep the marker off the devices.
Everything the rule looks at -- comp_otp, poly_otp -- is an AND with
otp_mk, so a device whose COMP lies outside the marker contributes no
edges at all.  Two ways to cut, selected with --mode:

  gate    hole = (COMP AND Poly2) oversized by --clear.  Smallest hole, but
          it slices each transistor's COMP in two, and the fragments are
          then judged by O.DF.3a / O.DF.9 as if they were separate islands.
  island  hole = every COMP polygon that touches Poly2, oversized by
          --clear.  Bigger hole, but no COMP is ever cut, so no fragment
          rules can fire.  The default, and the one to trust.

The holes let top-level metal fill reach the devices.  That is the price;
measure it (the script prints it) before deciding it matters.

usage: python3 shape_otp.py <in.gds> <out.gds> <topcell>
                            [--mode island|gate] [--clear UM] [--replace]
"""
import sys

import klayout.db as kdb

SRC, DST, TOP = sys.argv[1], sys.argv[2], sys.argv[3]
MODE = "island"
CLEAR = 0.5
REPLACE = "--replace" in sys.argv
if "--mode" in sys.argv:
    MODE = sys.argv[sys.argv.index("--mode") + 1]
if "--clear" in sys.argv:
    CLEAR = float(sys.argv[sys.argv.index("--clear") + 1])
if MODE not in ("island", "gate"):
    raise SystemExit("--mode must be island or gate")

ly = kdb.Layout(); ly.read(SRC)
dbu = ly.dbu
U = lambda v: int(round(v / dbu))
top = ly.cell(TOP)
bb = top.dbbox()
A = bb.width() * bb.height()
um2 = lambda r: r.area() * dbu * dbu


def R(n, d=0):
    li = ly.find_layer(n, d)
    r = kdb.Region(top.begin_shapes_rec(li)) if li is not None else kdb.Region()
    r.merge()
    return r


comp, poly = R(22), R(30)
gates = (comp & poly).merged()
print("block   (%.3f,%.3f)-(%.3f,%.3f)  %.0f um2" % (bb.left, bb.bottom, bb.right, bb.top, A))
print("gates   %d regions, %.1f um2" % (gates.count(), um2(gates)))

if MODE == "gate":
    hole = gates.sized(U(CLEAR)).merged()
else:
    hole = comp.interacting(poly).sized(U(CLEAR)).merged()
    print("devices %d COMP islands, %.1f um2 before growing"
          % (comp.interacting(poly).count(), um2(comp.interacting(poly))))
print("hole    %d regions, %.1f um2  (%.3f%% of the block)  mode=%s clear=%.2fum"
      % (hole.count(), um2(hole), 100 * um2(hole) / A, MODE, CLEAR))

otpl = ly.layer(173, 5)
before = R(173, 5)
if not before.is_empty():
    print("existing OTP_MK %.0f um2 (%.1f%%)%s"
          % (um2(before), 100 * um2(before) / A, "  -- replaced" if REPLACE else "  -- kept, holes cut in it"))

base = kdb.Region(kdb.Box(U(bb.left), U(bb.bottom), U(bb.right), U(bb.top))) if REPLACE or before.is_empty() else before
otp = (base - hole).merged()
top.shapes(otpl).clear()
for p in otp.each():
    top.shapes(otpl).insert(p)

check = R(173, 5)
print()
print("OTP_MK  %d polygons, %.0f um2  (%.1f%% of the block)"
      % (check.count(), um2(check), 100 * um2(check) / A))
left = (comp.interacting(poly) & check)
print("device COMP still under OTP_MK: %.3f um2%s"
      % (um2(left), "" if um2(left) == 0 else "   <<< O.PL.ORT can still fire"))

opt = kdb.SaveLayoutOptions()
opt.write_context_info = False
opt.gds2_max_vertex_count = 8000
ly.write(DST, opt)
print("wrote %s" % DST)
