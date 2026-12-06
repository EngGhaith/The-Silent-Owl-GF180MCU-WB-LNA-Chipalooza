# The-Silent-Owl-GF180MCU-WB-LNA
The Silent Owl is an open-source LNA designed in GF180MCU for Chipathon 2026

Branch: `main_Chipalooza` — the Chipalooza variant of the layout.


# Sign-off files

| | path | notes |
|---|---|---|
| **Sign-off GDS (unfilled)** | [`klayout/lna_core_parts.gds`](klayout/lna_core_parts.gds) | top cell `lna_core_parts`, 1109 × 1080 µm. **No dummy fill** — see *Fill* below for why we ship it this way. |
| GDS (filled) | [`klayout/lna_core_parts_filled.gds`](klayout/lna_core_parts_filled.gds) | same layout with COMP + poly2 dummy fill, no metal fill. Kept as a fill-coverage trial, not as the sign-off file. |
| **Sign-off schematic (LVS top)** | [`xschem/lna_core_parts.sch`](xschem/lna_core_parts.sch) | top cell `lna_core_parts`; hierarchy: `lna_core_input_match`, `lna_core_cg`, `lna_core_cs`, `lna_core_output_match` |
| LVS reference netlist | [`xschem/lna_core_parts_lvs.spice`](xschem/lna_core_parts_lvs.spice) | generated from the schematic above by `lvs/make_lvs_netlist.py` (called by `lvs/run_lvs.sh`); regenerate it after any schematic change |
| LVS configuration | [`lvs_config.json`](lvs_config.json) | `TOP_SOURCE`/`TOP_LAYOUT` = `lna_core_parts`, `LAYOUT_FILE` = the **unfilled** GDS, `LVS_SPICE_FILES` = the netlist above — same convention as the Chipathon branch |

What the layout carries, beyond the Chipathon branch:

* bias resistors R1/R2 are `ppolyf_u_1k_6p0` (6 V), marked with DUALGATE inside `lna_core_cg__R3`/`R4`
* the substrate tie is **Fix A**: one existing p-tap (COMP + pplus + 64 contacts + M1) duplicated into the
  `lna_core_parts` cell itself at the same coordinates, so Magic exports the substrate node as `vss`
  instead of an unnamed `VSUBS`. It is pure geometry duplication — no device, and the schematic needs no
  counterpart. Rendered by `lvs/render_fix.py A`.
* coils enter LVS as PDK metal resistors through the `lvsrm` sections of `xschem/*_model.lib`

Verification status of both GDS variants:

| | KLayout DRC | Magic DRC | LVS |
|---|---|---|---|
| `klayout/lna_core_parts_filled.gds` | 0 violations | 0 violations | match uniquely — 21 devices / 13 nets |
| `klayout/lna_core_parts.gds` | 0 violations | 0 violations | match uniquely — 21 devices / 13 nets |

The KLayout runs use `decks=all,-density,-dummy_comp`. Both exclusions are deliberate and both
matter when reading "0 violations": `density` and `DCF.1a` are **die-level fill-coverage** rules,
and an unfilled block is meant to fail them — the chip-level fill pass is what satisfies them.
Run with `dummy_comp` enabled, the unfilled file reports `DCF.1a` over most of its area, which is
the expected and correct result for what we ship, not a defect.

Both GDS files are written **without KLayout PCell/library context information** (`Store PCell and library
context information` off, i.e. `SaveLayoutOptions.write_context_info = False`). Every cell is a static cell,
so reopening the file with the PDK libraries loaded can no longer regenerate the pcells and silently revert
the layout fixes that `lvs/repair_pcell_regression.py` exists to restore (RES_MK on the coil markers, the
stray rm1 marker, the MIMTM.2 via4 trim). The consequence is that those cells have no pcell parameter
dialog any more — edit a pre-freeze copy if a pcell parameter has to change.


# Fill, and the fill blockers we ship instead

**We ship no dummy fill.** Chipathon integration asks for exactly that —
[sscs-chipathon-2026#202](https://github.com/sscs-ose/sscs-chipathon-2026/issues/202): *"remove all
dummy layers from your project if they are not manually placed over sensitive analog circuits.
These will be added at the top level."* Project-level fill has caused shorts at integration,
because dummy layers are real mask layers.

What the layout carries instead is **marker** layers, which are not mask geometry, telling the
chip-level fill where it may not go:

| marker | GDS | blocks | covers |
|---|---|---|---|
| `IND_MK` | 151/5 | COMP + Poly2 fill, 3 µm keep-out | the coils, the de-embedding structures, every transistor **with its guard ring**, and the signal-path MIM caps |
| `OTP_MK` | 173/5 | metal fill, 6 µm keep-out (`DM.8`) | the block, shaped as described below |

`IND_MK` is used rather than `NDMY` or `RES_MK` because its keep-out is the tightest of the three
— 3 µm on both layers, against `NDMY`'s 29.7 µm on Poly2 (`DPF.11`) and `RES_MK`'s 19.7 µm
(`DPF.8`) — it carries no rules of its own (no area cap like `NDMY`'s `DE.3`, no spacing minimum
like `DE.4`), and unlike `RES_MK` it takes no part in device extraction, so it does not disturb
LVS.

**Not blocked, deliberately:** the RF lines, and the eight bias-decoupling MIM caps. Those are
allowed to be filled.

A transistor is marked as one filled rectangle covering diffusion, gates and tap ring — not as
`COMP AND Poly2`, which is only the gates (505.8 µm² in 296 slivers) and leaves the diffusion and
the ring exposed. There is no `GUARD_RING_MK` in this layout and the device cells hold only the
finger strip, so the ring is found geometrically: measured with `integration/guard_ring.py`,
nothing extra lies within 3 µm of the device diffusion, at 5 µm two COMP islands carrying 423 µm²
of p-tap come into range, and nothing more appears out to 20 µm. The two resulting device
rectangles are 37.3 × 94.8 µm and 30.3 × 105.3 µm.

Which MIMs are decoupling is a schematic question — the bias nodes inside the core carry no
labels, so a net probe cannot tell them apart. From `xschem/lna_core_parts_lvs.spice`: `XC9
vss/net1` and `XC1 vss/vbias_cas`, both `m=4`, are the two bias-decoupling banks (`net1` is M2's
gate, fed from `vbias_cg` through `XR1`); `XC1 vm2/output_cs`, `XC15 input_cg/rf_in_pad`, `XC11
output_cs/rf_out_pad` and `XCPI input_cg/vss` are signal path. Note `XCPI` has a `vss` plate but
sits on the signal node, so it **is** marked.

### What the fill would look like

Trials only — these files are not shipped. Measured by applying a fill pass to the deliverable:

| | COMP dummy | Poly2 dummy | metal dummy | COMP total | poly total |
|---|---|---|---|---|---|
| `slot_11`, PDK `fill_*.rb` | 12.9% | 11.0% | 2.9% M1–M4, 1.8% M5 | — | — |
| `slot_11`, `lvs/make_dummy_fill.py` | 31.7% | 29.2% | — | 34.99% | 29.27% |

Both clear `DCF.1b` ≥ 25% and `PL.8` ≥ 14%. Two things worth knowing before regenerating fill:

* The PDK's own `fill_all.rb` output is **not** DRC-clean on this block — 1702 `DPF.1` violations
  (*"dummy Poly2 is generated on top of dummy COMP"*), because it places the two layers
  independently instead of stacking them. `lvs/make_dummy_fill.py` stacks them and passes.
* `Metal*_BLK` (34/5, 36/5, …) are **router** blockages. The fill scripts ignore them entirely.


# Chipalooza harness integration

| | path |
|---|---|
| **Slot GDS handed to the harness** | [`gds/slot_11.gds.gz`](gds/slot_11.gds.gz) — top cell `slot_11` |
| How it is built, placed and verified | [`integration/INTEGRATION.md`](integration/INTEGRATION.md) |
| Slot wrapper pin positions | [`integration/pins.txt`](integration/pins.txt) |

[`gf180mcu_ocd_chipalooza`](https://github.com/RTimothyEdwards/gf180mcu_ocd_chipalooza) assigns
us **slot 10 and slot 11** and pulls this repository in as `s11_source`. Of its fourteen build
steps exactly one is ours — step 8, `make projects-gds`, which looks for `slot_<N>.gds` or
`slot_<N>.gds.gz` holding a top cell of the same name, in `final/gds/` or `gds/`.

Ship **one** of the two forms: finding both in a directory is an error in the harness script,
not a preference. We ship the compressed one (13.6 MB rather than 88 MB); the uncompressed
working copy is in `.gitignore`.

The slot GDS carries **no dummy fill**, only the `IND_MK` / `OTP_MK` keep-out markers described
under *Fill* above — `IND_MK` 34.4% of the block, `OTP_MK` 83.5%. Chip-level fill is the
integrator's, and the markers tell it where not to go.

The layout is `klayout/lna_core_parts.gds` flipped horizontally and rotated +90°
(one mirror at the 135° axis, `m135`), with the pad routing added on top, translated so that the
cell origin is the lower-left corner of the slot 11 wrapper — where `getcell` anchors it. That
puts `rf_out_pad` on the left edge and `rf_in_pad` on the top edge, the two nearest chip edges,
since slot 10 is the top-left slot.

The block is 1270.70 × 1110.66 µm at `(1.24, -186.30)-(1271.94, 924.36)` in slot coordinates:
all of slot 11, all of slot 10, 98.64 µm above slot 10 (frame area, stopping 1.24 µm short of the
frame boundary), and the top 186.01 µm of the shared slot 12. Same-layer clearance to
`chipalooza_frame` is 2.00 µm on metal3, 4.60 on metal4 and 5.00 on metal5; on metal2 the block
deliberately abuts the frame's top-edge pads, which is how `rf_in` and `vss` connect.

| verification | result |
|---|---|
| LVS, `slot_11` vs the Chipalooza schematic | **match uniquely** — 21 devices / 13 nets |
| LVS, core only (`E2_lna_core_parts`) | **match uniquely** — 21 devices / 13 nets |
| KLayout DRC on `slot_11` | **0 violations**, 757 rules |
| KLayout DRC, whole chip, attributable to us | **0** of 1190 |
| PCell proxies | 0 |

Supply taps land on `vdd_5v0` and `vss_5v0` in **slots 10 and 11**. Slot 12 is shared with another
project and carries no supply connection: its three right-edge via stacks — two on `vdd`, one on
`vss` — were removed by `integration/remove_slot12_stubs.py`. Nothing above y = 0 changed, proven
by a per-layer XOR of 0.000 µm² on all twelve drawn layers.

Note that the `vss_5v0` taps are M5 islands tied down through ~11900 via4 to M4 `vss`, because this
grid carries vss on M1/M2/M4 and vdd on M3/M5 — a same-layer label check will call them unlabelled,
wrongly.


# Papers about LNA

| Title | Technology | Architecture | Gain | NF | BW | IIP3 | Power | Supply | Area | Reference | Notes | S11 | S22 |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|---|
| An Ultra-Wide-Band 0.4–10-GHz LNA in 0.18 µm CMOS | 180 nm CMOS | 3 stages: CG with degeneration + cascoded CS + buffer | 12.4 dB | 4.4–6.5 dB | 0.4–10 GHz | −6.0 dBm | 12.00 mW | 1.8 V | 0.42 mm² | [IEEE](https://ieeexplore.ieee.org/document/4132952) | Inductive degeneration cancels the parasitics in M1. The input impedance is approximately 1/gm and becomes less dependent on parasitics, supporting wideband input matching. | S11 > −10 dB from 0–2 GHz; S11 < −10 dB above 2 GHz. | S22 < −10 dB over the full band. |
| A 180 nm CMOS dual-mode LNA with current reuse and double-resonance load for 2.4 GHz and 3.1–10.6 GHz wireless communication | 180 nm CMOS | Single-stage inductively degenerated CS | 17.9 dB | 3.8 dB | 2.4 GHz narrowband | −18.3 dBm | 25.41 mW | 1.8 V | 0.71 mm² | [ResearchGate](https://www.researchgate.net/publication/390026477_A_180_nm_CMOS_dual-mode_LNA_with_current_reuse_and_double-resonance_load_for_24_GHz_and_31-106_GHz_wireless_communication) | The narrowband LNA employs a single-stage inductively degenerated CS configuration with current reuse. | S11: −16.8 to −15.8 dB. | S22: −15.9 to −14.9 dB. |
| A 180 nm CMOS dual-mode LNA with current reuse and double-resonance load for 2.4 GHz and 3.1–10.6 GHz wireless communication | 180 nm CMOS | Two-stage architecture: CG + CS | 17.5 dB | 5.9 dB | 3.1–10.6 GHz UWB | −14.9 dBm | 14.79 mW | 1.8 V | 0.71 mm² | [ResearchGate](https://www.researchgate.net/publication/390026477_A_180_nm_CMOS_dual-mode_LNA_with_current_reuse_and_double-resonance_load_for_24_GHz_and_31-106_GHz_wireless_communication) | The UWB LNA uses a two-stage architecture with a double-resonance load network and resistive shunt feedback to ensure wide bandwidth and flat gain. | S11: −19 to −14 dB. | S22: −14 to −11 dB. |
| An Ultra-Wideband Resistive-Feedback LNA with Noise Cancellation in 0.18 µm Digital CMOS | 180 nm CMOS | 1st stage resistive-feedback LNA + 2nd stage M3 source follower + M4 CS | 12.5 dB | 3.5–4.2 dB | 0.7–6.5 GHz | −5.0 dBm @ 5 GHz | 11.10 mW | 1.8 V | 0.78 mm × 0.68 mm = 0.53 mm² | [IEEE](https://ieeexplore.ieee.org/document/4446295?arnumber=4446295) | M4 is connected to M1 for noise cancellation. | S11 < −11 dB. | S22 mostly < −10 dB, but degrades near the band edges. |
| Design and analysis of a UWB LNA in the 0.18 µm CMOS process | 180 nm CMOS | CG + cascoded CS + buffer | 12.4–14.5 dB | 4.2–5.4 dB | 3.1–10.6 GHz | −7.2 dBm @ 6 GHz | 9.00 mW | 1.8 V | 0.88 mm² | [IEEE](https://ieeexplore.ieee.org/document/1606978) | A 2nd-order Chebyshev filter is chosen for input matching. LG2 and Cg couple the output of the first stage to the second stage. | S11 < −9.4 dB. | S22 < −12 dB. |
| An Inductor-less LNA for high gain and low noise figure dedicated for future wireless application | 180 nm CMOS | CG + CS | 18.1 dB | 1.01 dB | 3.0–13.0 GHz | −9.3 dBm | 3.5 mW | 1.8 V | — | [IEEE](https://ieeexplore.ieee.org/document/10931979/) | CS and CG stages are used with noise cancellation. | S11 < −15 dB. | S22 < −5 dB overall; S22 < −10 dB from 4.5–12.5 GHz. |

# Papers about ESD

| Title | Reference | Notes |
|---|---|---|
| Design and theoretical comparison of input ESD devices in 180 nm CMOS with focus on low capacitance | [ResearchGate](https://www.researchgate.net/publication/322363855_Design_and_theoretical_comparison_of_input_ESD_devices_in_180_nm_CMOS_with_focus_on_low_capacitance) |
| Design of an ESD Protected Ultra-Wideband LNA in Nanoscale CMOS for Full Band Mobile TV Tuners | [IEEE](https://ieeexplore.ieee.org/document/4783014) |
| ESD Protection circuits for advanced CMOS Technologies | [IEEE](https://ieeexplore.ieee.org/document/11408826) |
| Low Capacitance SCR with Waffle Layout Structure for On-Chip ESD Protection in RFICs | [IEEE](https://ieeexplore.ieee.org/document/4266539) |
