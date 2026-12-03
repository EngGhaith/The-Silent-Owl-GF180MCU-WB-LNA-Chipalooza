# Chipalooza slot 11 integration

Deliverable: **`gds/slot_11.gds.gz`**, top cell **`slot_11`**.

The harness is
[RTimothyEdwards/gf180mcu_ocd_chipalooza](https://github.com/RTimothyEdwards/gf180mcu_ocd_chipalooza).
Its `config.txt` assigns us

```
slot_10:    Al Sabagh
slot_11:    Al Sabagh
slot_12:    (reserved)          <- shared;  we use the top 186 um
s11_source: https://github.com/EngGhaith/The-Silent-Owl-GF180MCU-WB-LNA-Chipalooza
```

Of the fourteen steps in the harness README, exactly one is ours: step 8,
`make projects-gds`, which looks for `slot_<N>.gds` (or `.gds.gz`) holding a
top cell of the same name, in `<repo>/final/gds/` or `<repo>/gds/`.
Everything else is run by the integrator.

## Why .gds.gz and not .gds

13.6 MB instead of 88 MB. `scripts/get_project_gds.sh` accepts either, and
**finding both in the same directory is an error, not a preference** -- so
the uncompressed working copy is in `.gitignore` and only the compressed
one is committed. Magic reads it through the same `gds readonly true` path
the harness uses; verified, it reports `box = 1.24 -186.3 1271.94 924.355`.

## How the harness places it

```tcl
getcell slot_11 child 0 0 parent 375.76 3820.65
```

`getcell` anchors the **cell origin**, not the bounding box, so (0,0) of
`slot_11` is the lower-left corner of the slot 11 wrapper. Everything below
is in those "slot coordinates".

| landmark | y |
|---|---|
| slot 12 bottom | -413.00 |
| slot 12 top | -0.29 |
| **slot 11** | **0.00 .. 412.71** |
| slot 10 bottom | 413.00 |
| slot 10 top | 825.71 |
| chipalooza_frame top edge | 925.595 |

Slot x range is 0.00 .. 1274.25.

### The rebase, and why it matters

The layout was routed inside the assembled chip, where the `slot_11`
instance had been moved to origin (318.96, 3875.65). **That transform is
not part of the deliverable** -- the harness always anchors at
(375.76, 3820.65), so without a rebase the whole block would land 56.80 um
right and 55.00 um low, and every pad connection with it.

`integration/rebase_slot11.py` shifts the contents by **(-56.80, +55.00)**.
Note the sign: the origin moves one way, the contents the other.

Two ways of doing that are wrong and one is right:

* `Cell#transform_into` rewrites the child cells in place. The children here
  are instantiated many times, so their shapes end up misplaced relative to
  each other -- identical shape counts but ~23000 um2 less merged metal per
  layer. The script's per-layer census catches this.
* Wrapping `slot_11` in a new translated parent is lossless, but pushes the
  pad routing one level further from the top and makes the LVS port problem
  below worse.
* What it does: shift `slot_11`'s **own** shapes and the transforms of its
  **direct** instances. Child cells untouched, nothing double-applied.

## Orientation

Flipped horizontally then rotated +90 degrees -- a single mirror at the 135
degree axis, KLayout's `M135`, a plain GDS SREF with reflection and angle
270. Slot 10 is the top-left slot of the chip, so `rf_out_pad` faces the
left chip edge and `rf_in_pad` the top.

## Placement

```
block 1270.700 x 1110.655   (1.240, -186.300) - (1271.940, 924.355)
```

* all of slot 11 and all of slot 10
* **98.64 um above slot 10**, stopping 1.24 um below the frame's top edge
* **186.01 um of slot 12's 412.71 um**, leaving 226.70 um
* horizontally inside the slot column (0.00 .. 1274.25) with 1.24 um to spare

Same-layer clearance to `chipalooza_frame` (`integration/clearance.py`):

| | |
|---|---|
| our M2 vs frame M2 | **0 -- abutting, deliberate** |
| our M3 vs frame M3 | 2.001 um |
| our M4 vs frame M4 | 4.601 um |
| our M5 vs frame M5 | 5.001 um |
| our V4 vs frame V4 | 10.751 um |

The M2 abutment is the connection to the frame's top-edge pads: shapes that
share an edge merge into one polygon, so it conducts and no spacing rule
applies.

## Connections

| | slot 10 | slot 11 | slot 12 |
|---|---|---|---|
| `vdd_5v0` | vdd | vdd | vdd |
| `vss_5v0` | vss | vss | vss |

Each `vss_5v0` tap is an M5 island with ~11900 via4 down to M4 `vss`. That
is correct for this grid -- M1/M2/M4 carry vss and M3/M5 carry vdd -- but it
means a same-layer label check reports those islands as unlabelled. They are
not floating; check the via chain, not the labels.

On the top edge the block lands on ten frame boundary pads: six carrying
vss, and four at x 354.00 .. 401.48 carrying the RF input.

## Port labels

`integration/add_port_labels.py` puts the seven schematic ports on metal
that `slot_11` itself owns:

| port | layer | at |
|---|---|---|
| `rf_in_pad` | M5 | (377.740, 900.027) |
| `rf_out_pad` | M5 | (23.720, 171.775) |
| `vdd` | M3 | (23.200, 113.700) |
| `vss` | M2 | (188.430, 904.027) |
| `vbias_cg` | M3 | (9.240, 778.850) |
| `vbias_cs` | M1 | (9.240, -72.150) |
| `vbias_cas` | M2 | (3.740, 427.160) |

Without these, LVS against `slot_11` reports *"Top level cell failed pin
matching"* -- not a defect, just magic extracting a top cell with no ports
because every label lived one level down in the core. The core-only run
passed throughout.

## Verification

| check | result |
|---|---|
| LVS, `slot_11` vs `lna_core_parts` | **PASS** -- 21 devices / 13 nets, match uniquely |
| LVS, core only (`E2_lna_core_parts`) | **PASS** -- 21 devices / 13 nets |
| KLayout DRC on `slot_11` | **SUCCESS -- 0 violations**, 757 rules |
| KLayout DRC, whole chip, attributable to us | **0** of 1190 (the rest are the harness's padframe and I/O cells) |
| pcell proxies | 0 |
| rebase census | 36 layers, 0 differences |

```bash
python3 integration/rebase_slot11.py  <in.gds> <out.gds>
python3 integration/add_port_labels.py <in.gds> <out.gds>
python3 integration/clearance.py       gds/slot_11.gds <chipalooza_top>
python3 integration/net_groups.py      gds/slot_11.gds      # shorts, coils cut
python3 integration/find_bridge.py     <clean> <broken> netA netB
python3 integration/pin_contact.py     gds/slot_11.gds <chipalooza_top>
python3 integration/render_slot.py     gds/slot_11.gds <chipalooza_top> out.png
lvs/run_lvs.sh --layout gds/slot_11.gds --toplayout slot_11
```

### Finding shorts in this block

A plain connectivity flood is useless here: the inductors are metal, so it
walks through them and fuses `rf_in`/`rf_out` with whatever the coil's far
terminal is. Magic does not, because RES_MK (117/5) marks those windings as
metal-resistor devices. `net_groups.py` subtracts RES_MK from every metal
layer first, which reproduces magic exactly -- validated by giving 7
separate nets on a layout LVS calls clean. Without that cut it reported two
shorts that do not exist.

## For the integrator

* We occupy slots 10 and 11 in full, the top 186.01 um of the shared slot
  12, and 98.64 um above slot 10, which is frame area rather than slot area.
* Two bugs in the harness flow, both of which silently produce a valid
  looking chip:
  * `scripts/get_project_gds.sh` writes Tcl that reads `$missing_slots`
    without setting it on the success path. Since the `getcell` is inside
    that same `if`, **every slot that is found correctly is left empty**.
  * `scripts/run_gen_prefill_gds.sh` never sources
    `scripts/layout_setup.tcl`, so its `addpath` lines do not apply.
