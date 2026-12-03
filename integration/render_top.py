"""Render the assembled chipalooza top level, with our slot outlined.

Reads the GDS that scripts/run_gen_prefill_gds.sh produces
(gds/gf180mcu_ocd_chipalooza.gds.gz) and draws the metal layers, with the
slot 11 placement boxed so it is obvious where we are.

usage: python3 render_top.py <top.gds.gz> <out.png>
          [--xlo F --xhi F --ylo F --yhi F] [--title S] [--px N]
"""
import sys

import klayout.db as kdb
from PIL import Image, ImageDraw, ImageFont

GDS, OUT = sys.argv[1], sys.argv[2]
args = sys.argv[3:]

# slot_11 cell origin in top-level coordinates, from get_project_gds.sh
ANCHOR = (375.76, 3820.65)
BLOCK = (85.000, -241.300, 1165.000, 867.700)      # slot coordinates
blk = (BLOCK[0] + ANCHOR[0], BLOCK[1] + ANCHOR[1],
       BLOCK[2] + ANCHOR[0], BLOCK[3] + ANCHOR[1])

TITLE = "gf180mcu_ocd_chipalooza with slot_11 placed"
W_PX = 1700
VIEW = None
i = 0
while i < len(args):
    if args[i] == "--title": TITLE = args[i + 1]; i += 2
    elif args[i] == "--px": W_PX = int(args[i + 1]); i += 2
    elif args[i] in ("--xlo", "--xhi", "--ylo", "--yhi"):
        VIEW = VIEW or {}
        VIEW[args[i][2:]] = float(args[i + 1]); i += 2
    else: raise SystemExit("unknown argument " + args[i])

ly = kdb.Layout(); ly.read(GDS)
dbu = ly.dbu
tops = ly.top_cells()
print("top cells:", [c.name for c in tops])
top = tops[0]
BB = top.dbbox()
print("bbox (%.2f,%.2f)-(%.2f,%.2f)  %.2f x %.2f"
      % (BB.left, BB.bottom, BB.right, BB.top, BB.width(), BB.height()))

if VIEW:
    XLO = VIEW.get("xlo", BB.left); XHI = VIEW.get("xhi", BB.right)
    YLO = VIEW.get("ylo", BB.bottom); YHI = VIEW.get("yhi", BB.top)
else:
    XLO, XHI, YLO, YHI = BB.left, BB.right, BB.bottom, BB.top

# back to front: lower metals first, top metal last but translucent
LAYERS = [((22, 0), (40, 60, 40), 255), ((30, 0), (70, 55, 40), 255),
          ((34, 0), (60, 76, 108), 255), ((36, 0), (58, 90, 108), 255),
          ((42, 0), (108, 92, 60), 255), ((46, 0), (104, 74, 60), 255),
          ((81, 0), (150, 86, 100), 210)]

clip = kdb.Region(kdb.Box(int(XLO / dbu), int(YLO / dbu),
                          int(XHI / dbu), int(YHI / dbu)))
regs = []
for (num, dt), col, alpha in LAYERS:
    li = ly.find_layer(num, dt)
    if li is None:
        regs.append((kdb.Region(), col, alpha)); continue
    r = kdb.Region(top.begin_shapes_rec(li))
    r.merge()
    r &= clip
    print("  %d/%d: %d polygons" % (num, dt, r.count()))
    regs.append((r, col, alpha))

BARH, PAD = 150, 30
sx = (W_PX - 2 * PAD) / (XHI - XLO)
H = int((YHI - YLO) * sx) + 2 * PAD + BARH
img = Image.new("RGB", (W_PX, H), (10, 11, 15))
dr = ImageDraw.Draw(img, "RGBA")
xf = lambda x, y: (PAD + (x - XLO) * sx, BARH + PAD + (YHI - y) * sx)

for r, col, alpha in regs:
    for p in r.each():
        pts = [xf(v.x * dbu, v.y * dbu) for v in p.to_simple_polygon().each_point()]
        if len(pts) >= 3:
            dr.polygon(pts, fill=col + (alpha,))

a, b = xf(blk[0], blk[3]), xf(blk[2], blk[1])
dr.rectangle([a[0], a[1], b[0], b[1]], outline=(120, 255, 170, 255), width=4)

try:
    f1 = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 24)
    f2 = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15)
except Exception:
    f1 = f2 = ImageFont.load_default()
dr.text((a[0] + 8, a[1] - 26), "slot_11", font=f1, fill=(120, 255, 170, 255))
dr.text((PAD, 12), TITLE, font=f1, fill=(240, 240, 240))
dr.text((PAD, 48), "die %.0f x %.0f um   |   slot_11 at (%.2f,%.2f)-(%.2f,%.2f)"
        % (BB.width(), BB.height(), blk[0], blk[1], blk[2], blk[3]),
        font=f2, fill=(185, 185, 185))
x = PAD
for ((num, dt), col, _), nm in zip(LAYERS, ["COMP", "POLY", "M1", "M2", "M3", "M4", "M5"]):
    dr.rectangle([x, 78, x + 16, 94], fill=col + (255,))
    dr.text((x + 22, 77), nm, font=f2, fill=(205, 205, 205))
    x += 22 + int(dr.textlength(nm, font=f2)) + 24
dr.rectangle([x, 78, x + 16, 94], outline=(120, 255, 170, 255), width=3)
dr.text((x + 22, 77), "our block", font=f2, fill=(120, 255, 170))
img.save(OUT)
print("wrote %s %s" % (OUT, img.size))
