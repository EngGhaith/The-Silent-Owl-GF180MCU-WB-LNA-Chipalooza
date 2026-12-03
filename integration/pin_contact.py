"""Which chipalooza slot wrapper pins does our block actually land on?

For every labelled pin in the slot 10 / 11 / 12 wrappers, report whether our
metal touches the pin's own metal on the pin's own layer -- which is what
connecting to it means -- and, if so, which of our nets is there, taken from
our nearest label on that layer.

usage: python3 pin_contact.py <slot_11.gds> <chipalooza_top_dir>
"""
import sys

import klayout.db as kdb

GDS, TOPDIR = sys.argv[1], sys.argv[2]
# --shift DX DY: where the cell origin sits relative to the slot 11 wrapper
# corner, when the cell has been moved in the chip instead of its contents.
SHIFT = (0.0, 0.0)
if len(sys.argv) > 3:
    if sys.argv[3] != "--shift":
        raise SystemExit("unknown argument %s" % sys.argv[3])
    SHIFT = (float(sys.argv[4]), float(sys.argv[5]))
SLOTY = {10: 413.00, 11: 0.0, 12: -413.00}
NAME = {34: "M1", 36: "M2", 42: "M3", 46: "M4", 81: "M5"}

ly = kdb.Layout(); ly.read(GDS)
dbu = ly.dbu
U = lambda v: int(round(v / dbu))
top = ly.cell("slot_11")

ours, ourlab = {}, {}
for num in NAME:
    li = ly.find_layer(num, 0)
    if li is not None:
        r = kdb.Region(top.begin_shapes_rec(li))
        r.transform(kdb.Trans(0, False, U(SHIFT[0]), U(SHIFT[1])))
        r.merge()
        ours[num] = r
    lt = ly.find_layer(num, 10)
    labs = []
    if lt is not None:
        for s in top.begin_shapes_rec(lt).each():
            if s.shape().is_text():
                t = s.shape().text.transformed(s.trans())
                labs.append((t.string, t.x * dbu + SHIFT[0], t.y * dbu + SHIFT[1]))
    ourlab[num] = labs

rows = []
for n, dy in sorted(SLOTY.items()):
    w = kdb.Layout(); w.read("%s/gds/slot%d_wrapper.gds" % (TOPDIR, n))
    c = w.top_cells()[0]
    wreg = {}
    for num in NAME:
        li = w.find_layer(num, 0)
        if li is None:
            continue
        r = kdb.Region(c.begin_shapes_rec(li))
        r.transform(kdb.Trans(0, False, 0, U(dy)))
        r.merge()
        wreg[num] = r
    seen = set()
    for li in w.layer_indexes():
        info = w.get_info(li)
        if info.layer not in NAME:
            continue
        for s in c.begin_shapes_rec(li).each():
            if not s.shape().is_text():
                continue
            t = s.shape().text.transformed(s.trans())
            px, py = t.x * w.dbu, t.y * w.dbu + dy
            key = (n, t.string, info.layer)
            if key in seen:
                continue
            seen.add(key)
            lay = info.layer
            pin = wreg.get(lay, kdb.Region()).interacting(
                kdb.Region(kdb.Box(U(px) - 2, U(py) - 2, U(px) + 2, U(py) + 2)))
            if pin.is_empty():
                continue
            hit = ours.get(lay, kdb.Region()) & pin
            if hit.is_empty():
                rows.append((n, t.string, NAME[lay], px, py, None, None))
                continue
            hb = hit.bbox()
            cx, cy = hb.center().x * dbu, hb.center().y * dbu
            near = sorted(ourlab[lay], key=lambda l: (l[1] - cx) ** 2 + (l[2] - cy) ** 2)
            net = near[0][0] if near else "?"
            d = ((near[0][1] - cx) ** 2 + (near[0][2] - cy) ** 2) ** 0.5 if near else 0.0
            rows.append((n, t.string, NAME[lay], px, py, hit.area() * dbu * dbu, (net, d)))

print("%-5s %-14s %-4s %9s %9s  %12s  %s"
      % ("slot", "pin", "lay", "pin x", "pin y", "contact", "our nearest label on that layer"))
for n, name, lay, px, py, area, net in rows:
    if area is None:
        print("%-5d %-14s %-4s %9.2f %9.2f  %12s" % (n, name, lay, px, py, "-"))
    else:
        print("%-5d %-14s %-4s %9.2f %9.2f  %9.2f u2  %s  (%.1f um away)"
              % (n, name, lay, px, py, area, net[0], net[1]))
print()
print("connected: %d of %d pins" % (sum(1 for r in rows if r[5] is not None), len(rows)))
