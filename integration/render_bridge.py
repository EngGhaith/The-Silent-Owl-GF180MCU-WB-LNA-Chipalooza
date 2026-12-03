"""Draw the one shape that shorts vbias_cs to vdd, at two zoom levels.

The bridge is a 5 x 2 um M3 patch at (90,595)-(95,597) with 21 via2 under
it:  removing the patch and those vias restores seven separate nets.

usage: python3 render_bridge.py <slot_11_edited.gds> <out.png> [--wide]
"""
import sys

import klayout.db as kdb
from PIL import Image, ImageDraw, ImageFont

GDS, OUT = sys.argv[1], sys.argv[2]
WIDE = "--wide" in sys.argv

PATCH = (90.0, 595.0, 95.0, 597.0)
VIEW = (-20.0, 420.0, 280.0, 680.0) if WIDE else (78.0, 584.0, 108.0, 610.0)

ly = kdb.Layout(); ly.read(GDS)
dbu = ly.dbu
U = lambda v: int(round(v / dbu))
top = ly.cell("slot_11")


def reg(n, dt=0):
    li = ly.find_layer(n, dt)
    r = kdb.Region(top.begin_shapes_rec(li)) if li is not None else kdb.Region()
    r.merge()
    return r


XLO, YLO, XHI, YHI = VIEW
clip = kdb.Region(kdb.Box(U(XLO), U(YLO), U(XHI), U(YHI)))
L = [("M1", reg(34), (48, 60, 92)), ("M2", reg(36), (60, 110, 130)),
     ("M4", reg(46), (92, 70, 58)), ("M5", reg(81), (110, 60, 78)),
     ("M3", reg(42), (90, 96, 118))]
V2 = reg(38)
patch = kdb.Region(kdb.Box(U(PATCH[0]), U(PATCH[1]), U(PATCH[2]), U(PATCH[3])))
bridge = reg(42).interacting(patch) & patch
v2b = V2.interacting(patch)

W_PX, BARH, PAD = 1500, 140, 30
sx = (W_PX - 2 * PAD) / (XHI - XLO)
H = int((YHI - YLO) * sx) + 2 * PAD + BARH
img = Image.new("RGB", (W_PX, H), (10, 11, 15))
dr = ImageDraw.Draw(img, "RGBA")
xf = lambda x, y: (PAD + (x - XLO) * sx, BARH + PAD + (YHI - y) * sx)


def paint(r, col):
    for p in (r & clip).each():
        pts = [xf(v.x * dbu, v.y * dbu) for v in p.to_simple_polygon().each_point()]
        if len(pts) >= 3:
            dr.polygon(pts, fill=col)


for nm, r, col in L:
    paint(r, col + (255,))
paint(v2b, (255, 190, 60, 255))
paint(patch, (255, 60, 60, 190))
a, b = xf(PATCH[0], PATCH[3]), xf(PATCH[2], PATCH[1])
dr.rectangle([a[0] - 3, a[1] - 3, b[0] + 3, b[1] + 3], outline=(255, 255, 255, 255), width=3)

try:
    f1 = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 23)
    f2 = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15)
except Exception:
    f1 = f2 = ImageFont.load_default()
dr.text((PAD, 12), "The vbias_cs -> vdd short in slot_11", font=f1, fill=(245, 245, 245))
dr.text((PAD, 46), "M3 patch (90.000, 595.000) - (95.000, 597.000)  =  5 x 2 um, 10 um2, "
                   "with 21 via2 down to M2", font=f2, fill=(200, 200, 200))
dr.text((PAD, 68), "removing the patch and those vias restores 7 separate nets "
                   "(verified by re-extraction)", font=f2, fill=(160, 200, 160))
leg = [((255, 60, 60), "the bridging M3 patch"), ((255, 190, 60), "its via2"),
       ((90, 96, 118), "M3"), ((60, 110, 130), "M2"), ((48, 60, 92), "M1"),
       ((92, 70, 58), "M4"), ((110, 60, 78), "M5")]
x = PAD
for col, lbl in leg:
    dr.rectangle([x, 96, x + 16, 112], fill=col + (255,))
    dr.text((x + 22, 95), lbl, font=f2, fill=(205, 205, 205))
    x += 22 + int(dr.textlength(lbl, font=f2)) + 20
img.save(OUT)
print("wrote %s %s  (view %.1f,%.1f - %.1f,%.1f)" % (OUT, img.size, XLO, YLO, XHI, YHI))
