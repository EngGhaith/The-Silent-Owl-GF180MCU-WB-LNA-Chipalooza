"""Draw the fill-keep-out markers over the layout.

Shows what each marker protects: IND_MK and RES_MK keep COMP and Poly2 fill
out, OTP_MK keeps metal fill out.  The dummy fill itself is drawn underneath
so the correspondence is visible -- fill stops where the markers start.

A transistor plus its guard ring is about 37 x 95 um in a 1270 um block, so
at full scale the device markers are a couple of pixels.  --window zooms in.

usage: python3 render_markers.py <gds> <topcell> <out.png> [--px N]
                                 [--window X0 Y0 X1 Y1]
"""
import sys

import klayout.db as kdb
from PIL import Image, ImageDraw, ImageFont

GDS, TOP, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
W_PX = 1500
WIN = None
if "--px" in sys.argv:
    W_PX = int(sys.argv[sys.argv.index("--px") + 1])
if "--window" in sys.argv:
    i = sys.argv.index("--window")
    WIN = [float(v) for v in sys.argv[i + 1:i + 5]]

ly = kdb.Layout(); ly.read(GDS)
dbu = ly.dbu
top = ly.cell(TOP)
bb = top.dbbox()
if WIN:
    bb = kdb.DBox(WIN[0], WIN[1], WIN[2], WIN[3])
A = bb.width() * bb.height()


CLIP = None
if WIN:
    U = lambda v: int(round(v / dbu))
    CLIP = kdb.Region(kdb.Box(U(WIN[0]), U(WIN[1]), U(WIN[2]), U(WIN[3])))


def R(n, d):
    li = ly.find_layer(n, d)
    r = kdb.Region(top.begin_shapes_rec(li)) if li is not None else kdb.Region()
    r.merge()
    # Clip to the window, or every area and percentage in the caption stays
    # block-wide while the denominator is the window -- which read as
    # "COMP dummy 3532.6%".
    if CLIP is not None:
        r &= CLIP
    return r


BARH, PAD = 150, 30
sx = (W_PX - 2 * PAD) / bb.width()
H = int(bb.height() * sx) + 2 * PAD + BARH
img = Image.new("RGB", (W_PX, H), (10, 11, 15))
dr = ImageDraw.Draw(img, "RGBA")
xf = lambda x, y: (PAD + (x - bb.left) * sx, BARH + PAD + (bb.top - y) * sx)


def paint(r, col):
    for p in r.each():
        pts = [xf(v.x * dbu, v.y * dbu) for v in p.to_simple_polygon().each_point()]
        if len(pts) >= 3:
            dr.polygon(pts, fill=col)


LAY = [((34, 0), (44, 52, 70)), ((42, 0), (62, 58, 72)), ((81, 0), (78, 46, 56))]
for (n, d), c in LAY:
    paint(R(n, d), c + (255,))
paint(R(22, 4), (70, 130, 90, 255))        # COMP dummy
paint(R(30, 4), (150, 130, 60, 255))       # Poly2 dummy
for n in (34, 36, 42, 46, 81):             # metal dummies
    paint(R(n, 4), (210, 120, 200, 255))

MK = [((151, 5), (90, 200, 255), "IND_MK  (blocks COMP + Poly2 fill)"),
      ((110, 5), (255, 140, 60), "RES_MK  (blocks COMP + Poly2 fill)"),
      ((111, 5), (255, 90, 160), "NDMY    (blocks COMP + Poly2 fill)"),
      ((152, 5), (200, 120, 255), "PMNDMY  (blocks Poly2 + metal fill)"),
      ((173, 5), (120, 255, 170), "OTP_MK  (blocks metal fill)")]
present = []
for (n, d), col, lbl in MK:
    r = R(n, d)
    if r.is_empty():
        continue
    present.append((col, lbl, r.area() * dbu * dbu))
    for p in r.each():
        pts = [xf(v.x * dbu, v.y * dbu) for v in p.to_simple_polygon().each_point()]
        if len(pts) >= 3:
            dr.line(pts + [pts[0]], fill=col + (255,), width=3)

try:
    f1 = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 23)
    f2 = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15)
except Exception:
    f1 = f2 = ImageFont.load_default()
dr.text((PAD, 12), "Fill keep-out markers -- %s" % TOP, font=f1, fill=(245, 245, 245))
met = kdb.Region()
for n in (34, 36, 42, 46, 81):
    met += R(n, 4)
met.merge()
dr.text((PAD, 46), "%.3f x %.3f mm   COMP dummy %.1f%%   Poly2 dummy %.1f%%   metal dummy (any layer) %.1f%%"
        % (bb.width() / 1000, bb.height() / 1000,
           100 * R(22, 4).area() * dbu * dbu / A, 100 * R(30, 4).area() * dbu * dbu / A,
           100 * met.area() * dbu * dbu / A),
        font=f2, fill=(190, 190, 190))
y = 74
# fixed columns: a %-42s pad collides here because the font is proportional
for col, lbl, a in present:
    dr.rectangle([PAD, y, PAD + 16, y + 14], outline=col + (255,), width=3)
    dr.text((PAD + 24, y - 2), lbl, font=f2, fill=(205, 205, 205))
    dr.text((PAD + 300, y - 2), "%9.0f um2" % a, font=f2, fill=(205, 205, 205))
    dr.text((PAD + 400, y - 2), "%5.1f%%" % (100 * a / A), font=f2, fill=(205, 205, 205))
    y += 20
dr.rectangle([PAD + 480, 74, PAD + 496, 88], fill=(70, 130, 90, 255))
dr.text((PAD + 504, 72), "COMP dummy", font=f2, fill=(205, 205, 205))
dr.rectangle([PAD + 480, 94, PAD + 496, 108], fill=(150, 130, 60, 255))
dr.text((PAD + 504, 92), "Poly2 dummy", font=f2, fill=(205, 205, 205))
dr.rectangle([PAD + 480, 114, PAD + 496, 128], fill=(210, 120, 200, 255))
dr.text((PAD + 504, 112), "metal dummy", font=f2, fill=(205, 205, 205))
img.save(OUT)
print("wrote %s %s" % (OUT, img.size))
