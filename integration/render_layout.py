"""Render the drawn layers of a cell -- the layout itself, no markers.

render_markers.py shows where fill may not go; render_top.py draws a chip
with our slot boxed inside it.  This one just draws the block: COMP, poly2
and the five metals, back to front, with the top metal translucent so the
routing underneath stays visible.

metal5 here is an almost solid supply plane over the whole block, so with it
drawn nothing below it is visible.  --skip metal5 gives the view that shows
the coils, the devices and the routing.

usage: python3 render_layout.py <gds> <topcell> <out.png> [--px N]
                                [--window X0 Y0 X1 Y1] [--title S]
                                [--skip name,name] [--alpha NAME=N] [--grid UM]
"""
import sys

import klayout.db as kdb
from PIL import Image, ImageDraw, ImageFont

GDS, TOP, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
W_PX, WIN, TITLE = 1600, None, None
SKIP, ALPHA, GRID = set(), {}, 0.0
if "--skip" in sys.argv:
    SKIP = set(sys.argv[sys.argv.index("--skip") + 1].split(","))
if "--grid" in sys.argv:
    GRID = float(sys.argv[sys.argv.index("--grid") + 1])
if "--alpha" in sys.argv:
    k, v = sys.argv[sys.argv.index("--alpha") + 1].split("=")
    ALPHA[k] = int(v)
if "--px" in sys.argv:
    W_PX = int(sys.argv[sys.argv.index("--px") + 1])
if "--title" in sys.argv:
    TITLE = sys.argv[sys.argv.index("--title") + 1]
if "--window" in sys.argv:
    i = sys.argv.index("--window")
    WIN = [float(v) for v in sys.argv[i + 1:i + 5]]

ly = kdb.Layout(); ly.read(GDS)
dbu = ly.dbu
top = ly.cell(TOP)
bb = kdb.DBox(*WIN) if WIN else top.dbbox()
U = lambda v: int(round(v / dbu))
clip = kdb.Region(kdb.Box(U(bb.left), U(bb.bottom), U(bb.right), U(bb.top)))

LAY = [((22, 0), (52, 96, 64), 255, "COMP"),
       ((30, 0), (120, 96, 52), 255, "poly2"),
       ((34, 0), (60, 80, 120), 255, "metal1"),
       ((36, 0), (58, 104, 124), 255, "metal2"),
       ((42, 0), (126, 108, 62), 255, "metal3"),
       ((46, 0), (134, 84, 62), 255, "metal4"),
       ((75, 0), (230, 210, 120), 255, "MIM top"),
       ((81, 0), (176, 96, 116), 205, "metal5")]

BARH, PAD = 108, 24
sx = (W_PX - 2 * PAD) / bb.width()
H = int(bb.height() * sx) + 2 * PAD + BARH + (22 if "--grid" in sys.argv else 0)
img = Image.new("RGB", (W_PX, H), (9, 10, 14))
dr = ImageDraw.Draw(img, "RGBA")
xf = lambda x, y: (PAD + (x - bb.left) * sx, BARH + PAD + (bb.top - y) * sx)

shown = []
for (n, d), col, alpha, name in LAY:
    if name in SKIP:
        continue
    alpha = ALPHA.get(name, alpha)
    li = ly.find_layer(n, d)
    if li is None:
        continue
    r = kdb.Region(top.begin_shapes_rec(li)); r.merge(); r &= clip
    if r.is_empty():
        continue
    shown.append((col, name, r.area() * dbu * dbu))
    for p in r.each():
        pts = [xf(v.x * dbu, v.y * dbu) for v in p.to_simple_polygon().each_point()]
        if len(pts) >= 3:
            dr.polygon(pts, fill=col + (alpha,))

try:
    f1 = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 24)
    f2 = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15)
except Exception:
    f1 = f2 = ImageFont.load_default()
dr.text((PAD, 10), TITLE or ("Layout -- %s" % TOP), font=f1, fill=(245, 245, 245))
dr.text((PAD, 44), "%.3f x %.3f mm   (%.2f,%.2f) - (%.2f,%.2f) um"
        % (bb.width() / 1000, bb.height() / 1000,
           bb.left, bb.bottom, bb.right, bb.top), font=f2, fill=(185, 185, 185))
x = PAD
for col, name, a in shown:
    dr.rectangle([x, 72, x + 15, 86], fill=col + (255,))
    dr.text((x + 21, 70), name, font=f2, fill=(205, 205, 205))
    x += 21 + int(dr.textlength(name, font=f2)) + 22
if GRID:
    # vertical rulers every GRID um, labelled in layout x -- so a feature in
    # the picture can be read off in microns without counting pixels
    y0, y1 = BARH + PAD, H - PAD
    start = GRID * (int(bb.left / GRID) + (1 if bb.left > 0 else 0))
    x = start
    while x <= bb.right:
        px = xf(x, bb.top)[0]
        dr.line([px, y0, px, y1], fill=(255, 255, 255, 70), width=1)
        lbl = "%g" % x
        w = dr.textlength(lbl, font=f2)
        dr.rectangle([px - w / 2 - 3, y0 - 19, px + w / 2 + 3, y0 - 3], fill=(9, 10, 14, 220))
        dr.text((px - w / 2, y0 - 19), lbl, font=f2, fill=(235, 235, 235))
        x += GRID
    dr.text((PAD, H - PAD + 4), "x grid every %g um" % GRID, font=f2, fill=(150, 150, 150))

img.save(OUT)
print("wrote %s %s" % (OUT, img.size))
