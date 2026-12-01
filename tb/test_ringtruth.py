"""cocotb tests for ringtruth_top (RTL + behavioural RO models).

Run:  python3 tb/run.py            (all tests, full chip A-D)
      python3 tb/run.py --m1       (M1 build: bank A only)
"""
import os
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, Timer, RisingEdge, FallingEdge

REF_NS = 250          # 4 MHz REF_CLK
SCLK_HALF_NS = 1000   # 500 kHz SCLK  (ratio 8 to REF_CLK)

A = dict(CHIP_ID=0x00, VERSION=0x01, CTRL=0x02, STATUS=0x03, SEL_A=0x04,
         SEL_B=0x05, WIN_L=0x06, WIN_H=0x07, CNTA=0x08, CNTB=0x0B, PUF=0x0E,
         TRNG=0x0F, TDIV=0x10, SCRATCH=0x11)
M_SINGLE, M_PAIR, M_TRNG, M_FREE = 0, 1, 2, 3
FULL = os.environ.get("RT_M1", "0") != "1"

BANK_A = [f"u_a{i}" for i in range(8)]
BANK_B = [f"u_b{i}" for i in range(8)]


# ----------------------------------------------------------------- helpers
async def spi_xfer(dut, tx_bytes):
    """Full-duplex mode-0 transfer, returns the bytes read on MISO."""
    rx = []
    dut.cs_n.value = 0
    await Timer(SCLK_HALF_NS, unit="ns")
    for b in tx_bytes:
        r = 0
        for bit in range(7, -1, -1):
            dut.mosi.value = (b >> bit) & 1
            await Timer(SCLK_HALF_NS, unit="ns")
            dut.sclk.value = 1
            r = (r << 1) | int(dut.miso.value)
            await Timer(SCLK_HALF_NS, unit="ns")
            dut.sclk.value = 0
        rx.append(r)
    await Timer(SCLK_HALF_NS, unit="ns")
    dut.cs_n.value = 1
    await Timer(2 * SCLK_HALF_NS, unit="ns")
    return rx


async def wr(dut, addr, *data):
    await spi_xfer(dut, [0x80 | addr, *data])


async def rd(dut, addr, n=1):
    rx = await spi_xfer(dut, [addr & 0x7F] + [0] * n)
    return rx[1:] if n > 1 else rx[1]


async def setup(dut):
    cocotb.start_soon(Clock(dut.ref_clk, REF_NS, unit="ns").start())
    dut.sclk.value = 0
    dut.cs_n.value = 1
    dut.mosi.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.ref_clk, 5)
    dut.rst_n.value = 1
    await ClockCycles(dut.ref_clk, 5)


def ro_half(dut, flat_idx):
    """Actual half period (ns) of a model instance, read via hierarchy."""
    ro = dut.u_ro
    if flat_idx < 8:
        inst = getattr(ro, BANK_A[flat_idx])
    elif flat_idx < 16:
        inst = getattr(ro.g_b, BANK_B[flat_idx - 8])
    elif flat_idx < 80:
        inst = ro.g_c.g_puf[flat_idx - 16].u_puf
    else:
        inst = getattr(ro.g_d, f"u_t{flat_idx - 80}")
    return float(inst.u_m.half.value)


async def measure(dut, sel_a, window, mode=M_SINGLE, sel_b=1):
    await wr(dut, A["SEL_A"], sel_a)
    await wr(dut, A["SEL_B"], sel_b)
    await wr(dut, A["WIN_L"], window & 0xFF, (window >> 8) & 0xFF)  # burst
    await wr(dut, A["CTRL"], (mode << 1) | 1)
    # wait on the DONE pin, with a generous bound
    for _ in range(window + 4000):
        await RisingEdge(dut.ref_clk)
        if int(dut.done.value):
            break
    assert int(dut.done.value) == 1, "DONE never asserted"
    raw = await rd(dut, A["CNTA"], 6)  # burst A0..B2
    ca = raw[0] | raw[1] << 8 | raw[2] << 16
    cb = raw[3] | raw[4] << 8 | raw[5] << 16
    st = await rd(dut, A["STATUS"])
    return ca, cb, st


def expected_count(half_ns, window):
    t_win = window * REF_NS
    return t_win / (2 * half_ns * 4)


# ------------------------------------------------------------------- tests
@cocotb.test()
async def test_reset_values(dut):
    await setup(dut)
    assert await rd(dut, A["CHIP_ID"]) == 0x52
    assert await rd(dut, A["VERSION"]) == 0x01
    assert await rd(dut, A["CTRL"]) == (4 << 3)          # obs_k = 4, idle
    assert await rd(dut, A["STATUS"]) == 0
    assert await rd(dut, A["SEL_A"]) == 0
    assert await rd(dut, A["SEL_B"]) == 1
    assert await rd(dut, A["WIN_L"], 2) == [1000 & 0xFF, 1000 >> 8]
    assert await rd(dut, A["TDIV"]) == 15
    assert await rd(dut, A["SCRATCH"]) == 0
    assert int(dut.done.value) == 0
    assert int(dut.u_core.ro_en.value) == 0, "an RO is running after reset"


@cocotb.test()
async def test_scratch_and_back_to_back(dut):
    await setup(dut)
    for v in [0x00, 0xFF, 0xA5, 0x5A, 0x01, 0x80]:
        await wr(dut, A["SCRATCH"], v)
        assert await rd(dut, A["SCRATCH"]) == v
    # back-to-back with no idle beyond CS high time
    vals = [random.randrange(256) for _ in range(8)]
    for v in vals:
        await wr(dut, A["SCRATCH"], v)
        got = await rd(dut, A["SCRATCH"])
        assert got == v, f"{got:#x} != {v:#x}"
    # read-only registers ignore writes
    await wr(dut, A["CHIP_ID"], 0x00)
    assert await rd(dut, A["CHIP_ID"]) == 0x52


@cocotb.test()
async def test_burst_write_read(dut):
    await setup(dut)
    await wr(dut, A["SEL_A"], 0x13, 0x27, 0x34, 0x12)   # SEL_A, SEL_B, WIN_L, WIN_H
    assert await rd(dut, A["SEL_A"], 4) == [0x13, 0x27, 0x34, 0x12]
    # unmapped addresses read 0
    assert await rd(dut, 0x7E) == 0


@cocotb.test()
async def test_bank_a_counts(dut):
    """Every bank-A RO: measured count within +/-2 of the ideal."""
    await setup(dut)
    window = 400
    for idx in range(8):
        ca, cb, st = await measure(dut, idx, window)
        exp = expected_count(ro_half(dut, idx), window)
        dut._log.info(f"RO {idx}: count={ca} expected={exp:.1f}")
        assert abs(ca - exp) <= 2, f"RO {idx}: {ca} vs {exp:.1f}"
        assert cb == 0
        assert st & 0b0001_0010 == 0b10, f"status {st:#x}"  # done, no timeout
        assert int(dut.u_core.ro_en.value) == 0, "RO left running"


@cocotb.test()
async def test_window_edges(dut):
    await setup(dut)
    for window in [1, 2, 3, 17, 2000]:
        ca, _, st = await measure(dut, 0, window)
        exp = expected_count(ro_half(dut, 0), window)
        assert abs(ca - exp) <= 2, f"window {window}: {ca} vs {exp:.1f}"
    # window = 0 behaves as 1
    ca, _, _ = await measure(dut, 0, 0)
    assert abs(ca - expected_count(ro_half(dut, 0), 1)) <= 2
    # repeat measurement gives the same result (counters cleared between runs)
    c1, _, _ = await measure(dut, 3, 600)
    c2, _, _ = await measure(dut, 3, 600)
    assert abs(c1 - c2) <= 1


@cocotb.test()
async def test_dead_ro_no_hang(dut):
    """Selecting an absent / non-oscillating RO must finish with count 0."""
    await setup(dut)
    for sel in [0x7F, 0x55]:
        ca, _, st = await measure(dut, sel, 50)
        assert ca == 0
        assert st & 0x02
        assert not (st & 0x10), "timeout flagged for dead RO"


@cocotb.test(skip=not FULL)
async def test_bank_b_counts(dut):
    await setup(dut)
    for idx in range(8, 16):
        ca, _, _ = await measure(dut, idx, 500)
        exp = expected_count(ro_half(dut, idx), 500)
        assert abs(ca - exp) <= 2, f"RO {idx}: {ca} vs {exp:.1f}"


@cocotb.test(skip=not FULL)
async def test_puf_pairs(dut):
    await setup(dut)
    window = 3000
    for a, b in [(16, 17), (18, 40), (79, 16), (33, 34), (50, 60)]:
        ca, cb, st = await measure(dut, a, window, mode=M_PAIR, sel_b=b)
        ea = expected_count(ro_half(dut, a), window)
        eb = expected_count(ro_half(dut, b), window)
        assert abs(ca - ea) <= 2 and abs(cb - eb) <= 2, (ca, ea, cb, eb)
        puf = await rd(dut, A["PUF"])
        assert puf == int(ca > cb)
        assert ((st >> 3) & 1) == puf
        dut._log.info(f"pair ({a},{b}): {ca} vs {cb} -> {puf}")


@cocotb.test(skip=not FULL)
async def test_trng(dut):
    await setup(dut)
    await wr(dut, A["TDIV"], 200)   # slower than one SPI read per byte
    await wr(dut, A["CTRL"], (M_TRNG << 1) | 1)
    data = []
    for _ in range(32):
        for _ in range(1000):
            await ClockCycles(dut.ref_clk, 8)
            if int(dut.u_core.u_eng.trng_valid.value):
                break
        assert (await rd(dut, A["STATUS"])) & 0x04, "no TRNG byte"
        data.append(await rd(dut, A["TRNG"]))
        assert not ((await rd(dut, A["STATUS"])) & 0x04), "pop did not clear valid"
    await wr(dut, A["CTRL"], 0x80 | (M_TRNG << 1))   # stop
    assert int(dut.u_core.ro_en.value) == 0
    ones = sum(bin(x).count("1") for x in data)
    dut._log.info(f"TRNG bytes: {[hex(x) for x in data]}  ones={ones}/256")
    assert len(set(data)) > 8, "TRNG output looks stuck"
    assert 64 < ones < 192
    # not reading for a while sets overflow
    await wr(dut, A["TDIV"], 3)
    await wr(dut, A["CTRL"], (M_TRNG << 1) | 1)
    await ClockCycles(dut.ref_clk, 4 * 8 * 4)
    assert (await rd(dut, A["STATUS"])) & 0x20, "overflow not flagged"
    await wr(dut, A["CTRL"], 0x80)


@cocotb.test()
async def test_free_run_obs_out(dut):
    """FREE mode: OBS_OUT = RO / 2^k."""
    await setup(dut)
    idx, k = 2, 3
    await wr(dut, A["SEL_A"], idx)
    await wr(dut, A["CTRL"], (k << 3) | (M_FREE << 1) | 1)
    await Timer(5, unit="us")
    await RisingEdge(dut.obs_out)
    t0 = cocotb.utils.get_sim_time("ns")
    for _ in range(10):
        await RisingEdge(dut.obs_out)
    period = (cocotb.utils.get_sim_time("ns") - t0) / 10
    exp = 2 * ro_half(dut, idx) * (2 ** k)
    assert abs(period - exp) / exp < 0.01, (period, exp)
    assert (await rd(dut, A["STATUS"])) & 1, "busy should be set in FREE mode"
    await wr(dut, A["CTRL"], 0x80 | (k << 3))
    await ClockCycles(dut.ref_clk, 4)
    assert int(dut.u_core.ro_en.value) == 0
    assert not ((await rd(dut, A["STATUS"])) & 1)


@cocotb.test()
async def test_abort(dut):
    await setup(dut)
    await wr(dut, A["SEL_A"], 0)
    await wr(dut, A["WIN_L"], 0xFF, 0xFF)
    await wr(dut, A["CTRL"], 1)
    await ClockCycles(dut.ref_clk, 50)
    assert int(dut.u_core.ro_en.value) != 0
    await wr(dut, A["CTRL"], 0x80)
    await ClockCycles(dut.ref_clk, 4)
    assert int(dut.u_core.ro_en.value) == 0
    st = await rd(dut, A["STATUS"])
    assert st & 0x03 == 0, f"status {st:#x}"
    # engine usable afterwards
    ca, _, _ = await measure(dut, 1, 200)
    assert abs(ca - expected_count(ro_half(dut, 1), 200)) <= 2


@cocotb.test()
async def test_only_one_ro_enabled(dut):
    """During a single-mode measurement exactly one RO is enabled."""
    await setup(dut)
    await wr(dut, A["SEL_A"], 5)
    await wr(dut, A["WIN_L"], 100, 0)
    await wr(dut, A["CTRL"], 1)
    seen = set()
    while not int(dut.done.value):
        await RisingEdge(dut.ref_clk)
        v = int(dut.u_core.ro_en.value)
        if v:
            seen.add(v)
    assert seen == {1 << 5}, [hex(s) for s in seen]
