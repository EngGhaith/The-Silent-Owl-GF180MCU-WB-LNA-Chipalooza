"""Which newly drawn shape bridges two nets that used to be separate?

Takes the layout LVS calls clean and the one it does not, extracts both with
the coils cut at RES_MK (see net_groups.py for why), and reports the added
geometry that touches both of the two nets on the clean side.  That shape is
the bridge.

usage: python3 find_bridge.py <clean.gds> <broken.gds> <netA> <netB>
"""
import sys

import klayout.db as kdb

CLEAN, BROKEN, NA, NB = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]

NUM = {"m1": 34, "m2": 36, "m3": 42, "m4": 46, "m5": 81}
VIA = {"v1": 35, "v2": 38, "v3": 40, "v4": 41}
RESMK = [(117, 5), (110, 12), (110, 13), (110, 14), (110, 15), (110, 5)]


def load(path):
    ly = kdb.Layout(); ly.read(path)
    top = ly.cell("slot_11")
    cut = kdb.Region()
    for num, dt in RESMK:
        li = ly.find_layer(num, dt)
        if li is not None:
            cut += kdb.Region(top.begin_shapes_rec(li))
    cut.merge()
    raw, reg = {}, {}
    for nm, num in list(NUM.items()) + list(VIA.items()):
        li = ly.find_layer(num, 0)
        r = kdb.Region(top.begin_shapes_rec(li)) if li is not None else kdb.Region()
        r.merge()
        raw[nm] = r
        reg[nm] = (r - cut) if nm in NUM else r
    return ly, top, raw, reg


def extract(ly, top, reg):
    l2n = kdb.LayoutToNetlist(top.name, ly.dbu)
    l2n.threads = 8
    for nm, r in reg.items():
        l2n.register(r, nm)
    for a, v, b in (("m1", "v1", "m2"), ("m2", "v2", "m3"), ("m3", "v3", "m4"), ("m4", "v4", "m5")):
        l2n.connect(reg[a]); l2n.connect(reg[b]); l2n.connect(reg[v])
        l2n.connect(reg[a], reg[v]); l2n.connect(reg[v], reg[b])
    l2n.extract_netlist()
    return l2n


def netshapes(ly, top, l2n, reg, want):
    """Region per layer of the net carrying label `want`."""
    out = {}
    for nm, num in NUM.items():
        lt = ly.find_layer(num, 10)
        if lt is None:
            continue
        for s in top.begin_shapes_rec(lt).each():
            if not s.shape().is_text() or s.shape().text.string != want:
                continue
            t = s.shape().text.transformed(s.trans())
            net = l2n.probe_net(reg[nm], kdb.DPoint(t.x * ly.dbu, t.y * ly.dbu))
            if net is None:
                continue
            for nm2 in list(NUM) + list(VIA):
                sh = l2n.shapes_of_net(net, reg[nm2], True)
                if sh is None:
                    continue
                r = out.setdefault(nm2, kdb.Region())
                for x in sh.each():
                    r.insert(x)
            return {k: v.merged() for k, v in out.items()}
    return {}


print("extracting clean ...")
lyA, topA, rawA, regA = load(CLEAN)
l2nA = extract(lyA, topA, regA)
netA = netshapes(lyA, topA, l2nA, regA, NA)
netB = netshapes(lyA, topA, l2nA, regA, NB)
print("   %s: %s" % (NA, {k: round(v.area() * lyA.dbu ** 2, 1) for k, v in netA.items() if not v.is_empty()}))
print("   %s: %s" % (NB, {k: round(v.area() * lyA.dbu ** 2, 1) for k, v in netB.items() if not v.is_empty()}))

print("loading broken ...")
lyB, topB, rawB, regB = load(BROKEN)

print()
print("added geometry that touches BOTH %s and %s on the clean side:" % (NA, NB))
dbu = lyB.dbu
hits = 0
for nm in list(NUM) + list(VIA):
    added = rawB[nm] - rawA[nm]
    if added.is_empty():
        continue
    a = added.interacting(netA.get(nm, kdb.Region()))
    b = added.interacting(netB.get(nm, kdb.Region()))
    both = a & b
    touch_a = a.merged()
    touch_b = b.merged()
    if not touch_a.is_empty() or not touch_b.is_empty():
        print("  %-3s added %8.2f um2   touching %s: %d   touching %s: %d"
              % (nm, added.area() * dbu * dbu, NA, touch_a.count(), NB, touch_b.count()))
    for p in (added.interacting(netA.get(nm, kdb.Region()))
              .interacting(netB.get(nm, kdb.Region()))).each():
        bb = p.bbox()
        print("     BRIDGE on %-3s (%9.3f,%9.3f)-(%9.3f,%9.3f)  %.2f um2"
              % (nm, bb.left * dbu, bb.bottom * dbu, bb.right * dbu, bb.top * dbu,
                 p.area() * dbu * dbu))
        hits += 1
print()
print("direct bridges found: %d" % hits)
