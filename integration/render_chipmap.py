"""Where slot 11 sits on the chipalooza die, and what our block covers.

A map, not a layout view: the die, the padframe ring, the chipalooza frame,
all eighteen slots, and our block drawn over slots 10/11/12.

usage: python3 render_chipmap.py <slot_11.gds> <out.png>
"""
import sys

import klayout.db as kdb
from PIL import Image, ImageDraw, ImageFont

GDS, OUT = sys.argv[1], sys.argv[2]

# top level (gf180mcu_ocd_chipalooza) coordinates, microns
CHIP = (0.0, 0.0, 3932.0, 5122.0)
FRAME = (375.76, 375.765, 3556.24, 4746.245)
OFF = (26.0, 26.0)                       # frame -> top level
SLOTW, SLOTH = 1274.25, 412.71
COLX = {"right": 451194 / 200.0, "left": 69952 / 200.0}   # from chipalooza_frame.mag
Y0 = 180730 / 200.0
PITCH = 82600 / 200.0

slots = {}
for i in range(1, 10):                   # slots 1..9 go up the right column
    slots[i] = (COLX["right"] + OFF[0], Y0 + (i - 1) * PITCH + OFF[1])
for k, i in enumerate(range(10, 19)):    # slots 10..18 go DOWN the left column
    slots[i] = (COLX["left"] + OFF[0], Y0 + (8 - k) * PITCH + OFF[1])

ly = kdb.Layout(); ly.read(GDS)
top = ly.cell("slot_11")
BB = top.dbbox()
ax, ay = slots[11]                       # our cell origin lands here
blk = (BB.left + ax, BB.bottom + ay, BB.right + ax, BB.top + ay)

W_PX, BARH, PAD = 1000, 150, 30
sx = (W_PX - 2 * PAD) / CHIP[2]
H = int(CHIP[3] * sx) + 2 * PAD + BARH
img = Image.new("RGB", (W_PX, H), (10, 11, 15))
dr = ImageDraw.Draw(img, "RGBA")
xf = lambda x, y: (PAD + x * sx, BARH + PAD + (CHIP[3] - y) * sx)
def box(r, **kw):
    a, b = xf(r[0], r[3]), xf(r[2], r[1])
    dr.rectangle([a[0], a[1], b[0], b[1]], **kw)

try:
    f1 = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
    f2 = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14)
    f3 = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 13)
except Exception:
    f1 = f2 = f3 = ImageFont.load_default()

box(CHIP, fill=(20, 21, 27, 255), outline=(200, 200, 200, 255), width=2)
box(FRAME, fill=(15, 18, 24, 255), outline=(255, 220, 120, 200), width=2)

OURS = (10, 11, 12)
for i, (x, y) in sorted(slots.items()):
    r = (x, y, x + SLOTW, y + SLOTH)
    mine = i in OURS
    box(r, fill=((38, 30, 46, 255) if mine else (24, 30, 38, 255)),
        outline=((150, 110, 190, 255) if mine else (70, 92, 120, 255)), width=1)
    p = xf(x + 8, y + SLOTH - 10)
    dr.text(p, "slot %d" % i, font=f3,
            fill=(205, 165, 245, 255) if mine else (110, 140, 175, 255))

box(blk, fill=(120, 60, 70, 170), outline=(255, 255, 255, 255), width=2)
p = xf(blk[0] + 14, blk[3] - 40)
dr.text(p, "slot_11.gds", font=f1, fill=(255, 255, 255, 255))
dr.text((p[0], p[1] + 26), "1080 x 1109 um", font=f2, fill=(230, 210, 215, 255))

dr.text((PAD, 12), "The Silent Owl LNA on the gf180mcu_ocd_chipalooza die", font=f1,
        fill=(240, 240, 240))
dr.text((PAD, 44), "die %.0f x %.0f um   |   our block covers slot 10 and slot 11 in full, "
                   "reaches 41.99 um above slot 10, and takes the top 241.01 um of slot 12"
                   % (CHIP[2], CHIP[3]), font=f2, fill=(180, 180, 180))
dr.text((PAD, 66), "slot 10 is the top-left slot;  after the flip + 90 deg rotation "
                   "rf_out_pad faces the left chip edge and rf_in_pad the top edge.",
        font=f2, fill=(180, 180, 180))
dr.text((PAD, 96), "yellow = chipalooza_frame outline    purple = slots assigned to us "
                   "(10, 11) plus the shared slot 12", font=f2, fill=(150, 150, 150))
img.save(OUT)
print("wrote %s %s" % (OUT, img.size))
print("block in top-level coordinates: (%.2f,%.2f)-(%.2f,%.2f)" % blk)
