"""Render slot_11.gds in its chipalooza harness surroundings.

Everything is drawn in slot coordinates: (0,0) is the lower-left corner of
the slot 11 wrapper, which is where scripts/get_project_gds.sh anchors the
cell origin.  Drawn on top of our block:

  * the slot 10 / 11 / 12 wrapper outlines and their pin metal
  * the chipalooza_frame geometry above slot 10 -- the power straps that
    set how far up we are allowed to go
  * the frame's own top boundary

usage: python3 render_slot.py <slot_11.gds> <chipalooza_top_dir> <out.png>
          [--ylo F --yhi F --xlo F --xhi F] [--title S]
"""
import collections
import sys

import klayout.db as kdb
from PIL import Image, ImageDraw, ImageFont

GDS, TOPDIR, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
args = sys.argv[4:]

# slot 11 wrapper lower-left, in chipalooza_frame coordinates
FX, FY = 349.76, 3794.65
MAGSCALE = 200.0                      # chipalooza_frame.mag internal units per micron

SLOTS = {10: (413.00, 825.71), 11: (0.0, 412.71), 12: (-413.00, -0.29)}
SLOT_X0, SLOT_X1 = 0.0, 1274.25
FRAME_TOP = 4720.245 - FY

VIEW = [-60.0, 1340.0, -440.0, 960.0]     # xlo xhi ylo yhi
TITLE = "slot_11.gds in the chipalooza harness"
i = 0
while i < len(args):
    if args[i] == "--xlo": VIEW[0] = float(args[i + 1]); i += 2
    elif args[i] == "--xhi": VIEW[1] = float(args[i + 1]); i += 2
    elif args[i] == "--ylo": VIEW[2] = float(args[i + 1]); i += 2
    elif args[i] == "--yhi": VIEW[3] = float(args[i + 1]); i += 2
    elif args[i] == "--title": TITLE = args[i + 1]; i += 2
    else: raise SystemExit("unknown argument " + args[i])
XLO, XHI, YLO, YHI = VIEW

# ---------------------------------------------------------------- our block
ly = kdb.Layout(); ly.read(GDS)
dbu = ly.dbu
top = ly.cell("slot_11")
BB = top.dbbox()

OURS = [((34, 0), (52, 66, 96)), ((36, 0), (50, 78, 94)), ((42, 0), (96, 82, 54)),
        ((46, 0), (92, 66, 54)), ((81, 0), (104, 58, 66))]
regs = {}
for (num, dt), _ in OURS:
    li = ly.find_layer(num, dt)
    r = kdb.Region() if li is None else kdb.Region(top.begin_shapes_rec(li))
    r.merge()
    regs[(num, dt)] = r
    print("  our %d/%d: %d polygons" % (num, dt, r.count()))

labels = []
for li in ly.layer_indexes():
    for s in top.begin_shapes_rec(li).each():
        if s.shape().is_text():
            t = s.shape().text.transformed(s.trans())
            labels.append((t.string, t.x * dbu, t.y * dbu))

# ------------------------------------------------------------ slot wrappers
WRAP = []            # (slot, layernum, box) in slot coordinates
WPIN = []            # (slot, name, x, y)
for n, (y0, _) in SLOTS.items():
    w = kdb.Layout(); w.read("%s/gds/slot%d_wrapper.gds" % (TOPDIR, n))
    c = w.top_cells()[0]
    for num in (34, 36, 42, 46, 81):
        li = w.find_layer(num, 0)
        if li is None:
            continue
        r = kdb.Region(c.begin_shapes_rec(li)); r.merge()
        for p in r.each():
            b = p.bbox()
            WRAP.append((n, num, (b.left * w.dbu, b.bottom * w.dbu + y0,
                                  b.right * w.dbu, b.top * w.dbu + y0)))
    for li in w.layer_indexes():
        for s in c.begin_shapes_rec(li).each():
            if s.shape().is_text():
                t = s.shape().text.transformed(s.trans())
                WPIN.append((n, t.string, t.x * w.dbu, t.y * w.dbu + y0))

# ------------------------------------------------- chipalooza_frame geometry
MAGLAY = {"metal1": 34, "metal2": 36, "metal3": 42, "metal4": 46, "metal5": 81,
          "via1": 35, "via2": 38, "via3": 40, "via4": 41}
FRAME = []
lay = None
for line in open("%s/magic/chipalooza_frame.mag" % TOPDIR, errors="replace"):
    if line.startswith("<< "):
        lay = line.strip()[3:-3].strip(); continue
    t = line.split()
    if not t or t[0] != "rect" or lay not in MAGLAY:
        continue
    a, b, c, d = (int(v) / MAGSCALE for v in t[1:5])
    x0, y0, x1, y1 = a - FX, b - FY, c - FX, d - FY
    if x1 > XLO and x0 < XHI and y1 > YLO and y0 < YHI:
        FRAME.append((MAGLAY[lay], (x0, y0, x1, y1)))
print("  frame rects in view: %d" % len(FRAME))

# ------------------------------------------------------------------- canvas
W_PX, BAR, PAD = 1700, 170, 40
sx = (W_PX - 2 * PAD) / (XHI - XLO)
H = int((YHI - YLO) * sx) + 2 * PAD + BAR
img = Image.new("RGB", (W_PX, H), (10, 11, 15))
dr = ImageDraw.Draw(img, "RGBA")
xf = lambda x, y: (PAD + (x - XLO) * sx, BAR + PAD + (YHI - y) * sx)
def rect(x0, y0, x1, y1, **kw):
    a, b = xf(x0, y1), xf(x1, y0)
    dr.rectangle([a[0], a[1], b[0], b[1]], **kw)

try:
    f1 = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 24)
    f2 = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15)
    f3 = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 17)
except Exception:
    f1 = f2 = f3 = ImageFont.load_default()

# slot bands
BAND = {10: (26, 30, 24), 11: (22, 28, 34), 12: (32, 26, 30)}
for n, (y0, y1) in SLOTS.items():
    rect(SLOT_X0, y0, SLOT_X1, y1, fill=BAND[n] + (255,))

# our metal
for (num, dt), col in OURS:
    for p in regs[(num, dt)].each():
        pts = [xf(v.x * dbu, v.y * dbu) for v in p.to_simple_polygon().each_point()]
        if len(pts) >= 3:
            dr.polygon(pts, fill=col + (255,))

# chipalooza_frame geometry (the thing we must not touch)
FCOL = {34: (120, 90, 160), 36: (120, 90, 160), 42: (150, 110, 190),
        46: (190, 120, 230), 81: (225, 140, 255), 35: (90, 70, 120),
        38: (90, 70, 120), 40: (90, 70, 120), 41: (140, 90, 180)}
for num, (x0, y0, x1, y1) in FRAME:
    rect(x0, y0, x1, y1, fill=FCOL[num] + (235,))

# wrapper pin metal
for n, num, (x0, y0, x1, y1) in WRAP:
    rect(x0, y0, x1, y1, fill=(80, 210, 200, 235))

# slot outlines
for n, (y0, y1) in SLOTS.items():
    rect(SLOT_X0, y0, SLOT_X1, y1, outline=(120, 190, 255, 255), width=2)
    p = xf(SLOT_X0, y1)
    dr.text((p[0] + 8, p[1] + 6), "slot %d" % n, font=f3, fill=(120, 190, 255, 255))

# frame top boundary
p = xf(XLO, FRAME_TOP); q = xf(XHI, FRAME_TOP)
dr.line([p[0], p[1], q[0], q[1]], fill=(255, 220, 120, 255), width=2)
dr.text((q[0] - 250, p[1] - 20), "chipalooza_frame top edge", font=f2, fill=(255, 220, 120))

# our block outline
rect(BB.left, BB.bottom, BB.right, BB.top, outline=(255, 255, 255, 255), width=3)

# the two RF pads
for name, col in (("rf_in_pad", (120, 255, 140)), ("rf_out_pad", (255, 200, 80))):
    for s, x, y in labels:
        if s != name:
            continue
        p = xf(x, y)
        dr.ellipse([p[0] - 7, p[1] - 7, p[0] + 7, p[1] + 7], fill=col + (255,))
        dr.text((p[0] + 12, p[1] - 9), name, font=f3, fill=col + (255,))

# wrapper pin names on the left edge (the dedicated analog pads)
for n, name, x, y in WPIN:
    if x > 20 or not name.startswith("s"):
        continue
    p = xf(x, y)
    dr.text((p[0] - 86, p[1] - 8), name, font=f2, fill=(80, 210, 200, 255))

# ------------------------------------------------------------------ caption
dr.text((PAD, 12), TITLE, font=f1, fill=(240, 240, 240))
dr.text((PAD, 46),
        "block %.0f x %.0f um at (%.2f, %.2f)-(%.2f, %.2f) in slot coordinates "
        "  |  origin (0,0) = slot 11 wrapper lower-left"
        % (BB.width(), BB.height(), BB.left, BB.bottom, BB.right, BB.top),
        font=f2, fill=(185, 185, 185))
leg = [((90, 110, 150), "our M1-M5"), ((225, 140, 255), "chipalooza_frame metal (do not touch)"),
       ((80, 210, 200), "slot wrapper pins"), ((120, 190, 255), "slot boundary")]
x = PAD
for col, lbl in leg:
    dr.rectangle([x, 76, x + 16, 92], fill=col + (255,))
    dr.text((x + 22, 75), lbl, font=f2, fill=(205, 205, 205))
    x += 22 + int(dr.textlength(lbl, font=f2)) + 28
dr.text((PAD, 104),
        "slot 10 = top-left slot of the chip.  Left edge of the slot carries the dedicated "
        "analog pads;  right edge carries power and the shared buses.", font=f2, fill=(150, 150, 150))
img.save(OUT)
print("wrote %s %s" % (OUT, img.size))
