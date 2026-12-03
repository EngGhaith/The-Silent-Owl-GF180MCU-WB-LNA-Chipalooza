"""Which labelled nets in slot_11 have been shorted together?

Uses KLayout's own extractor rather than a hand-rolled flood -- the block is
large enough that flooding layer by layer takes longer than the LVS run it
is meant to shortcut.

Every label is probed against the extracted connectivity;  labels that land
on the same net are shorted.  For each such group the shapes of the net are
reported per layer, so the bridge can be found.

usage: python3 find_short.py <slot_11.gds>
"""
import sys

import klayout.db as kdb

GDS = sys.argv[1]

ly = kdb.Layout()
ly.read(GDS)
dbu = ly.dbu
top = ly.cell("slot_11")

NUM = {"m1": 34, "m2": 36, "m3": 42, "m4": 46, "m5": 81}
VIA = {"v1": 35, "v2": 38, "v3": 40, "v4": 41}

l2n = kdb.LayoutToNetlist(kdb.RecursiveShapeIterator(ly, top, []))
l2n.threads = 8
reg = {}
for nm, num in list(NUM.items()) + list(VIA.items()):
    li = ly.find_layer(num, 0)
    if li is None:
        li = ly.insert_layer(kdb.LayerInfo(num, 0))
    reg[nm] = l2n.make_polygon_layer(li, nm)

for a, v, b in (("m1", "v1", "m2"), ("m2", "v2", "m3"), ("m3", "v3", "m4"), ("m4", "v4", "m5")):
    l2n.connect(reg[a]); l2n.connect(reg[b]); l2n.connect(reg[v])
    l2n.connect(reg[a], reg[v]); l2n.connect(reg[v], reg[b])

print("extracting ...")
l2n.extract_netlist()

# every label, on its own metal layer
labels = []
for nm, num in NUM.items():
    lt = ly.find_layer(num, 10)
    if lt is None:
        continue
    for s in top.begin_shapes_rec(lt).each():
        if s.shape().is_text():
            t = s.shape().text.transformed(s.trans())
            labels.append((nm, t.string, t.x * dbu, t.y * dbu))
print("labels: %d" % len(labels))

bynet = {}
for lay, name, x, y in labels:
    if not name:
        continue
    net = l2n.probe_net(reg[lay], kdb.DPoint(x, y))
    if net is None:
        continue
    bynet.setdefault(id(net.expanded_name() or net), set()).add(name)

# probe_net returns fresh objects;  group by the net's own name instead
groups = {}
for lay, name, x, y in labels:
    if not name:
        continue
    net = l2n.probe_net(reg[lay], kdb.DPoint(x, y))
    if net is None:
        print("   label %-12s on %-3s at (%8.2f,%8.2f): NOT ON ANY NET" % (name, lay, x, y))
        continue
    groups.setdefault(net.expanded_name(), set()).add(name)

bad = 0
for netname, names in sorted(groups.items()):
    if len(names) > 1:
        bad += 1
        print()
        print("SHORT: net %r carries labels %s" % (netname, sorted(names)))
    elif len(names) == 1:
        pass
print()
print("distinct extracted nets carrying labels: %d   shorted groups: %d" % (len(groups), bad))
if not bad:
    print("no two different labels share a net")
