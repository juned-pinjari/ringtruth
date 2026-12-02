#!/usr/bin/env python3
"""Run the cocotb tests with Icarus Verilog.

    python3 tb/run.py                   full chip (banks A-D)
    python3 tb/run.py --m1              bank A only
    python3 tb/run.py -k test_puf_pairs one test
    python3 tb/run.py --chip            pad-level smoke test (needs the PDK)
"""
import argparse
import os
import sys
from pathlib import Path

from cocotb_tools.runner import get_results, get_runner

ROOT = Path(__file__).resolve().parent.parent
C1D_VLOG = ("pdk/SCL_C1D_PDK_17092026/Digital_C1D/my_dtech/Open_Source_SCL_1.2micron_PDK_digital/"
            "open_source_scl_c1d/open_pdks/sclc1d/digital_c1d/verilog/c1d.v")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--m1", action="store_true", help="bank A only")
    ap.add_argument("--chip", action="store_true", help="pad-level test with SCL models")
    ap.add_argument("-k", dest="testcase", default=None)
    args = ap.parse_args()

    en = "0" if args.m1 else "1"
    os.environ["RT_M1"] = "1" if args.m1 else "0"
    sources = sorted((ROOT / "rtl").glob("*.v")) + [ROOT / "tb/models/ro_models.v"]
    top, module = "ringtruth_top", "test_ringtruth"
    if args.chip:
        sources += [ROOT / "rtl/chip/ringtruth_chip.v", ROOT / C1D_VLOG]
        top, module = "ringtruth_chip", "test_chip"
    build = ROOT / "tb/sim_build" / ("chip" if args.chip else "m1" if args.m1 else "full")

    runner = get_runner("icarus")
    runner.build(
        sources=sources,
        hdl_toplevel=top,
        parameters={"EN_B": en, "EN_C": en, "EN_D": en},
        build_args=["-g2005"],
        build_dir=build,
        always=True,
        timescale=("1ns", "1ps"),
    )
    res = runner.test(
        hdl_toplevel=top,
        test_module=module,
        test_dir=ROOT / "tb",
        build_dir=build,
        testcase=args.testcase,
    )
    total, failed = get_results(res)
    print(f"\n{total} tests, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
