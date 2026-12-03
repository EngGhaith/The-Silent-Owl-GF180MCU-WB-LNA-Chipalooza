"""Draw where vbias_cs is shorted to vdd in slot_11.

The chain is  vbias_cs M3 strap -> via3 -> M4 -> via4 -> M5 vdd plane,
so the picture shows the strap, the via stacks that bridge it upwards, and
the M5 plane they land on.

usage: python3 render_short.py <slot_11.gds> <out.png> [--zoom]
"""
import sys

import klayout.db as kdb
from PIL import Image, ImageDraw, ImageFont

GDS, OUT = sys.argv[1], sys.argv[2]
ZOOM = "--zoom" in sys.argv

ly = kdb.Layout(); ly.read(GDS)
dbu = ly.dbu
U = lambda v: int(round(v / dbu))
top = ly.cell("slot_11")


def reg(n):
    li = ly.find_layer(n, 0)
    r = kdb.Region(top.begin_shapes_rec(li)) if li is not None else kdb.Region()
    r.merge()
    return r


M3, M4, M5 = reg(42), reg(46), reg(81)
V3, V4 = reg(40), reg(41)

strap = M3.interacting(kdb.Region(kdb.Box(U(96), U(595), U(99), U(598))))
v3 = V3.interacting(strap)
m4 = M4.interacting(v3)
v4 = V4.interacting(m4)
m5 = M5.interacting(v4)
foot = v4.bbox()
print("strap %.0f um2   via3 %d   via4 %d   M5 %.0f um2"
      % (strap.area() * dbu * dbu, v3.count(), v4.count(), m5.area() * dbu * dbu))

BB = top.dbbox()
if ZOOM:
    XLO, XHI = foot.left * dbu - 25, foot.right * dbu + 25
    YLO, YHI = foot.bottom * dbu - 25, foot.top * dbu + 25
else:
    XLO, XHI, YLO, YHI = BB.left, BB.right, BB.bottom, BB.top

W_PX, BARH, PAD = 1500, 150, 30
sx = (W_PX - 2 * PAD) / (XHI - XLO)
H = int((YHI - YLO) * sx) + 2 * PAD + BARH
img = Image.new("RGB", (W_PX, H), (10, 11, 15))
dr = ImageDraw.Draw(img, "RGBA")
xf = lambda x, y: (PAD + (x - XLO) * sx, BARH + PAD + (YHI - y) * sx)


def paint(r, col, outline=False):
    for p in r.each():
        pts = [xf(v.x * dbu, v.y * dbu) for v in p.to_simple_polygon().each_point()]
        if len(pts) < 3:
            continue
        if outline:
            dr.line(pts + [pts[0]], fill=col, width=2)
        else:
            dr.polygon(pts, fill=col)


clip = kdb.Region(kdb.Box(U(XLO), U(YLO), U(XHI), U(YHI)))
paint((M3 & clip), (58, 62, 78, 255))                 # context: all M3
paint((m5 & clip), (120, 60, 150, 170))               # the vdd M5 plane reached
paint((m4 & clip), (90, 120, 90, 220))                # the M4 islands in between
paint((strap & clip), (70, 170, 230, 255))            # the vbias_cs strap
paint((v3 & clip), (255, 190, 60, 255))               # bridging via3
paint((v4 & clip), (255, 70, 70, 255))                # bridging via4

a, b = xf(foot.left * dbu, foot.top * dbu), xf(foot.right * dbu, foot.bottom * dbu)
dr.rectangle([a[0], a[1], b[0], b[1]], outline=(255, 255, 255, 255), width=3)

try:
    f1 = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 23)
    f2 = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15)
except Exception:
    f1 = f2 = ImageFont.load_default()
dr.text((PAD, 12), "vbias_cs shorted to vdd in slot_11", font=f1, fill=(245, 245, 245))
dr.text((PAD, 46),
        "chain:  vbias_cs M3 strap -> %d via3 -> M4 islands -> %d via4 -> M5 vdd plane"
        % (v3.count(), v4.count()), font=f2, fill=(190, 190, 190))
dr.text((PAD, 68),
        "bridging via footprint  (%.2f, %.2f) - (%.2f, %.2f)   in slot_11 cell coordinates"
        % (foot.left * dbu, foot.bottom * dbu, foot.right * dbu, foot.top * dbu),
        font=f2, fill=(190, 190, 190))
leg = [((70, 170, 230), "vbias_cs M3 strap"), ((255, 190, 60), "via3 (M3->M4)"),
       ((255, 70, 70), "via4 (M4->M5)  <- the bridge"), ((90, 120, 90), "M4 islands"),
       ((120, 60, 150), "M5 vdd plane"), ((58, 62, 78), "other M3")]
x = PAD
for col, lbl in leg:
    dr.rectangle([x, 100, x + 16, 116], fill=col + (255,))
    dr.text((x + 22, 99), lbl, font=f2, fill=(205, 205, 205))
    x += 22 + int(dr.textlength(lbl, font=f2)) + 22
img.save(OUT)
print("wrote %s %s" % (OUT, img.size))
