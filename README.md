# RingTruth

**How far off are the timing tools on real silicon?** RingTruth is a small test
chip I built to answer that for the **SCL 1.2 µm (C1D)** process. It went out on
the eChipHub / NIELIT (MeitY) MPW shuttle as silicon number **OS0347**, designed
end to end with open-source tools (Yosys, OpenROAD, KLayout, ngspice).

The idea is simple. Build ring oscillators out of different standard cells,
count how fast each one runs, and compare that with what the tools said it
would do. Before tape-out, every ring got three predictions:

1. **STA**: OpenSTA with SCL's Liberty files, before layout.
2. **Pre-layout SPICE**: the ring simulated in ngspice with SCL's transistor models.
3. **Post-layout SPICE**: the same simulation, plus the real wire capacitance
   from the routed layout.

When the parts come back, I can measure each ring across dies, supply voltages
and corners, and see which prediction holds up.

[Register map](docs/regmap.md) · [Pin map](docs/pinmap.md) ·
[I/O and power checks](docs/io_power_check.md) ·
[Predictions (CSV)](data/predictions.csv) · [Original proposal](project.md)

## Status

Taped out as **OS0347** (GDS md5 in [gds/](gds/)).

| Check | Result |
|---|---|
| RTL tests (cocotb + Icarus) | pass |
| Gate-level sim of the routed netlist | 8/8 tests pass |
| Detailed route | 0 violations |
| Block DRC, SCL deck | clean (only the advisory GUIDELINE-6, which sits inside SCL's own cells) |
| Full-chip DRC (frame + core + silicon-number block) | clean, same advisory only |
| Full-chip LVS, SCL KLayout deck | netlists match |
| STA (REF_CLK 4 MHz) | setup slack 226.5 ns, hold slack 2.01 ns |
| Pads at transistor level (all corners, 4.5–5.5 V) | SPI margin > 230 ns, rail current density < 0.3 mA/µm |
| Grid / origin / die | 5 nm grid, origin (0,0), 4000 × 4000 µm |

## Layout

<p align="center"><img src="docs/img/chip_layout.png" width="600" alt="Full chip: SCL 4x4 mm pad frame with the RingTruth core"></p>

The whole 4 × 4 mm chip from the final GDS. SCL's standard 40-pad frame runs
around the edge, the routed core sits in the middle, and the silicon-number
block (yellow) is at the top. Metal1 is blue and metal2 red. SCL's pads and
standard cells are drawn as outlines only.

| | |
|---|---|
| <img src="docs/img/block_layout.png" width="400"><br>**Core block, placed and routed.** 3.3 × 3.3 mm, metal1 (blue) and metal2 (red). Logic sits near the centre, filler cells fill the rest. | <img src="docs/img/placement_rings.png" width="400"><br>**The 8 ring oscillators.** One colour per ring (a0–a7). Each ring stays together on a few neighbouring rows. |
| <img src="docs/img/clock_tree.png" width="400"><br>**Clock tree.** REF_CLK comes in from the bottom pad and CTS buffers it out to every flip-flop. | <img src="docs/img/power_grid.png" width="400"><br>**Power grid.** A metal1/metal2 ring around the core and a metal1 rail on every row, fed from the top and bottom supply pads. |
| <img src="docs/img/heatmap_routing_congestion.png" width="400"><br>**Routing congestion.** With only two metal layers the logic runs close to full capacity. This is why the core moved up to a 4 × 4 mm die. | <img src="docs/img/heatmap_power_density.png" width="400"><br>**Power density** of the clocked logic at 4 MHz (OpenSTA, 10 % input activity). The rings aren't included, since only one runs at a time. |
| <img src="docs/img/heatmap_pin_density.png" width="400"><br>**Pin density.** | |

## How it works

```mermaid
flowchart LR
    host(["FPGA host"])
    spi["SPI slave"]
    regs["Registers"]
    rings["8 ring oscillators<br/>a0 … a7"]
    pre["÷4 prescaler"]
    cnt["20-bit counter"]
    win["Window counter"]
    out(["DONE · OBS_OUT · AUX_OUT"])

    host -- "SCLK, CS_N, MOSI" --> spi
    spi -- MISO --> host
    spi <--> regs
    regs -- "one-hot enable" --> rings
    rings --> pre --> cnt
    host -- REF_CLK --> win
    win -- "count gate" --> cnt
    cnt -- COUNT --> regs
    regs --> out
```

The host picks a ring and a window length over SPI. The window counter opens
the gate for that many REF_CLK cycles, the ring's output (divided by 4) is
counted, and the host reads the count back. The frequency is

`f_ring = 4 · COUNT · f_REF / WINDOW`

A few choices keep this safe:
- **One ring at a time.** Each ring has a NAND gate in its loop that turns it
  on or off.
- **No live clock crossing.** The counter is only read after its ring has
  stopped.
- **Control signals** cross into the ring's clock domain through two-flop
  synchronisers.

| | |
|---|---|
| Process | SCL 1.2 µm C1D, 2 metal layers, 5 V |
| Die | 4 × 4 mm, SCL standard 40-pad frame (CoB / 40-pin DIP) |
| Core block | 3.3 × 3.3 mm, 1472 cells, 48 % utilisation |
| Rings | 8, one per cell type: INVR01, INVR04, NND201, NOR201, DELBUF, XNR201, ADNR01, plus a long INVR01 ring |
| Counter | 20 bits behind a ÷4 prescaler, window of 1–65535 REF_CLK cycles |
| Interface | SPI mode 0, oversampled by REF_CLK (f_SCLK ≤ f_REF / 8) |
| Pins | in: REF_CLK, RST_N, SCLK, CS_N, MOSI · out: MISO, DONE, OBS_OUT (ring ÷ 2^k, for a scope), AUX_OUT |

## Predictions

Nominal corner at 5 V, in MHz. "Wire" is the total routed capacitance on each
ring's nodes, from the routed DEF of the submitted layout and SCL's tech-LEF
values. The CSV has the full set: 4.5 V, 5.5 V, and the FAST, SLOW, FS and SF
corners.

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

What stands out:
- **Wiring slows every ring by 7–21 %.** The long INVR01 ring (a7) has the
  weakest cell and the most wire, so it loses the most. The 4× drive INVR04
  ring (a1) shrugs most of it off and loses only 8 %.
- **STA gets surprisingly close.** It ignores wire load completely, yet it
  lands within ±6 % of post-layout SPICE for every ring except a1. That's
  because SCL's Liberty delays are already pessimistic compared to the
  transistor models, and the two errors roughly cancel.
- **One oddity in the kit:** the SLOW corner model actually simulates slightly
  *faster* than typical. I report the numbers as the models give them. Silicon
  will settle which corner the parts really land in.

The kit has no RC extraction deck, so the post-layout numbers use DEF wire
lengths × tech-LEF capacitance (area and edge). Vias are counted; coupling
between nets is not.

## Flow

```mermaid
flowchart TD
    rtl["RTL (Verilog)"] --> syn["Yosys<br/>gate netlist, rings hand-instantiated and kept"]
    syn --> pnr["OpenROAD<br/>floorplan · PDN · placement · CTS · route on metal1/metal2"]
    pnr --> gds["KLayout<br/>block GDS with real SCL cell layouts"]
    gds --> bsign["Block DRC + LVS<br/>SCL decks"]
    bsign --> asm["Chip assembly<br/>pad frame + block + pad wiring + silicon-number block"]
    asm --> csign["Full-chip DRC + LVS"]
    csign --> out(["GDS + md5"])
```

| Step | Script |
|---|---|
| Ring netlists | `scripts/gen_ro.py` |
| Synthesis | `scripts/synth_core.sh m1block` (dont_use list: `scripts/synth_lib.py`) |
| Pad frame from SCL's stock frame | `scripts/make_frame.py` |
| Floorplan, pin placement, keep-outs | `scripts/chip_plan.py` |
| Router LEF (on-grid copy, metal rebuilt from cell GDS) | `scripts/router_lef.py`, `scripts/fix_lef_grid.py` |
| Place and route | `scripts/pnr.sh` → `openlane/pnr.tcl` |
| DEF → GDS, routed netlist → CDL | `scripts/def2gds.py`, `scripts/block_cdl.py` |
| Drop fillers that would short to routing (library cells stay unmodified) | `scripts/fix_fillers.py --remove` |
| Via rule the deck doesn't check | `scripts/check_vias.py` |
| Chip assembly | `scripts/assemble_chip.py` |
| DRC / LVS | `scripts/drc.sh`, `scripts/lvs.sh` |
| STA predictions | `sta/ro_sta.py` |
| SPICE predictions | `spice/predict_bank_a.py` (pre), `spice/postlayout_bank_a.py` (post) |

### Things I ran into with this kit

- **Two metal layers is tight.** Routing needs wide channels between rows. The
  core wouldn't route in a 3 × 3 mm die, so I moved to 4 × 4 mm.
- **The router got stuck** at around 100 open nets with plain timing-driven
  placement. Switching to routability-driven global placement fixed it:
  0 violations in about 25 minutes.
- **Ring oscillators are combinational loops**, and STA can't time a loop. For
  the predictions I generate each ring a second time with the loop cut open
  (`sta/ro_open/`) and time loop_in → loop_out. In P&R the rings run
  asynchronously to REF_CLK and aren't timed at all.
- **Gate-level simulation of a loop** doesn't settle, so for GLS the ring
  gates are swapped for a behavioural model of the same ring.
- **The output pads (OPAD02) invert**, so the block drives each one with the
  inverted signal. As the kit requires, each pad is driven by an INVR01 placed
  right under it in the cell row, about 220 µm away. Inputs use Schmitt
  pull-up pads (IPAD3U).
- **Library cells stay untouched.** Where a filler's rails would touch a route,
  I leave that filler out instead of editing it. The gaps are DRC clean.

## Run it

Tests only, no PDK needed:

```bash
pip install cocotb            # 2.x
sudo apt install iverilog     # 12.x
python3 tb/run.py --m1        # taped-out build: rings, SPI, measurement engine
python3 tb/run.py             # full RTL, banks A–D
```

Physical design needs the SCL C1D PDK in `pdk/`. It's licensed through
eChipHub, so it isn't included here. Paths are set in `scripts/pdk_env.sh`, and
OpenROAD runs from the `openroad/orfs` docker image.

## Repository

```
rtl/        SPI slave, measurement engine, ring macros (rtl/ro), chip/block wrappers (rtl/chip)
tb/         cocotb tests, behavioural ring models
openlane/   OpenROAD P&R script, chip pin placement
scripts/    synthesis, frame, floorplan, P&R, GDS, DRC/LVS, assembly
sta/        STA ring predictions (loops opened)
spice/      ngspice ring simulation, pre- and post-layout predictions
data/       predictions.csv (measurements.csv once silicon is back)
docs/       register map, pin map, I/O and power checks
gds/        final GDS md5 (the GDS has SCL library cells, so it isn't committed)
```

## What's next

- **Bring-up.** An iCE40 board will drive REF_CLK and SPI, sweep every ring
  across window lengths and supply voltages, and write
  `data/measurements.csv`. The chip's inputs switch at up to 3.5 V and its
  outputs swing to 5 V, so the board needs level shifting to talk to a 3.3 V
  FPGA ([details](docs/io_power_check.md)).
- **Banks B–D** (path-replica rings, a 64-ring PUF and a TRNG) are already in
  the RTL and pass their tests. They're waiting for a bigger die or a later
  shuttle.
