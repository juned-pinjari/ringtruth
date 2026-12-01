# Pin map — 2×2 mm frame, 16-pin DIP CoB

From SCL bonding diagram "16 Pads die designs – 0.8 & 1.2 µm open source PDK"
(issue 1, rev 0). Power pads fixed by the frame. Pad types are provisional
until the C1D I/O library is checked (see helpdesk.md).

| Die pad | Side | DIP pin | Signal | Dir | Pad type (provisional) |
|---|---|---|---|---|---|
| PAD1 | bottom | 7 | REF_CLK | in | Schmitt input if available, else IPAD00 |
| PAD2 | bottom | 8 | RST_N | in | pull-up input if available |
| PAD3 | bottom | 9 | SCLK | in | Schmitt input if available |
| PAD4 | bottom | 10 | CS_N | in | pull-up input if available |
| PAD5 | right | 11 | MOSI | in | input |
| VSS | right | 12 | VSS | pwr | fixed |
| VDD | right | 13 | VDD | pwr | fixed |
| PAD6 | right | 14 | MISO | out | output |
| PAD7 | top | 15 | DONE | out | output |
| PAD8 | top | 16 | TRNG_BIT | out | output |
| PAD9 | top | 1 | OBS_OUT | out | output |
| PAD10 | top | 2 | spare | – | stock pad, unconnected |
| PAD11 | left | 3 | spare | – | stock pad, unconnected |
| VSS | left | 4 | VSS | pwr | fixed |
| VDD | left | 5 | VDD | pwr | fixed |
| PAD12 | left | 6 | spare | – | stock pad, unconnected |

Rationale: inputs grouped on bottom/right, outputs on top, so the toggling
OBS_OUT pad sits on the opposite side of the die from REF_CLK.
