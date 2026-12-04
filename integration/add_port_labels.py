"""Put port labels on the slot_11-level routing.

LVS against slot_11 reports "Top level cell failed pin matching" for one
reason only: every label lives inside the core cell, one level down, so
magic extracts slot_11 with no ports at all.  Labelling the pad routing that
slot_11 itself owns gives it the same seven ports the schematic has.

A label is only placed where the net actually has metal drawn in slot_11 --
if a net is entirely inside the core, it is reported, not invented.

usage: python3 add_port_labels.py <in.gds> <out.gds>
"""
import sys

import klayout.db as kdb

SRC, DST = sys.argv[1], sys.argv[2]
NUM = {"m1": 34, "m2": 36, "m3": 42, "m4": 46, "m5": 81}
VIA = {"v1": 35, "v2": 38, "v3": 40, "v4": 41}
RESMK = [(117, 5), (110, 12), (110, 13), (110, 14), (110, 15), (110, 5)]
WANT = ["rf_in_pad", "rf_out_pad", "vdd", "vss", "vbias_cg", "vbias_cs", "vbias_cas"]

ly = kdb.Layout(); ly.read(SRC)
dbu = ly.dbu
U = lambda v: int(round(v / dbu))
top = ly.cell("slot_11")

cut = kdb.Region()
for num, dt in RESMK:
    li = ly.find_layer(num, dt)
    if li is not None:
        cut += kdb.Region(top.begin_shapes_rec(li))
cut.merge()

l2n = kdb.LayoutToNetlist(top.name, dbu)
l2n.threads = 8
reg, own = {}, {}
for nm, num in list(NUM.items()) + list(VIA.items()):
    li = ly.find_layer(num, 0)
    r = kdb.Region(top.begin_shapes_rec(li)) if li is not None else kdb.Region()
    r.merge()
    if nm in NUM:
        own[nm] = kdb.Region(top.shapes(li)) if li is not None else kdb.Region()
        own[nm].merge()
        r = r - cut
    l2n.register(r, nm)
    reg[nm] = r
for a, v, b in (("m1", "v1", "m2"), ("m2", "v2", "m3"), ("m3", "v3", "m4"), ("m4", "v4", "m5")):
    l2n.connect(reg[a]); l2n.connect(reg[b]); l2n.connect(reg[v])
    l2n.connect(reg[a], reg[v]); l2n.connect(reg[v], reg[b])
print("extracting ...")
l2n.extract_netlist()

# Drop any port label slot_11 owns that no longer sits on metal.  Editing the
# pad routing can pull the metal out from under a label placed earlier;  the
# label then survives as a top-level port wired to nothing, and LVS reports
# the real net as having no pin while an orphan port goes unmatched.  That is
# exactly what a pad swap did here to vdd.
dropped = []
keep = set()
for nm, num in NUM.items():
    lt = ly.find_layer(num, 10)
    li = ly.find_layer(num, 0)
    if lt is None or li is None:
        continue
    metal = kdb.Region(top.begin_shapes_rec(li))
    metal.merge()
    for s in list(top.shapes(lt).each()):
        if not s.is_text() or s.text.string not in WANT:
            continue
        x, y = s.text.x, s.text.y
        if metal.interacting(kdb.Region(kdb.Box(x - 1, y - 1, x + 1, y + 1))).is_empty():
            dropped.append((s.text.string, nm, x * dbu, y * dbu))
            top.shapes(lt).erase(s)
        else:
            keep.add(s.text.string)
for name, nm, x, y in dropped:
    print("   dropped orphaned %-11s label on %s at (%9.3f,%9.3f)" % (name, nm, x, y))
if keep:
    print("   already labelled on metal: %s" % ", ".join(sorted(keep)))
WANT = [w for w in WANT if w not in keep]
if not WANT:
    print("   nothing to place")

# where each wanted net currently has a label (inside the core)
seed = {}
for nm, num in NUM.items():
    lt = ly.find_layer(num, 10)
    if lt is None:
        continue
    for s in top.begin_shapes_rec(lt).each():
        if not s.shape().is_text():
            continue
        t = s.shape().text.transformed(s.trans())
        if t.string in WANT and t.string not in seed:
            seed[t.string] = (nm, t.x * dbu, t.y * dbu)

placed, missing = [], []
for name in WANT:
    if name not in seed:
        missing.append((name, "no label anywhere"))
        continue
    lay, x, y = seed[name]
    net = l2n.probe_net(reg[lay], kdb.DPoint(x, y))
    if net is None:
        missing.append((name, "label not on any net"))
        continue
    # the net's shapes that slot_11 itself owns
    best = None
    for nm in NUM:
        sh = l2n.shapes_of_net(net, reg[nm], True)
        if sh is None:
            continue
        r = kdb.Region()
        for p in sh.each():
            r.insert(p)
        r = r & own[nm]
        for p in r.merged().each():
            a = p.area()
            if best is None or a > best[0]:
                best = (a, nm, p)
    if best is None:
        missing.append((name, "net has no metal drawn in slot_11 itself"))
        continue
    _, nm, poly = best
    b = poly.bbox()
    pt = kdb.Point(b.center().x, b.center().y)
    if (kdb.Region(poly) & kdb.Region(kdb.Box(pt.x - 1, pt.y - 1, pt.x + 1, pt.y + 1))).is_empty():
        pt = poly.each_point_hull().__next__()      # fall back to a hull point
    lt = ly.layer(NUM[nm], 10)
    top.shapes(lt).insert(kdb.Text(name, kdb.Trans(pt.x, pt.y)))
    placed.append((name, nm, pt.x * dbu, pt.y * dbu, best[0] * dbu * dbu))

print()
for name, nm, x, y, a in placed:
    print("   %-11s -> %s at (%9.3f,%9.3f)   on a %.1f um2 slot_11 shape" % (name, nm, x, y, a))
for name, why in missing:
    print("   %-11s NOT LABELLED: %s" % (name, why))
print()
print("placed %d of %d" % (len(placed), len(WANT)))

opt = kdb.SaveLayoutOptions()
opt.write_context_info = False
opt.gds2_max_vertex_count = 8000
ly.write(DST, opt)
print("wrote %s" % DST)
