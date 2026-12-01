# RingTruth

A small all-digital timing-characterisation test chip for the **SCL 1.2 µm
(C1D) open PDK** (eChipHub / NIELIT MPW shuttle). Banks of ring oscillators
plus on-chip gated counters, read over SPI, measure real silicon delay and
compare it with STA (OpenSTA/Liberty) and post-layout SPICE predictions.
An RO-PUF and a TRNG share the same hardware.

Full spec: [project.md](project.md) · Register map: [docs/regmap.md](docs/regmap.md) ·
Pins: [docs/pinmap.md](docs/pinmap.md) · Decisions: [docs/decisions.md](docs/decisions.md)

## Status
Core RTL and simulation done. Physical design starts once the PDK is available.

## Run the tests
```bash
pip install cocotb           # 2.x
sudo apt install iverilog    # 12.x
python3 tb/run.py            # full chip (banks A–D)
python3 tb/run.py --m1       # bank A only
```

## Layout
```
rtl/      rt_core (SPI + regs + engine), ro_array (RO macros), ringtruth_top
tb/       cocotb tests, behavioural RO models
docs/     regmap, pinmap, decisions, helpdesk, status
macros/ openlane/ spice/ sta/ gds/ bringup/ data/   (physical design, pending PDK)
pdk/      SCL C1D PDK -- gitignored, never committed
```
