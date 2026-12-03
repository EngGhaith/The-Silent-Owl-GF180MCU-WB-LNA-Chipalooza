"""Which labelled nets share a net, with the coils cut like magic cuts them.

A plain connectivity extraction is useless on this block: the inductors are
metal, so a flood walks straight through them and fuses rf_in/rf_out with
whatever the coil's far terminal is.  Magic does not, because RES_MK marks
those windings as metal-resistor devices.  Subtracting the RES_MK region
from every metal layer reproduces that: the winding stops conducting and
only its terminals remain.

Validate on a layout LVS calls clean before trusting it on one it does not.

usage: python3 net_groups.py <slot_11.gds> [--nocut]
"""
import sys

import klayout.db as kdb

GDS = sys.argv[1]
CUT = "--nocut" not in sys.argv

ly = kdb.Layout(); ly.read(GDS)
dbu = ly.dbu
top = ly.cell("slot_11")

NUM = {"m1": 34, "m2": 36, "m3": 42, "m4": 46, "m5": 81}
VIA = {"v1": 35, "v2": 38, "v3": 40, "v4": 41}
RESMK = [(117, 5), (110, 12), (110, 13), (110, 14), (110, 15), (110, 5)]

cut = kdb.Region()
if CUT:
    for num, dt in RESMK:
        li = ly.find_layer(num, dt)
        if li is not None:
            cut += kdb.Region(top.begin_shapes_rec(li))
    cut.merge()
    print("RES_MK cut area: %.1f um2" % (cut.area() * dbu * dbu))

l2n = kdb.LayoutToNetlist(top.name, ly.dbu)
l2n.threads = 8
reg = {}
for nm, num in list(NUM.items()) + list(VIA.items()):
    li = ly.find_layer(num, 0)
    r = kdb.Region(top.begin_shapes_rec(li)) if li is not None else kdb.Region()
    r.merge()
    if CUT and nm in NUM:
        r = r - cut
    l2n.register(r, nm)
    reg[nm] = r

for a, v, b in (("m1", "v1", "m2"), ("m2", "v2", "m3"), ("m3", "v3", "m4"), ("m4", "v4", "m5")):
    l2n.connect(reg[a]); l2n.connect(reg[b]); l2n.connect(reg[v])
    l2n.connect(reg[a], reg[v]); l2n.connect(reg[v], reg[b])

print("extracting ...")
l2n.extract_netlist()

groups = {}
for nm, num in NUM.items():
    lt = ly.find_layer(num, 10)
    if lt is None:
        continue
    for s in top.begin_shapes_rec(lt).each():
        if not s.shape().is_text():
            continue
        t = s.shape().text.transformed(s.trans())
        if not t.string:
            continue
        net = l2n.probe_net(reg[nm], kdb.DPoint(t.x * dbu, t.y * dbu))
        if net is None:
            continue
        groups.setdefault(net.expanded_name(), set()).add(t.string)

bad = 0
for netname, names in sorted(groups.items()):
    tag = ""
    if len(names) > 1:
        bad += 1
        tag = "   <<< SHORTED"
    print("   net %-10s %s%s" % (netname, sorted(names), tag))
print()
print("label-carrying nets: %d   shorted groups: %d" % (len(groups), bad))
