"""Build slot_11.gds for the gf180mcu_ocd_chipalooza harness.

The harness drops a user project in with

    getcell slot_11 child 0 0 parent <X> <Y>

(scripts/get_project_gds.sh), so the anchor is the CELL ORIGIN, not the
bounding box, and the origin has to sit on the lower-left corner of the
slot 11 wrapper.  Everything below is therefore in "slot coordinates":
(0,0) = slot11 wrapper lower left = chipalooza_frame (349.76, 3794.65)
      = gf180mcu_ocd_chipalooza (375.76, 3820.65).

Slot 11 is placed unmirrored in chipalooza_frame, so no extra flip is
applied by the harness.

Orientation: the layout is flipped horizontally and then rotated +90
degrees, which is a single mirror at the 135 degree axis, (x,y)->(-y,-x),
KLayout's M135.  That puts rf_out_pad on the left edge and rf_in_pad on
the top edge, both facing the nearest padframe edge -- slot 10 is the
top-left slot, so left and top are the two chip edges next to us.

usage: python3 make_slot11.py <source.gds> <out.gds> [--dx F] [--dy F]
"""
import sys

import klayout.db as kdb

SRC_TOP = "lna_core_parts"
DST_TOP = "slot_11"

# Placement, slot coordinates, microns.  dx/dy are the translation applied
# after M135;  the resulting box is x in [dx-1080, dx], y in [dy-1110, dy-1].
#
# DX: the left edge lands at 85.00.  Slot 10's wrapper is the only one with
# anything inside it -- the s10_an[0]/s10_an[1] pad stack reaches x = 79.24
# -- so 85.00 is the leftmost we can sit and still clear it (5.76um of real
# metal-to-metal, measured by integration/clearance.py).
#
# DY: the top edge lands at 867.70, which is 41.99um above slot 10 and
# 57.90um below the chipalooza_frame top edge.  The limit is the frame's
# metal5 power strap at y = 833.70 over x = 1126.72..1393.02, which our
# metal passes 5.00um clear of;  integration/max_lift.py derives it.  The
# bounding box is NOT the thing to measure here -- the rotated block's top
# corners are empty, so the box sits closer to the frame than any shape in
# it does.
DX = 1165.000
DY = 868.700


def main():
    src, dst = sys.argv[1], sys.argv[2]
    dx, dy = DX, DY
    a = sys.argv[3:]
    while a:
        if a[0] == "--dx":
            dx = float(a[1]); a = a[2:]
        elif a[0] == "--dy":
            dy = float(a[1]); a = a[2:]
        else:
            raise SystemExit("unknown argument %s" % a[0])

    ly = kdb.Layout()
    ly.read(src)
    dbu = ly.dbu
    core = ly.cell(SRC_TOP)
    if core is None:
        raise SystemExit("no cell %s in %s" % (SRC_TOP, src))
    if ly.cell(DST_TOP) is not None:
        raise SystemExit("%s already contains a cell named %s" % (src, DST_TOP))

    before = core.dbbox()

    top = ly.create_cell(DST_TOP)
    # M135 == mirror at the x axis followed by R270 == flip horizontally
    # then rotate +90.  Built from the rot/mirror pair so the GDS comes out
    # as a plain SREF with reflection and angle 270, which magic reads back.
    t = kdb.Trans(3, True, int(round(dx / dbu)), int(round(dy / dbu)))
    assert t == kdb.Trans(kdb.Trans.M135, int(round(dx / dbu)), int(round(dy / dbu)))
    top.insert(kdb.CellInstArray(core.cell_index(), t))

    after = top.dbbox()
    print("source  %-18s (%8.3f,%8.3f)-(%8.3f,%8.3f)  %8.3f x %8.3f"
          % (SRC_TOP, before.left, before.bottom, before.right, before.top,
             before.width(), before.height()))
    print("placed  %-18s (%8.3f,%8.3f)-(%8.3f,%8.3f)  %8.3f x %8.3f"
          % (DST_TOP, after.left, after.bottom, after.right, after.top,
             after.width(), after.height()))
    assert abs(after.width() - before.height()) < 1e-6
    assert abs(after.height() - before.width()) < 1e-6

    # Where the two RF pads ended up, as a check on the orientation.
    for want in ("rf_in_pad", "rf_out_pad"):
        for li in ly.layer_indexes():
            for s in top.begin_shapes_rec(li).each():
                if s.shape().is_text() and s.shape().text.string == want:
                    p = s.shape().text.transformed(s.trans())
                    print("   %-11s -> (%8.3f,%8.3f)   %.2f from left, %.2f from top"
                          % (want, p.x * dbu, p.y * dbu,
                             p.x * dbu - after.left, after.top - p.y * dbu))

    opt = kdb.SaveLayoutOptions()
    opt.write_context_info = False          # freeze: no pcell regeneration
    opt.gds2_max_vertex_count = 8000
    ly.write(dst, opt)
    print("wrote %s" % dst)


main()
