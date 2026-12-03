"""Draw the chip DRC violations.

Two views:

  --chip   every violation mapped into top-level coordinates.  The report
           gives coordinates in each cell's own frame, so each marker is
           drawn at every placement of that cell -- which is what a
           violation inside a reused cell actually means.
  --ours   only the ones in slot_11, drawn over our own metal.

usage: python3 render_drc.py <lyrdb> <chip.gds.gz> <out.png> [--chip|--ours]
"""
import collections
import re
import sys
import xml.etree.ElementTree as ET

import klayout.db as kdb
from PIL import Image, ImageDraw, ImageFont

LYRDB, GDS, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
OURS = "--ours" in sys.argv

root = ET.parse(LYRDB).getroot()
viol = collections.defaultdict(list)          # base cell name -> [(rule, [(x,y)...])]
for it in root.find("items"):
    rule = it.find("category").text.strip("'")
    cell = (it.find("cell").text or "").strip()
    base = cell.split(":")[0]
    pts = []
    for v in it.find("values"):
        for m in re.finditer(r"\(([-0-9.]+),([-0-9.]+)", v.text or ""):
            pts.append((float(m.group(1)), float(m.group(2))))
    if pts:
        viol[base].append((rule, pts))
print("cells with violations: %d" % len(viol))

ly = kdb.Layout(); ly.read(GDS)
dbu = ly.dbu
top = ly.top_cells()[0]


def transforms_to_top(cell_name):
    """Every transform placing cell_name inside the top cell."""
    c = ly.cell(cell_name)
    if c is None:
        return []
    if c.cell_index() == top.cell_index():
        return [kdb.Trans()]
    out = []
    seen = set()
    stack = [(c.cell_index(), kdb.Trans())]
    while stack:
        ci, tr = stack.pop()
        if (ci, str(tr)) in seen or len(out) > 400:
            continue
        seen.add((ci, str(tr)))
        for pi in ly.cell(ci).each_parent_inst():
            t2 = pi.inst().trans * tr
            p = pi.parent_cell_index()
            if p == top.cell_index():
                out.append(t2)
            else:
                stack.append((p, t2))
    return out


RULECOL = {"PP.2": (255, 90, 90), "DCF.1a": (120, 140, 255), "V2.2a": (255, 170, 60),
           "V2.1": (255, 210, 60), "DV.8": (255, 110, 200), "DV.2": (200, 110, 255),
           "PL.9": (120, 255, 170), "NP.2": (90, 220, 255), "MSLOT3.1": (255, 60, 60)}

marks = []                                    # (rule, x, y) in top coords
for base, lst in viol.items():
    trs = transforms_to_top(base)
    if not trs:
        continue
    for rule, pts in lst:
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        for tr in trs:
            p = tr.trans(kdb.Point(int(cx / dbu), int(cy / dbu)))
            marks.append((rule, p.x * dbu, p.y * dbu))
print("markers placed: %d" % len(marks))

ANCHOR = (318.96, 3875.65)
if OURS:
    XLO, YLO, XHI, YHI = 40.0, -260.0, 420.0, 400.0
    # slot_11 is the top cell of the file loaded here, so the report's
    # coordinates are already in its frame -- no anchor to subtract.
    marks = [(r, x, y) for r, x, y in marks if r == "MSLOT3.1"]
    cell, off = ly.cell("slot_11"), (0.0, 0.0)
else:
    b = top.dbbox()
    XLO, YLO, XHI, YHI = b.left, b.bottom, b.right, b.top
    cell, off = top, (0.0, 0.0)

W_PX, BARH, PAD = 1500, 150, 30
sx = (W_PX - 2 * PAD) / (XHI - XLO)
H = int((YHI - YLO) * sx) + 2 * PAD + BARH
img = Image.new("RGB", (W_PX, H), (10, 11, 15))
dr = ImageDraw.Draw(img, "RGBA")
xf = lambda x, y: (PAD + (x - XLO) * sx, BARH + PAD + (YHI - y) * sx)

U = lambda v: int(round(v / dbu))
clip = kdb.Region(kdb.Box(U(XLO), U(YLO), U(XHI), U(YHI)))
for num, col in ((34, (46, 54, 74)), (36, (48, 70, 82)), (42, (74, 76, 92)),
                 (46, (78, 60, 52)), (81, (92, 52, 64))):
    li = ly.find_layer(num, 0)
    if li is None:
        continue
    r = kdb.Region(cell.begin_shapes_rec(li)) & clip
    r.merge()
    for p in r.each():
        pts = [xf(v.x * dbu, v.y * dbu) for v in p.to_simple_polygon().each_point()]
        if len(pts) >= 3:
            dr.polygon(pts, fill=col + (255,))

if not OURS:
    bb = (377.0, 3634.35, 1647.7, 4745.005)
    a, b2 = xf(bb[0], bb[3]), xf(bb[2], bb[1])
    dr.rectangle([a[0], a[1], b2[0], b2[1]], outline=(120, 255, 170, 255), width=3)
    dr.text((a[0] + 8, a[1] - 24), "slot_11", fill=(120, 255, 170, 255))

rad = 9 if OURS else 4
for rule, x, y in marks:
    p = xf(x, y)
    col = RULECOL.get(rule, (255, 255, 255))
    dr.ellipse([p[0] - rad, p[1] - rad, p[0] + rad, p[1] + rad],
               outline=col + (255,), width=3 if OURS else 2)

try:
    f1 = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 23)
    f2 = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15)
except Exception:
    f1 = f2 = ImageFont.load_default()
title = ("MSLOT3.1 -- the only DRC violations that are ours (3, all in slot_11)"
         if OURS else "gf180mcu_ocd_chipalooza pre-fill DRC: 1193 violations")
dr.text((PAD, 12), title, font=f1, fill=(245, 245, 245))
if OURS:
    dr.text((PAD, 46), "metal3 wider than 30 um without slotting;  these three straps are "
                       "30.70 um wide", font=f2, fill=(200, 200, 200))
    dr.text((PAD, 68), "(65,-241.30)-(95.70,-130.13)   (65,-120.17)-(95.70,38.73)   "
                       "(65,50.97)-(96.00,358.70)", font=f2, fill=(200, 200, 200))
else:
    dr.text((PAD, 46), "1190 of 1193 are in the harness's own padframe and I/O cells;  "
                       "3 are ours (MSLOT3.1, in slot_11)", font=f2, fill=(200, 200, 200))
    x = PAD
    cnt = collections.Counter(r for r, _, _ in marks)
    for rule in sorted(cnt, key=lambda r: -cnt[r]):
        col = RULECOL.get(rule, (255, 255, 255))
        dr.ellipse([x, 76, x + 14, 90], outline=col + (255,), width=3)
        lbl = "%s (%d)" % (rule, cnt[rule])
        dr.text((x + 20, 74), lbl, font=f2, fill=(205, 205, 205))
        x += 20 + int(dr.textlength(lbl, font=f2)) + 22
img.save(OUT)
print("wrote %s %s" % (OUT, img.size))
