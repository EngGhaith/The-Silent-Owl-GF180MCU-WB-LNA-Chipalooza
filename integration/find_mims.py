"""Locate every MIM capacitor and say which net each plate is on.

In this PDK (mim_option B) a MIM is the `fusetop` top plate sitting over a
metal4 bottom plate, with via4 up to metal5 -- mim_b.rb derives the device
as `fusetop.sized(1.06).and(topmin1_metal.interacting(fusetop))`.  So the
top plates are simply the fusetop polygons, and the bottom plate is the
metal4 under each one.

Classification is by net, not by cell name: a MIM whose two plates land on
a supply and a bias node is decoupling; one with a plate on a signal node
is in the signal path.  The coils are cut at RES_MK first, exactly as
net_groups.py does, or the flood walks through a winding and fuses nets
that are not actually connected.

usage: python3 find_mims.py <gds> <topcell>
"""
import sys

import klayout.db as kdb

SRC, TOP = sys.argv[1], sys.argv[2]

NUM = {"m1": 34, "m2": 36, "m3": 42, "m4": 46, "m5": 81}
VIA = {"v1": 35, "v2": 38, "v3": 40, "v4": 41}
# Cut the metal at the resistor markers so a connectivity flood does not run
# through a coil.  RES_MK is 110/5 and the metal resistors are 110/11..16;
# 117/5 is CAP_MK, the MIM marker -- cutting that one removes the MIM's own
# metal4 bottom plate, so the plate probe lands on nearby routing instead and
# the cap reads as being on the wrong net.
RESMK = [(110, 5), (110, 11), (110, 12), (110, 13), (110, 14), (110, 15), (110, 16)]
FUSETOP = (75, 0)
SUPPLY = {"vdd", "vss", "vdd_5v0", "vss_5v0"}
BIAS = {"vbias_cg", "vbias_cs", "vbias_cas"}

ly = kdb.Layout(); ly.read(SRC)
dbu = ly.dbu
top = ly.cell(TOP)
um2 = lambda r: r.area() * dbu * dbu


def R(n, d=0):
    li = ly.find_layer(n, d)
    if li is None:
        return kdb.Region()
    r = kdb.Region(top.begin_shapes_rec(li)); r.merge()
    return r


fuse = R(*FUSETOP)
print("%s   top %s" % (SRC, TOP))
print("fusetop %d/%d: %d polygons, %.1f um2" % (FUSETOP[0], FUSETOP[1], fuse.count(), um2(fuse)))
if fuse.is_empty():
    raise SystemExit("no MIM top plates found")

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
    reg[nm] = r

# Split via4 into the ones landing on a MIM top plate and the rest.  Without
# this the capacitor is shorted: a via4 over the top plate looks like an
# ordinary metal4-to-metal5 via, so both plates come back as one net and
# every MIM reads as "top and bottom on the same net".  The top plate is its
# own conductor -- fusetop -- reachable only upward through those vias.
v4_mim = reg["v4"].interacting(fuse)
reg["v4"] = reg["v4"] - v4_mim
reg["mim"] = fuse
reg["v4mim"] = v4_mim
print("via4 on MIM top plates: %d of %d" % (v4_mim.count(), v4_mim.count() + reg["v4"].count()))

for nm in list(NUM) + list(VIA) + ["mim", "v4mim"]:
    l2n.register(reg[nm], nm)
for a, v, b in (("m1", "v1", "m2"), ("m2", "v2", "m3"), ("m3", "v3", "m4"), ("m4", "v4", "m5")):
    l2n.connect(reg[a]); l2n.connect(reg[b]); l2n.connect(reg[v])
    l2n.connect(reg[a], reg[v]); l2n.connect(reg[v], reg[b])
l2n.connect(reg["mim"]); l2n.connect(reg["v4mim"])
l2n.connect(reg["mim"], reg["v4mim"]); l2n.connect(reg["v4mim"], reg["m5"])
l2n.extract_netlist()

# Name the nets we can, from the labels on each metal layer.
#
# Key on expanded_name(), not on id(): probe_net hands back a fresh Python
# wrapper for the same underlying net every time it is called, so an
# id()-keyed table never matches on lookup and every MIM comes back
# unlabelled.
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


def net_at(layer, pt):
    net = l2n.probe_net(reg[layer], kdb.DPoint(pt.x * dbu, pt.y * dbu))
    if net is None:
        return None, set()
    return net.expanded_name(), named.get(net.expanded_name(), set())


def inside_point(region):
    """A point that is really inside the region, not merely in its bbox.

    The MIM bottom plate is an annulus of metal4 around the top plate's via
    field, so its bounding-box centre lands in the hole and probe_net
    returns nothing -- which reads as "unconnected" when the plate is fine.
    """
    best = None
    for p in region.merged().each():
        if best is None or p.area() > best.area():
            best = p
    if best is None:
        return None
    b = best.bbox()
    c = b.center()
    if not (kdb.Region(best) & kdb.Region(kdb.Box(c.x - 1, c.y - 1, c.x + 1, c.y + 1))).is_empty():
        return c
    # walk the hull inward a little
    for v in best.each_point_hull():
        for dx, dy in ((2, 2), (-2, 2), (2, -2), (-2, -2)):
            q = kdb.Point(v.x + dx, v.y + dy)
            if not (kdb.Region(best) & kdb.Region(kdb.Box(q.x - 1, q.y - 1, q.x + 1, q.y + 1))).is_empty():
                return q
    return None


print()
print("%-4s %10s %12s   %-26s %-26s %s"
      % ("#", "area um2", "centre", "top plate net (m5)", "bottom plate net (m4)", "verdict"))
decoup, signal, unknown = [], [], []
for i, p in enumerate(sorted(fuse.each(), key=lambda q: (-q.area(), q.bbox().left))):
    b = p.bbox()
    c = b.center()
    tid, tn = net_at("mim", c)
    # the bottom plate is the metal4 under this top plate, grown a little so
    # the ring around the via field is included
    bp = reg["m4"] & kdb.Region(p).sized(int(round(1.5 / dbu)))
    q = inside_point(bp)
    bid, bn = net_at("m4", q) if q is not None else (None, set())
    tl = ",".join(sorted(tn)) or ("net " + tid if tid else "?")
    bl = ",".join(sorted(bn)) or ("net " + bid if bid else "?")
    # Advisory only.  Whether a cap decouples a BIAS line cannot be decided
    # from the layout: the bias nodes inside the core carry no labels, and a
    # cap with one plate on vss may equally be a matching cap on a signal
    # node -- XCPI is exactly that, and shares its top-plate net with the
    # input coupling cap.  add_ind_blockers.py makes the real call from
    # xschem/lna_core_parts_lvs.spice.
    both = tn | bn
    if both & BIAS and both & SUPPLY:
        verdict = "bias decoupling (bias net + supply)"
        decoup.append(i)
    elif both & SUPPLY:
        verdict = "one plate on supply - check netlist"
        unknown.append(i)
    elif both:
        verdict = "SIGNAL (touches %s)" % ",".join(sorted(both))
        signal.append(i)
    else:
        verdict = "no labelled net - check netlist"
        unknown.append(i)
    print("%-4d %10.2f %12s   %-26s %-26s %s"
          % (i, p.area() * dbu * dbu, "%.1f,%.1f" % (c.x * dbu, c.y * dbu), tl, bl, verdict))

print()
print("decoupling %d   signal %d   unknown %d" % (len(decoup), len(signal), len(unknown)))
