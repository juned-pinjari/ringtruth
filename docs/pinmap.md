# Pin map: 4×4 mm frame, 40-pin DIP CoB

The chip uses SCL's stock 40-pad C1D frame. PAD1 to PAD8 are on the bottom
(left to right), PAD9 to PAD16 on the right (bottom to top), PAD17 to PAD24 on
the top (right to left) and PAD25 to PAD32 on the left (top to bottom). The
frame fixes the power pads. `scripts/make_frame.py` swaps in the signal pads,
and the resulting frame is DRC clean and LVS matches.

| Die pad | DIP pin | Side | Signal | Dir | Pad cell |
|---|---|---|---|---|---|
| PAD2 | 17 | bottom | REF_CLK | in | IPAD3U (Schmitt, pull-up) |
| PAD4 | 20 | bottom | RST_N | in | IPAD3U |
| PAD6 | 23 | bottom | SCLK | in | IPAD3U |
| PAD8 | 25 | bottom | CS_N | in | IPAD3U |
| PAD10 | 27 | right | MOSI | in | IPAD3U |
| PAD18 | 37 | top | MISO | out | OPAD02 (core drives it inverted) |
| PAD20 | 40 | top | DONE | out | OPAD02 |
| PAD22 | 3 | top | OBS_OUT | out | OPAD02 |
| PAD24 | 5 | top | AUX_OUT | out | OPAD02 (TRNG bit, or BUSY in M1) |
| other PADn | | | unused | | stock IPAD00 / AIPAD00, unconnected |

OPAD02 inverts, so the core block (`ringtruth_block`) drives each output pad
with the inverted signal. The inputs use pull-up pads, so an unconnected input
reads 1. OBS_OUT sits on the opposite side of the die from REF_CLK.

Power is on DIP pins 2, 12, 22 and 32 (VDD) and 9, 19, 29 and 39 (VSS), as in
SCL's 40-pad bonding diagram.

The die is 4×4 mm because of routing. With only two metal layers, the cell
rows need routing channels between them. The M1 design overflowed in global
routing on the 3×3 core and routes with spare capacity on the 4×4 core.

## Core placement

The core block (`ringtruth_block`, 3.3 × 3.3 mm) sits at (350, 350) µm, which
leaves a 45 µm gap to the pad ring for the pad wiring. Its pins face their pads
(`scripts/chip_plan.py`). Metal2 straps join the top and bottom power pads to
the block's core ring, and the side power pads connect through the frame's own
supply rings.
