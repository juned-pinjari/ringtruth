# RingTruth: a silicon timing-characterization test chip

SCL 1.2 µm (C1D) open PDK · eChipHub / NIELIT MPW shuttle · Juned Pinjari

> This is the original design proposal. The chip submitted to the shuttle is
> milestone M1 (bank A, the measurement engine and SPI) on a 4 × 4 mm die. The README
> covers what was built and the sign-off results.

## 1. Summary

RingTruth is a small all-digital test chip that measures how SCL 1.2 µm
silicon timing compares with what the EDA tools predict. Banks of ring
oscillators are read out over SPI, and a ring-oscillator PUF and a TRNG share
the same measurement hardware.

## 2. Why build it

A plain 5-stage ring oscillator is the most common first test chip, and many
shuttle participants will build one. RingTruth differs in what it measures:

| Common RO test chip | RingTruth |
|---|---|
| One RO, observed on a scope | 80 or more ROs in banks, with on-chip counters and SPI readout |
| Checks whether the silicon oscillates | Measures how far STA, Liberty and post-layout SPICE are from measured silicon |
| Single die | Statistics across up to 40 dies from one run |
| No link to further work | Produces a predicted-vs-measured timing dataset, which becomes ground truth for my GNN timing-prediction project |

Every path-replica oscillator gets three numbers that are compared against
each other:
1. STA (OpenSTA with SCL Liberty), the estimate the timing tools use.
2. Post-layout SPICE (extracted netlist with SCL models in ngspice).
3. The frequency measured on silicon across dies and supply voltages.

If the chip isn't selected for fabrication, the RTL, the full flow to GDS, the
DRC/LVS-clean layout, the SPICE predictions and the measurement plan still
make a complete project.

## 3. Constraints that shaped the design

| Constraint | Design consequence |
|---|---|
| The kit has no PLL, oscillator or POR macros | The ROs make their own clocks, and a slow reference clock comes from an FPGA |
| No capacitor device, no MIM layer, only 2 metal layers | All-digital design with no analog precision needed |
| The PDK is packaged for OpenLane/OpenROAD and KLayout | Use the open flow end to end, with KLayout for DRC/LVS |
| The 0.8 µm kit (CP8D) has known tie-cell and input-pad LVS problems | Use 1.2 µm (C1D), whose 1×1 frame passes KLayout LVS |
| Die sizes are fixed at 1 to 5 mm, with mandatory SCL pad frames (procedure doc §5 and §6) | Target 2×2 mm (16-pin DIP, 12 signal pads) and fall back to 3×3 if area runs short |
| Unused pads may stay unconnected; signal pads may be swapped, power pads stay fixed | Swap stock pads for the needed input and output types and check LVS early |
| The input pads have a series resistor | Fine for slow SPI and a reference clock of a few MHz |
| Deliverables are 20 bare + 20 CoB, 40 bare, or 40 packaged (procedure doc §8) | Choose 40 packaged for easy bench testing of many dies |

## 4. Chip architecture

```
                  ┌──────────────────────────── CORE ────────────────────────────┐
 SCLK ──┐         │                                                               │
 CS_N ──┤  SPI    │   ┌──────────┐   sel   ┌───────────────────────────────┐      │
 MOSI ──┤  slave ─┼──▶│ Register │───────▶│   RO SELECT MUX (one-hot en)   │      │
 MISO ◀─┘  + regs │   │   file   │        └──┬──────┬──────┬──────┬────────┘      │
                  │   └────▲─────┘           │      │      │      │               │
 RST_N ──────────▶│        │            ┌────▼─┐ ┌──▼───┐ ┌▼─────┐ ┌▼──────┐       │
                  │        │            │Bank A│ │Bank B│ │Bank C│ │Bank D │       │
 REF_CLK ────────▶│  ┌─────┴──────┐     │ Cell │ │ Path │ │ PUF  │ │ TRNG  │       │
                  │  │ Measurement│◀────│ ROs  │ │replic│ │ 64RO │ │ 4 RO  │       │
                  │  │ engine:    │     └──────┘ └──────┘ └──────┘ └───────┘       │
                  │  │ window ctr │                                                │
                  │  │ RO counter │──────▶ OBS_OUT (RO ÷ 2^k, scope backup)        │
                  │  │ PUF compare│                                                │
                  │  │ TRNG sample│                                                │
                  │  └────────────┘                                                │
                  └───────────────────────────────────────────────────────────────┘
```

### 4.1 Bank A: cell-type oscillators (checking Liberty)

One RO per cell family, each with an odd number of stages plus one NAND2
enable gate:

| ID | Chain | Purpose |
|---|---|---|
| A0 | Inverter (min size) | Baseline gate delay |
| A1 | Inverter (strong drive) | Drive-strength scaling |
| A2 | NAND2 (one input tied high) | Stack effect, nMOS series |
| A3 | NOR2 (one input tied low) | pMOS series, often the slowest in older processes |
| A4 | Buffer chain + inverter | Two-stage cell delay |
| A5 | XOR/XNOR or MUX2 (if available) | Complex-cell delay |
| A6 | Inverter chain with a long M2 wire load | Interconnect contribution |
| A7 | Inverter, different chain length | Separates per-stage delay from loop overhead |

The chain lengths are set after the first SPICE run so each RO lands at
roughly 10 to 50 MHz, which suits the counters at 1.2 µm. A0 and A7 use the
same cell and differ only in length, so the per-stage delay is
`t_stage = (T_A7 − T_A0) / (2 · (N_A7 − N_A0))`.

### 4.2 Bank B: path-replica oscillators (checking STA)

I run a reference design (my RV32 core, or at least its ALU) through the flow
and take the 4 to 8 worst paths from OpenSTA, such as the adder carry chain, a
comparator, a mux tree or a shifter stage. Each path's exact cell sequence is
rebuilt as a loop with one inverting stage and an enable. Every replica gets
STA, post-layout SPICE and measured numbers, and this bank is the main result.
If the RV32 core isn't ready in time, synthetic paths stand in: a 16- or
32-bit ripple-carry chain, a 4:1 mux tree and an 8-bit comparator.

### 4.3 Bank C: RO-PUF (64 identical ROs)

The PUF uses 64 copies of one hard macro (5 to 7 stages) placed symmetrically
in an array. Enabling a pair (i, j) for the same window gives the output bit
`count_i > count_j`. A fixed pairing gives 32 bits, and selecting pairs over
SPI allows more challenge pairs. I'd measure uniformity, uniqueness (inter-die
Hamming distance, ideally 50 %) and reliability (intra-die Hamming distance
across VDD and repeats). RO-PUFs are well studied; what's new here is the
process and the 40-die dataset.

### 4.4 Bank D: TRNG

Two to four free-running ROs with co-prime lengths are XORed together and
sampled by a slow clock derived from REF_CLK. The raw bit stream is readable
over SPI, and whitening (for example a Von Neumann corrector) happens in
software so the raw entropy stays visible. A subset of the NIST SP 800-22
tests runs offline.

### 4.5 Measurement engine

A window counter counts `WINDOW` cycles of REF_CLK (for example 1 MHz from the
FPGA). During that window the selected RO's edges are counted after an
asynchronous ÷2 or ÷4 ripple prescaler, so the counter keeps up:

`f_RO = prescale · RO_COUNT / (WINDOW / f_REF)`

Only one RO is enabled at a time (two in PUF pair mode), which avoids coupling
and injection locking between them. The counters are read only after the
window closes and the RO is disabled, so no clock-domain crossing is live, and
control signals pass through 2-flop synchronisers. OBS_OUT drives the selected
RO divided by 2^k to a pad, so a scope can check it without SPI.

### 4.6 SPI register map (draft)

| Addr | Name | R/W | Description |
|---|---|---|---|
| 0x00 | CHIP_ID | R | Fixed ID and version |
| 0x01 | CTRL | R/W | start, mode (single, PUF pair or TRNG), OBS divider k |
| 0x02 | SEL_A | R/W | RO index (bank and number) |
| 0x03 | SEL_B | R/W | Second RO for PUF pair mode |
| 0x04 | WINDOW | R/W | Window length in REF_CLK cycles (for example 16-bit) |
| 0x05 | STATUS | R | busy and done flags |
| 0x06 to 0x08 | COUNT_A | R | 24-bit RO counter |
| 0x09 to 0x0B | COUNT_B | R | 24-bit counter for pair mode |
| 0x0C | PUF_BIT | R | Comparison result |
| 0x0D | TRNG_DATA | R | Latest 8 raw bits, or FIFO pop |
| 0x0E | SCRATCH | R/W | Interface self-test |

SPI mode 0, with an 8-bit address and 8-bit data. I'll write the slave fresh
for this chip, borrowing from the SPI logic I've built before.

## 5. Pin map (2×2 mm frame: 16 pads, 12 signal)

| Signal | Dir | Pad type (to confirm in the C1D PDK) |
|---|---|---|
| SCLK | In | Digital input (IPAD00 or a Schmitt variant) |
| CS_N | In | Digital input, pull-up variant if available |
| MOSI | In | Digital input |
| MISO | Out | Output pad |
| RST_N | In | Digital input, pull-up variant |
| REF_CLK | In | Digital input, Schmitt preferred |
| OBS_OUT | Out | Output pad |
| TRNG_BIT | Out | Output pad (optional live stream) |
| DONE | Out | Output pad (measurement-done flag) |
| spare ×3 | | Unconnected, or debug outputs |
| VDD / VSS ×2 each | Power | Fixed frame positions |

The signal pad positions follow the 16-pin DIP bonding diagram (PAD1 to
PAD12).

## 6. Physical design approach

1. Each RO is a separately hardened macro built from hand-instantiated
   standard cells (`(* keep *)`, no flattening), so synthesis can't optimise
   the loop away. The top-level run treats the macros as black boxes.
2. All 64 PUF ROs are copies of one macro with identical internal routing,
   placed in a regular array.
3. STA breaks each loop with `set_disable_timing` on the RO's enable-gate arc,
   so the rest of the design closes timing normally.
4. Each path replica is placed as compactly as possible, and its prediction
   uses its own extracted parasitics, not the reference design's.
5. Only one RO runs at a time, so dynamic current is small, but I still run IR
   drop and PDN checks in OpenROAD.
6. After swapping pads in the frame, I run frame-level KLayout LVS before
   adding the core, since pad swaps can break LVS.
7. The SCL-issued silicon-number GDS block goes into the top cell, which is
   named exactly after the silicon number (for example `OS0xxx`).

## 7. Tool flow

| Step | Tool |
|---|---|
| RTL | Verilog-2005 |
| RTL simulation | Icarus Verilog or Verilator with cocotb (behavioural ROs with `#delay`) |
| Synthesis | Yosys |
| Place and route | OpenLane / OpenROAD |
| STA | OpenSTA |
| Extraction and SPICE | Magic or KLayout extraction, then ngspice with SCL C1D models |
| DRC and LVS | KLayout with SCL decks (latest DRC deck from the portal) |
| GDS merge and frame | KLayout |
| Bring-up host | Any 5 V host after fab (an Arduino or an FPGA) as SPI master and REF_CLK source, with Python over USB serial |

## 8. Verification plan (before silicon)

- [ ] SPI slave unit tests: every register, reset values, back-to-back transactions
- [ ] Measurement engine: correct counts for known behavioural RO periods and window edge cases
- [ ] PUF pair mode and TRNG sampling in simulation
- [ ] Gate-level simulation of the hardened top level
- [ ] SPICE of each RO macro after extraction, at nominal VDD and ±10 %, in typical and corner models if the kit has them
- [ ] STA-based frequency prediction for every Bank A and B oscillator, in one table
- [ ] Clean DRC (latest deck) and LVS for each macro, the core and the full chip with frame
- [ ] MD5 checksum, file naming per the procedure doc, DRC report

## 9. Test plan after silicon

1. Bring-up: check the power-on current, write and read SCRATCH, read
   CHIP_ID, then look at OBS_OUT on a scope.
2. Banks A and B: every RO × 5 repeats × a VDD sweep (for example −10 % to
   +10 % of nominal) × all dies.
3. PUF: all pairs × 10 or more repeats × VDD corners × all dies.
4. TRNG: capture at least 1 Mbit per die and run the NIST tests.
5. Temperature (optional): room temperature against a heated die, using hot
   air or a hot plate with a thermocouple.

### Results to report

- Measured vs STA vs SPICE error (%) per path, with the mean and σ across dies
- Per-stage delay per cell family against Liberty
- Die-to-die variation (σ/µ) and VDD sensitivity (MHz/V)
- PUF uniformity, uniqueness and reliability
- TRNG entropy and NIST pass rates

The dataset (path features, STA delay, SPICE delay, measured delay, die, VDD)
goes out as a CSV and feeds the GNN timing predictor as real-silicon ground
truth.

## 10. Milestones

The scope depends on the shuttle deadline.

| Phase | Work | Exit criterion |
|---|---|---|
| M0, scope lock (2 to 3 days) | Confirm the deadline and open questions; synthesise a 1-stage test cell to learn area and delay | Deadline known, die size chosen |
| M1, minimum viable chip (about 1 week) | Bank A, measurement engine and SPI, hardened and integrated | DRC/LVS clean and submittable on its own |
| M2, path replicas (about 1 week) | Bank B and the predictions table | STA and SPICE predictions logged |
| M3, extras (3 to 5 days) | Bank C PUF and Bank D TRNG | Clean DRC/LVS re-run |
| M4, tape-out (about 3 days) | Frame integration, silicon number, final DRC/LVS, MD5, form | Submitted |

M1 has to be submittable by itself. Each later milestone goes in only if the
chip stays DRC/LVS clean before the deadline.

## 11. Risks and mitigations

| Risk | Mitigation |
|---|---|
| The deadline is closer than planned | M1 is a complete chip, and the extras are incremental |
| Synthesis removes or restructures RO loops | Hand-instantiated hard macros with keep attributes, checked in the netlist |
| ROs too fast for the counters at 1.2 µm | Ripple prescaler, with chain lengths tuned from SPICE |
| Coupling or injection locking between ROs | One RO enabled at a time, with spacing between banks |
| A pad swap breaks frame LVS | Run frame LVS first, before integrating the core |
| The kit has no antenna rules or RC tech data | Add diodes conservatively on long nets and use SPICE for predictions |
| SCL doesn't accept combinational-loop designs | Confirm with the helpdesk in M0 |
| The chip isn't selected for fabrication | The repo, flow, predictions and write-up still form a complete project |
