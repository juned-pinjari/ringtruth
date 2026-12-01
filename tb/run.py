#!/usr/bin/env python3
"""Run the cocotb regression with Icarus Verilog.

  python3 tb/run.py         full chip (banks A-D)
  python3 tb/run.py --m1    M1 chip (bank A only)
  python3 tb/run.py -k test_puf_pairs   run one test
"""
import argparse
import os
import sys
from pathlib import Path

from cocotb_tools.runner import get_runner

ROOT = Path(__file__).resolve().parent.parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--m1", action="store_true", help="bank A only")
    ap.add_argument("-k", dest="testcase", default=None)
    args = ap.parse_args()

    en = "0" if args.m1 else "1"
    os.environ["RT_M1"] = "1" if args.m1 else "0"
    sources = sorted((ROOT / "rtl").glob("*.v")) + [ROOT / "tb/models/ro_models.v"]
    build = ROOT / "tb/sim_build" / ("m1" if args.m1 else "full")

    runner = get_runner("icarus")
    runner.build(
        sources=sources,
        hdl_toplevel="ringtruth_top",
        parameters={"EN_B": en, "EN_C": en, "EN_D": en},
        build_args=["-g2005"],
        build_dir=build,
        always=True,
        timescale=("1ns", "1ps"),
    )
    res = runner.test(
        hdl_toplevel="ringtruth_top",
        test_module="test_ringtruth",
        test_dir=ROOT / "tb",
        build_dir=build,
        testcase=args.testcase,
    )
    # get_results raises / returns counts depending on cocotb version
    from cocotb_tools.runner import get_results
    total, failed = get_results(res)
    print(f"\n==> {total - failed}/{total} passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
