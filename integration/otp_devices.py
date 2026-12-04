"""How much of the device field sits under OTP_MK, and which way the gates run.

Inside OTP_MK the deck swaps in otp_mk.rb, whose O.PL.ORT requires every
gate width to run along X.  A block whose devices are under the marker is
relying on that; a block whose devices are outside it is judged by the
normal rules and does not care.  This says which situation a file is in,
and -- when devices are under the marker -- counts the gates by orientation
so the O.PL.ORT outcome is predictable rather than discovered by a 20
minute DRC run.

usage: python3 otp_devices.py <gds> <topcell>
"""
import sys

import klayout.db as kdb

ly = kdb.Layout(); ly.read(sys.argv[1])
dbu = ly.dbu
top = ly.cell(sys.argv[2])
um2 = lambda r: r.area() * dbu * dbu


def R(n, d=0):
    li = ly.find_layer(n, d)
    if li is None:
        return kdb.Region()
    r = kdb.Region(top.begin_shapes_rec(li)); r.merge()
    return r


comp, poly, otp = R(22), R(30), R(173, 5)
gates = (comp & poly).merged()
dev = comp.interacting(poly)

print("%s   top %s" % (sys.argv[1], sys.argv[2]))
print("   OTP_MK            %10.0f um2" % um2(otp))
print("   gates (COMP&Poly) %10.1f um2 in %d regions" % (um2(gates), gates.count()))
print("   device COMP       %10.1f um2 in %d islands" % (um2(dev), dev.count()))
print("   device COMP under OTP_MK %7.3f um2" % um2(dev & otp))
print("   gates       under OTP_MK %7.3f um2" % um2(gates & otp))

wide = tall = 0
for p in gates.each():
    b = p.bbox()
    if b.width() > b.height():
        wide += 1
    elif b.height() > b.width():
        tall += 1
print("   gate shapes wider than tall: %d   taller than wide: %d" % (wide, tall))
if um2(gates & otp) == 0:
    print("   -> devices are outside OTP_MK; O.PL.ORT cannot fire")
elif tall == 0:
    print("   -> gate widths run along X; O.PL.ORT satisfied")
else:
    print("   -> %d gate shapes run the wrong way under OTP_MK; expect O.PL.ORT" % tall)
