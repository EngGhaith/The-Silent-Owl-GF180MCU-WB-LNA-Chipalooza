"""List a layout's top cells.

The fill scripts leave their `*_fill_cell` prototypes unplaced, so the file
comes back with several top cells.  Anything that does `top_cells()[0]` --
including this project's own inventory script -- then measures a 4um2 stub
instead of the design, and a DRC deck that picks a top cell for itself can
pass a run that never looked at the layout.

usage: python3 tops.py <gds> [<gds>...]
"""
import sys

import klayout.db as kdb

for f in sys.argv[1:]:
    ly = kdb.Layout(); ly.read(f)
    tops = ly.top_cells()
    print("%-30s %d top cell(s), %d cells total" % (f.split("/")[-1], len(tops), ly.cells()))
    for c in tops:
        bb = c.dbbox()
        print("   %-24s %10.1f um2   %d instances inside"
              % (c.name, bb.width() * bb.height(), c.child_instances()))
