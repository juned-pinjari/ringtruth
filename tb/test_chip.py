"""Chip-level smoke tests through the SCL pad models (needs the PDK)."""
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, RisingEdge, Timer

REF_NS = 250
SCLK_HALF_NS = 1000


async def spi_xfer(dut, tx_bytes):
    rx = []
    dut.CS_N.value = 0
    await Timer(SCLK_HALF_NS, unit="ns")
    for b in tx_bytes:
        r = 0
        for bit in range(7, -1, -1):
            dut.MOSI.value = (b >> bit) & 1
            await Timer(SCLK_HALF_NS, unit="ns")
            dut.SCLK.value = 1
            r = (r << 1) | int(dut.MISO.value)
            await Timer(SCLK_HALF_NS, unit="ns")
            dut.SCLK.value = 0
        rx.append(r)
    await Timer(SCLK_HALF_NS, unit="ns")
    dut.CS_N.value = 1
    await Timer(2 * SCLK_HALF_NS, unit="ns")
    return rx


async def setup(dut):
    cocotb.start_soon(Clock(dut.REF_CLK, REF_NS, unit="ns").start())
    dut.SCLK.value = 0
    dut.CS_N.value = 1
    dut.MOSI.value = 0
    dut.RST_N.value = 0
    await ClockCycles(dut.REF_CLK, 5)
    dut.RST_N.value = 1
    await ClockCycles(dut.REF_CLK, 5)


@cocotb.test()
async def test_pads_spi_and_measure(dut):
    await setup(dut)
    assert (await spi_xfer(dut, [0x00, 0]))[1] == 0x52, "CHIP_ID through pads"
    await spi_xfer(dut, [0x80 | 0x11, 0xA5])
    assert (await spi_xfer(dut, [0x11, 0]))[1] == 0xA5, "SCRATCH through pads"
    assert int(dut.DONE.value) == 0, "DONE should be low after reset"

    await spi_xfer(dut, [0x80 | 0x06, 200, 0])   # WINDOW = 200
    await spi_xfer(dut, [0x80 | 0x02, 0x01])      # START, SEL_A = 0
    for _ in range(3000):
        await RisingEdge(dut.REF_CLK)
        if int(dut.DONE.value):
            break
    assert int(dut.DONE.value) == 1, "DONE pad never rose"
    rx = await spi_xfer(dut, [0x08, 0, 0, 0])
    count = rx[1] | rx[2] << 8 | rx[3] << 16
    assert count > 0, "no RO edges counted"
    dut._log.info(f"RO 0 count through pads: {count}")
