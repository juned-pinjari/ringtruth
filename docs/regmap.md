# SPI register map (v1)

SPI runs in mode 0, MSB first, with CS_N active low. Each frame is
`{RW, ADDR[6:0]}` followed by data bytes, where RW = 1 is a write and 0 a read.
The address increments after every data byte, so bursts work: reading 0x08
with 6 data bytes returns COUNT_A and COUNT_B. REF_CLK oversamples SPI, so it
must be running and f_SCLK must stay at or below f_REF / 8.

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
| 0x08 to 0x0A | COUNT_A | R | 0 | 20-bit, little-endian; valid when not busy |
| 0x0B to 0x0D | COUNT_B | R | 0 | 20-bit, little-endian; PAIR builds only |
| 0x0E | PUF_BIT | R | 0 | [0] = COUNT_A > COUNT_B |
| 0x0F | TRNG_DATA | R | 0 | last 8 raw bits; reading pops (clears trng_valid) |
| 0x10 | TRNG_DIV | R/W | 15 | TRNG sample every TRNG_DIV+1 REF_CLK cycles |
| 0x11 | SCRATCH | R/W | 0x00 | interface self-test |

MODE is 0 for SINGLE, 1 for PAIR (PUF), 2 for TRNG (runs until STOP) and 3 for
FREE, where RO SEL_A runs until STOP so OBS_OUT can be watched on a scope.
OBS_OUT = RO_A / 2^OBS_K, with K from 0 to 7. The M1 build has no counter B
and no TRNG, so those registers read 0.

With the fixed ÷4 prescaler, `f_RO = 4 · COUNT / (WINDOW / f_REF)`. The count
is accurate to ±1, because the gate synchroniser latency cancels between
opening and closing the window. f_RO / 4 should be higher than f_REF;
otherwise the drain step may time out (STATUS.timeout) and the count can come
up a few short.

## RO index map

| Index | Bank | Macro |
|---|---|---|
| 0x00 to 0x07 | A cell-type ROs | rt_ro_a0 … a7 |
| 0x08 to 0x0F | B path replicas | rt_ro_b0 … b7 |
| 0x10 to 0x4F | C PUF (64) | rt_ro_puf |
| 0x50 to 0x53 | D TRNG | rt_ro_trng0 … 3 |

An index that isn't built into a given chip version reads 0 without a timeout
or a hang.

## Typical measurement
```
W 0x04 <idx>            SEL_A
W 0x06 <lo> <hi>        WINDOW (burst)
W 0x02 0x01             START, MODE=SINGLE
poll DONE pin (or STATUS[1])
R 0x08 x3               COUNT_A
```
