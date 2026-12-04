"""Rename a layout's top cell.

lvs/make_dummy_fill.py is the project's nominal fill engine and it hardwires
`ly.cell("lna_core_parts")`.  Renaming the slot's top cell around a run is
the way to use it on slot_11 without editing it -- the script is shared with
the Chipathon branch and is not ours to change here.

usage: python3 rename_top.py <in.gds> <out.gds> <from> <to>
"""
import sys

import klayout.db as kdb

SRC, DST, OLD, NEW = sys.argv[1:5]

ly = kdb.Layout(); ly.read(SRC)
c = ly.cell(OLD)
if c is None:
    raise SystemExit("no cell named %s in %s" % (OLD, SRC))
if ly.cell(NEW) is not None:
    raise SystemExit("%s already exists in %s" % (NEW, SRC))
c.name = NEW

opt = kdb.SaveLayoutOptions()
opt.write_context_info = False
opt.gds2_max_vertex_count = 8000
ly.write(DST, opt)
print("%s: %s -> %s, wrote %s" % (SRC.split("/")[-1], OLD, NEW, DST))
