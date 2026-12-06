# RingTruth

An all-digital timing-characterisation test chip on the **SCL 1.2 µm (C1D)
open PDK**, built for the eChipHub / NIELIT (MeitY) MPW shuttle with an
open-source flow from RTL to GDS (Yosys, OpenROAD, KLayout, ngspice).

Ring oscillators built from different standard cells run one at a time. An
on-chip gated counter measures each one against an external reference clock,
and the counts are read over SPI. Every ring has three frequency predictions
made before tape-out:

1. **STA**: OpenSTA with the SCL Liberty, pre-layout.
2. **Pre-layout SPICE**: the ring in ngspice with SCL transistor models.
3. **Post-layout SPICE**: the same deck plus the routed wire capacitance of
   every ring node.

Silicon measurements across dies, supply voltages and process corners can then
be compared directly with these predictions.

Full spec: [project.md](project.md) · Register map: [docs/regmap.md](docs/regmap.md) ·
Pin map: [docs/pinmap.md](docs/pinmap.md) · I/O and power checks: [docs/io_power_check.md](docs/io_power_check.md) · Predictions: [data/predictions.csv](data/predictions.csv)

## Status

The M1 chip is taped out as silicon number **OS0347** (GDS md5 in [gds/](gds/)).

| Check | Result |
|---|---|
| RTL tests (cocotb + Icarus) | pass |
| Gate-level sim of the routed netlist | 8/8 M1 tests pass |
| Detailed route | 0 violations |
| Block DRC, SCL deck | clean, apart from the advisory GUIDELINE-6 (via on a diffusion edge, inside library cells) |
| Full-chip DRC (frame + core + silicon-number block) | clean, same advisory guideline only |
| Full-chip LVS, SCL KLayout deck | netlists match |
| STA (REF_CLK 4 MHz) | setup slack 226.5 ns, hold slack 2.01 ns |
| Pad cells, transistor level (all corners, 4.5–5.5 V) | SPI path margin > 230 ns; rail current density < 0.3 mA/µm |
| Grid / origin / die | 5 nm grid, origin (0,0), 4000 × 4000 µm |

## Layout

<p align="center"><img src="docs/img/chip_layout.png" width="600" alt="Full chip: SCL 4x4 mm pad frame with the RingTruth core"></p>

The full 4 × 4 mm chip, from the final GDS: SCL's standard 40-pad frame, the
routed core in the middle and the silicon-number block (yellow) at the top.
Metal1 is blue and metal2 red; SCL's pad and standard cells are drawn as
outlines only.

| | |
|---|---|
| <img src="docs/img/block_layout.png" width="400"><br>**Core block, placed and routed.** 3.3 × 3.3 mm, metal1 (blue) and metal2 (red); logic sits near the centre, filler cells elsewhere. | <img src="docs/img/placement_rings.png" width="400"><br>**The 8 ring oscillators.** Each colour is one ring (a0–a7). Each ring is placed together, along a few adjacent rows. |
| <img src="docs/img/clock_tree.png" width="400"><br>**Clock tree.** REF_CLK from the bottom pad, buffered by CTS to every flip-flop. | <img src="docs/img/power_grid.png" width="400"><br>**Power grid.** Metal1/metal2 core ring with a metal1 rail on every cell row, fed from the top and bottom supply pads. |
| <img src="docs/img/heatmap_routing_congestion.png" width="400"><br>**Routing congestion** (global routing). With only two metal layers the logic area runs near full capacity, which is why the core moved to a 4 × 4 mm die. | <img src="docs/img/heatmap_power_density.png" width="400"><br>**Power density** of the synchronous logic at a 4 MHz REF_CLK (OpenSTA, 10 % input activity). The rings, which run only one at a time, are not included. |
| <img src="docs/img/heatmap_pin_density.png" width="400"><br>**Pin density.** | |

## The chip

| | |
|---|---|
| Process | SCL 1.2 µm C1D, 2 metal layers, 5 V |
| Die | 4 × 4 mm, SCL standard 40-pad frame (CoB / 40-pin DIP) |
| Core block | 3.3 × 3.3 mm, 1472 cell instances, 48 % utilisation |
| Rings (Bank A) | 8 rings, one per cell type: INVR01, INVR04, NND201, NOR201, DELBUF, XNR201, ADNR01, and a long INVR01 ring |
| Measurement | 20-bit gated counter behind a ÷4 prescaler, window of 1–65535 REF_CLK cycles |
| Interface | SPI mode 0 slave, oversampled by REF_CLK (f_SCLK ≤ f_REF / 8) |
| Pins | REF_CLK, RST_N, SCLK, CS_N, MOSI in; MISO, DONE, OBS_OUT (ring ÷ 2^k for a scope), AUX_OUT out |

Only one ring runs at a time. Each ring is gated by a NAND in its loop, and
its counter is read only after the ring has stopped, so no clock-domain
crossing is live. Control signals cross into the ring domain through
two-flop synchronisers.

```
 SCLK/CS_N/MOSI ─▶ SPI slave ─▶ registers ─▶ RO select (one-hot enable)
 MISO ◀──────────┘                 ▲               │
                                   │          8 ring oscillators
 REF_CLK ─▶ window counter ─▶ measurement engine ◀─┘ (÷4 prescaler, 20-bit count)
                                   └──▶ DONE, OBS_OUT, AUX_OUT
```

`f_ring = 4 · COUNT · f_REF / WINDOW`

## Predictions

Nominal corner at 5 V, in MHz. "Wire" is the total routed wire capacitance on
the ring's nodes, taken from the routed DEF of the submitted layout and SCL's
tech-LEF capacitance values. The full table, with 4.5 V / 5.5 V and the FAST/SLOW/FS/SF corners,
is in [data/predictions.csv](data/predictions.csv).

| Ring | Cell × stages | STA | SPICE pre-layout | Wire (fF) | SPICE post-layout | Post vs pre |
|---|---|---|---|---|---|---|
| a0 | INVR01 × 40 | 35.34 | 42.23 | 765 | 35.90 | -15.0 % |
| a1 | INVR04 × 40 | 37.58 | 48.84 | 1031 | 45.11 | -7.6 % |
| a2 | NND201 × 30 | 35.07 | 36.46 | 770 | 33.03 | -9.4 % |
| a3 | NOR201 × 20 | 19.06 | 20.57 | 895 | 18.93 | -8.0 % |
| a4 | DELBUF × 21 | 20.00 | 22.02 | 902 | 19.80 | -10.1 % |
| a5 | XNR201 × 16 | 19.10 | 20.82 | 762 | 19.38 | -6.9 % |
| a6 | ADNR01 × 20 | 31.27 | 38.00 | 888 | 32.11 | -15.5 % |
| a7 | INVR01 × 80 | 18.04 | 21.60 | 2193 | 17.11 | -20.8 % |

Wiring slows every ring by 7–21 %. The 80-stage INVR01 ring (a7), with the
weakest cell and the most wire, loses the most (21 %). The 40-stage INVR01 ring
(a0) and the AND-NOR ring (a6) lose about 15 %, while the 4× drive INVR04 ring
loses 8 %. STA without wire load lands within ±6 % of the post-layout values
for every ring except a1, because the Liberty delays are already slower than
the transistor-level simulation.

In the kit's corner model files, the SLOW corner simulates slightly *faster*
than typical, before and after layout. The numbers are reported as the models
give them; silicon will show which corner the parts actually land in.

STA is pre-layout and has no wire load. The kit ships no RC extraction deck,
so the post-layout numbers use DEF wire lengths × tech-LEF capacitance per
unit area and per edge. Via pads are counted; coupling between nets is not.

## Flow

```
rtl/*.v ──Yosys──▶ gate netlist (rings hand-instantiated, kept)
        ──OpenROAD (openlane/pnr.tcl)──▶ floorplan, PDN, routability-driven placement,
                                         global + detailed route on metal1/metal2
        ──KLayout──▶ block GDS (real SCL cell layouts) ──▶ DRC + LVS (SCL decks)
        ──assemble_chip.py──▶ SCL pad frame + block + pad wiring + silicon-number block
                              ──▶ full-chip DRC + LVS ──▶ GDS + md5
```

| Step | Script |
|---|---|
| Ring netlists | `scripts/gen_ro.py` |
| Synthesis | `scripts/synth_core.sh m1block` (Liberty with dont_use: `scripts/synth_lib.py`) |
| Pad frame from SCL's stock frame | `scripts/make_frame.py` |
| Floorplan, pin placement, keep-outs | `scripts/chip_plan.py` |
| Router LEF (on-grid copy, metal rebuilt from cell GDS) | `scripts/router_lef.py`, `scripts/fix_lef_grid.py` |
| Place and route | `scripts/pnr.sh` → `openlane/pnr.tcl` |
| DEF → GDS, routed netlist → CDL | `scripts/def2gds.py`, `scripts/block_cdl.py` |
| Remove fillers that would short to routing (library cells stay unmodified) | `scripts/fix_fillers.py --remove` |
| Mandatory via rule not checked by the deck | `scripts/check_vias.py` |
| Chip assembly | `scripts/assemble_chip.py` |
| DRC / LVS | `scripts/drc.sh`, `scripts/lvs.sh` |
| STA ring predictions | `sta/ro_sta.py` |
| SPICE predictions | `spice/predict_bank_a.py` (pre), `spice/postlayout_bank_a.py` (post) |

### Things specific to this kit

- **Two metal layers** need wide routing channels between the cell rows. The
  M1 core would not route in a 3 × 3 mm die, so it moved to 4 × 4 mm.
- **Detailed routing plateaued** at about 100 unresolved opens with plain
  timing-driven placement. Routability-driven global placement fixed it:
  0 violations in about 25 minutes.
- **Ring loops** are combinational loops. For the STA predictions each ring
  is generated a second time with its loop opened (`sta/ro_open/`), and
  OpenSTA times loop_in → loop_out. In P&R the rings are asynchronous to
  REF_CLK and are not timed.
- The **routed netlist** keeps each ring as gates. For gate-level simulation
  those gates are swapped for a behavioural model of the same ring.
- **Pad outputs (OPAD02) invert**, so the block drives each output inverted.
  As the kit requires, each OPAD02 is driven by an INVR01 that is instantiated
  in the RTL and fixed in the cell row right under its pad, about 220 µm from it.
  Inputs use Schmitt pull-up pads (IPAD3U).
- **Only unmodified library cells** are used. Fillers whose rails would touch a
  route are left out; the gaps are DRC clean.

## Run it

Tests only (no PDK needed):

```bash
pip install cocotb            # 2.x
sudo apt install iverilog     # 12.x
python3 tb/run.py --m1        # M1 build: Bank A, SPI, measurement engine
python3 tb/run.py             # full RTL (banks A–D)
```

Physical design needs the SCL C1D PDK in `pdk/` (licensed through eChipHub,
not included here). Paths are set in `scripts/pdk_env.sh`. OpenROAD runs from
the `openroad/orfs` docker image.

## Repository

```
rtl/        SPI slave, measurement engine, ring macros (rtl/ro), chip/block wrappers (rtl/chip)
tb/         cocotb tests, behavioural ring models
openlane/   OpenROAD P&R script, chip pin placement
scripts/    synthesis, frame, floorplan, P&R, GDS, DRC/LVS, assembly
sta/        STA ring predictions (loops opened)
spice/      ngspice ring simulation, pre- and post-layout predictions
data/       predictions.csv (measurements.csv after silicon)
docs/       register map, pin map
gds/        final GDS md5 (the GDS contains SCL library cells and is not committed)
```

## Next

- Silicon bring-up: an iCE40 board drives REF_CLK and SPI. A script sweeps
  every ring across window lengths and VDD, then writes `data/measurements.csv`.
  The inputs switch at up to 3.5 V and the outputs swing to 5 V, so the board
  needs level shifting between the chip and the 3.3 V FPGA
  ([details](docs/io_power_check.md)).
- Banks B–D (path-replica rings, 64-ring PUF, TRNG) are in the RTL and pass
  their tests. They are left for a larger die or a later shuttle.
