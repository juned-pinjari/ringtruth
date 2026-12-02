# SPI register map (v1)

SPI mode 0, MSB first, CS_N active low. Frame: `{RW, ADDR[6:0]}` then data
bytes. RW = 1 write, 0 read. The address auto-increments after every data
byte, so bursts work (e.g. read 0x08 with 6 data bytes to get COUNT_A and
COUNT_B). SPI is oversampled by REF_CLK: **f_SCLK ≤ f_REF / 8**, and REF_CLK
must be running for SPI to work.

| Addr | Name | R/W | Reset | Bits |
|---|---|---|---|---|
| 0x00 | CHIP_ID | R | 0x52 | 'R' |
| 0x01 | VERSION | R | 0x01 | |
| 0x02 | CTRL | R/W | 0x20 | [0] START (W1, self-clearing; reads BUSY) · [2:1] MODE · [5:3] OBS_K · [7] STOP (W1) |
| 0x03 | STATUS | R | 0x00 | [0] busy [1] done [2] trng_valid [3] puf_bit [4] timeout [5] trng_ovf [6] ovf_a [7] ovf_b |
| 0x04 | SEL_A | R/W | 0x00 | RO index (see below) |
| 0x05 | SEL_B | R/W | 0x01 | second RO, PAIR mode only |
| 0x06 | WIN_L | R/W | 0xE8 | window length in REF_CLK cycles, low byte (0 behaves as 1) |
| 0x07 | WIN_H | R/W | 0x03 | high byte (reset window = 1000) |
| 0x08–0x0A | COUNT_A | R | 0 | 20-bit, little-endian; valid when not busy |
| 0x0B–0x0D | COUNT_B | R | 0 | 20-bit, little-endian; PAIR builds only |
| 0x0E | PUF_BIT | R | 0 | [0] = COUNT_A > COUNT_B |
| 0x0F | TRNG_DATA | R | 0 | last 8 raw bits; reading pops (clears trng_valid) |
| 0x10 | TRNG_DIV | R/W | 15 | TRNG sample every TRNG_DIV+1 REF_CLK cycles |
| 0x11 | SCRATCH | R/W | 0x00 | interface self-test |

MODE: 0 SINGLE, 1 PAIR (PUF), 2 TRNG (runs until STOP), 3 FREE (RO SEL_A runs
until STOP, for OBS_OUT on a scope). OBS_OUT = RO_A / 2^OBS_K (K = 0..7).
The M1 build has no counter B and no TRNG; those registers read 0.

`f_RO = 4 · COUNT / (WINDOW / f_REF)` (fixed ÷4 prescaler).
Count accuracy ±1 (gate synchroniser latency cancels at open/close).
Requirement: f_RO / 4 should exceed f_REF; otherwise the drain step may time
out (STATUS.timeout) and counts can be short by a few.

## RO index map

| Index | Bank | Macro |
|---|---|---|
| 0x00–0x07 | A cell-type ROs | rt_ro_a0 … a7 |
| 0x08–0x0F | B path replicas | rt_ro_b0 … b7 |
| 0x10–0x4F | C PUF (64) | rt_ro_puf |
| 0x50–0x53 | D TRNG | rt_ro_trng0 … 3 |

Indices not built into a given chip version read 0 (no timeout, no hang).

## Typical measurement
```
W 0x04 <idx>            SEL_A
W 0x06 <lo> <hi>        WINDOW (burst)
W 0x02 0x01             START, MODE=SINGLE
poll DONE pin (or STATUS[1])
R 0x08 x3               COUNT_A
```
