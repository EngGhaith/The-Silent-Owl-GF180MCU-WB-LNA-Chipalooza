"""Which net is at these points, and what is that net called?

Used before deleting geometry by hand: a stub that looks dead may be the
only connection of a pin, and a stub that looks like a pin may be a piece
of the supply plane.  Coils are cut at the resistor markers first, as in
net_groups.py, or the flood runs through a winding.

usage: python3 probe_points.py <gds> <topcell> layer:X:Y [layer:X:Y ...]
       layer is one of m1 m2 m3 m4 m5
"""
import sys

import klayout.db as kdb

SRC, TOP = sys.argv[1], sys.argv[2]
PTS = []
for a in sys.argv[3:]:
    lay, x, y = a.split(":")
    PTS.append((lay, float(x), float(y)))

NUM = {"m1": 34, "m2": 36, "m3": 42, "m4": 46, "m5": 81}
VIA = {"v1": 35, "v2": 38, "v3": 40, "v4": 41}
# Cut the metal at every device marker before flooding.
#   110/5 RES_MK and 110/11..16 Metal*_Res  -- the coils, or the flood walks
#     through a winding and fuses rf_in with the coil's far terminal.
#   117/5 CAP_MK                            -- the MIM caps.  Without this one
#     the via4 field over a top plate looks like an ordinary metal4-to-metal5
#     via and every capacitor becomes a short: the first run of this script
#     reported rf_in_pad, vbias_cas and vss as ONE net on a layout that passes
#     LVS.  find_mims.py leaves CAP_MK uncut on purpose -- it needs the plates
#     to survive -- and splits the via4 instead; here cutting is simpler.
RESMK = [(110, 5), (110, 11), (110, 12), (110, 13), (110, 14), (110, 15), (110, 16),
         (117, 5)]

ly = kdb.Layout(); ly.read(SRC)
dbu = ly.dbu
top = ly.cell(TOP)


def R(n, d=0):
    li = ly.find_layer(n, d)
    if li is None:
        return kdb.Region()
    r = kdb.Region(top.begin_shapes_rec(li)); r.merge()
    return r


cut = kdb.Region()
for n, d in RESMK:
    cut += R(n, d)
cut.merge()

l2n = kdb.LayoutToNetlist(top.name, dbu)
l2n.threads = 8
reg = {}
for nm, n in list(NUM.items()) + list(VIA.items()):
    r = R(n)
    if nm in NUM:
        r = r - cut
    l2n.register(r, nm)
    reg[nm] = r
for a, v, b in (("m1", "v1", "m2"), ("m2", "v2", "m3"), ("m3", "v3", "m4"), ("m4", "v4", "m5")):
    l2n.connect(reg[a]); l2n.connect(reg[b]); l2n.connect(reg[v])
    l2n.connect(reg[a], reg[v]); l2n.connect(reg[v], reg[b])
print("extracting ...")
l2n.extract_netlist()

named = {}
for nm, n in NUM.items():
    lt = ly.find_layer(n, 10)
    if lt is None:
        continue
    for s in top.begin_shapes_rec(lt).each():
        if not s.shape().is_text():
            continue
        t = s.shape().text.transformed(s.trans())
        net = l2n.probe_net(reg[nm], kdb.DPoint(t.x * dbu, t.y * dbu))
        if net is not None:
            named.setdefault(net.expanded_name(), set()).add(t.string)

print()
for lay, x, y in PTS:
    net = l2n.probe_net(reg[lay], kdb.DPoint(x, y))
    if net is None:
        print("%-3s (%9.3f,%9.3f)  NO NET -- no %s there" % (lay, x, y, lay))
        continue
    nid = net.expanded_name()
    labels = ", ".join(sorted(named.get(nid, set()))) or "(unlabelled)"
    area = 0.0
    for k in NUM:
        sh = l2n.shapes_of_net(net, reg[k], True)
        if sh:
            rr = kdb.Region()
            for p in sh.each():
                rr.insert(p)
            rr.merge()
            area += rr.area() * dbu * dbu
    print("%-3s (%9.3f,%9.3f)  net %-10s  %-28s total metal %.0f um2"
          % (lay, x, y, nid, labels, area))
