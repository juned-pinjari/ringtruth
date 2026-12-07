# I/O and power checks (transistor level)

## Pad cells

| Pad | Behaviour | Used as |
|---|---|---|
| OPAD02 | Inverting output buffer | Output; the block drives it with the inverted signal through an INVR01 |
| IPAD3U | Schmitt-trigger input with a weak pull-up | Non-inverting input; reads 1 when left open |

The chip-level simulation uses SCL's Verilog pad models, and I checked that
they match the pads' transistor netlists in the kit.

## SPICE of the I/O path

The script is `spice/pad_check.py`. It uses SCL's corner models and the slower
of the two input-pad series resistances given in the kit. The input load is
the largest routed input net (REF_CLK, 900 fF). For the output, a DFCL11
flip-flop drives the largest routed output net (600 fF) and OPAD02 into a
20 pF board load.

| Corner | VDD | VT+ (V) | VT− (V) | Input pad delay r/f (ns) | Clock → output pad r/f (ns) | Pad edge 10 to 90 % (ns) |
|---|---|---|---|---|---|---|
| NOM | 4.5 | 2.86 | 1.33 | 3.8 / 4.6 | 8.8 / 7.1 | 6.5 |
| NOM | 5.0 | 3.15 | 1.50 | 3.6 / 4.3 | 8.1 / 6.4 | 6.0 |
| NOM | 5.5 | 3.43 | 1.66 | 3.4 / 4.0 | 7.5 / 6.0 | 5.6 |
| FAST | 4.5 | 2.72 | 1.26 | 3.2 / 3.3 | 5.3 / 4.3 | 5.4 |
| FAST | 5.0 | 2.99 | 1.39 | 3.0 / 3.2 | 5.1 / 4.0 | 5.1 |
| FAST | 5.5 | 3.27 | 1.52 | 2.9 / 3.1 | 4.8 / 3.8 | 4.8 |
| SLOW | 4.5 | 2.89 | 1.24 | 3.7 / 4.6 | 8.4 / 6.5 | 6.6 |
| SLOW | 5.0 | 3.18 | 1.40 | 3.4 / 4.2 | 7.7 / 5.9 | 6.0 |
| SLOW | 5.5 | 3.46 | 1.57 | 3.2 / 4.0 | 7.1 / 5.4 | 5.6 |
| FS | 4.5 | 2.68 | 1.07 | 2.9 / 3.6 | 5.6 / 3.9 | 6.0 |
| FS | 5.0 | 2.96 | 1.21 | 2.8 / 3.4 | 5.2 / 3.6 | 5.5 |
| FS | 5.5 | 3.24 | 1.33 | 2.6 / 3.2 | 4.9 / 3.4 | 5.1 |
| SF | 4.5 | 2.96 | 1.47 | 4.0 / 4.2 | 8.1 / 7.1 | 6.1 |
| SF | 5.0 | 3.24 | 1.64 | 3.8 / 4.0 | 7.6 / 6.5 | 5.7 |
| SF | 5.5 | 3.53 | 1.80 | 3.5 / 3.8 | 7.1 / 6.1 | 5.4 |

### SPI timing budget

The slave oversamples SCLK with REF_CLK through a 2-flop synchroniser and edge
detection, so MISO changes at most 3 REF_CLK periods after SCLK falls. At the
maximum SCLK of f_REF / 8, the host samples MISO half an SCLK period (4 REF_CLK
periods) after the falling edge. That leaves one REF_CLK period of margin,
250 ns at 4 MHz.

The pads take at most 4.6 ns on the input and 8.8 ns on the output, 13.4 ns of
the 250 ns, so the SPI path keeps more than 230 ns of margin at every corner
and supply voltage.

### What this means for the bring-up board

VT+ is 2.7 to 3.5 V, so a 3.3 V FPGA output can't reliably drive the inputs at
5 V. REF_CLK, RST_N, SCLK, CS_N and MOSI should go through a 5 V buffer with
TTL input thresholds, such as a 74HCT or 74AHCT powered at 5 V.

The outputs swing from 0 to 5 V and the iCE40 inputs aren't 5 V tolerant, so
MISO, DONE, OBS_OUT and AUX_OUT need 5 V-tolerant 3.3 V buffers (74LVC) or
dividers on the way to the FPGA.

Output edges take about 6 ns. Setting OBS_K to 2 or more keeps OBS_OUT at or
below about 12 MHz, which gives a clean square wave on a scope.

## Supply current and power rails

The kit gives metal sheet resistance but no current-density limit, so this
check uses 0.5 mA per µm of width, a conservative value for aluminium.

Supply current of a running ring, from SPICE with routed wire load at the fast
corner and 5.5 V:

| Ring | Current |
|---|---|
| a1, INVR04 × 40 (about 78 MHz), worst case | 7.1 mA |
| a0, INVR01 × 40 | 2.1 mA |

At the nominal corner and 5 V, a1 draws about 3.7 mA. Only one ring runs at a
time, and the clock tree and logic at 4 MHz add a few hundred µA.

| Path | Width | Worst current | Density |
|---|---|---|---|
| Cell row rail (metal1 follow-pin). a1's busiest row holds 17 of its 41 cells, about 2.9 mA, mostly toward the nearer end of the core ring. | 9 µm | ≤ 2.3 mA | 0.26 mA/µm |
| Core ring (metal1 and metal2 in parallel, current splits both ways) | 2 × 6 µm | ≈ 3.6 mA | 0.3 mA/µm |
| Chip straps, pad to core ring (metal2) | 85 to 110 µm | 7.1 mA | < 0.1 mA/µm |

Every path stays below the conservative limit. The estimated worst IR drop,
summed over VDD and VSS, is about 60 mV, roughly 1 % of 5 V. That would lower a
ring's frequency by about 1 to 2 %, well under the 7 to 21 % shift between
pre- and post-layout predictions.
