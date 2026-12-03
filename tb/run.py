#!/usr/bin/env python3
"""Run the cocotb tests with Icarus Verilog.

    python3 tb/run.py                   full chip (banks A-D)
    python3 tb/run.py --m1              bank A only
    python3 tb/run.py -k test_puf_pairs one test
    python3 tb/run.py --chip            pad-level smoke test (needs the PDK)
    python3 tb/run.py --gls             M1 synthesized netlist (needs the PDK and
                                        build/synth/m1top from scripts/synth_core.sh)
"""
import re
import argparse
import os
import sys
from pathlib import Path

from cocotb_tools.runner import get_results, get_runner

ROOT = Path(__file__).resolve().parent.parent
C1D_VLOG = ("pdk/SCL_C1D_PDK_17092026/Digital_C1D/my_dtech/Open_Source_SCL_1.2micron_PDK_digital/"
            "open_source_scl_c1d/open_pdks/sclc1d/digital_c1d/verilog/c1d.v")


INST = re.compile(r"^\s*(\w+)\s+(\\\S+|\w+)\s*\((.*?)\);", re.M | re.S)
CONN = re.compile(r"\.(\w+)\s*\(\s*(.*?)\s*\)\s*(?:,|$)", re.S)


def routed_netlist(pnr_dir):
    """Routed (flat) ringtruth_block netlist with each ring's cells replaced by its
    behavioural model, plus a ringtruth_top shim that undoes the output inversion."""
    synth = (ROOT / "build/synth/m1block/ringtruth_block.v").read_text()
    flat = (pnr_dir / "ringtruth_block.v").read_text()
    models = []
    for m in re.finditer(r"module (rt_ro_(\w+))\(.*?endmodule", synth, re.S):
        name, tag = m.group(1), m.group(2)
        ports = {}  # port -> (instance, pin) inside the ring module
        for cell, inst, body in INST.findall(m.group(0)):
            for pin, net in CONN.findall(body):
                if net in ("en", "out"):
                    ports[net] = (inst, pin)
        prefix = f"\\u_top.u_ro.u_{tag}/"
        nets = {}
        for cell, inst, body in INST.findall(flat):
            for port, (pinst, pin) in ports.items():
                if inst == prefix + pinst:
                    nets[port] = dict(CONN.findall(body))[pin]
        flat = re.sub(rf"(?m)^\s*\w+\s+{re.escape(prefix)}\S+\s*\(.*?\);\n", "", flat, flags=re.S)
        models.append(f"  {name} u_model_{tag} (.en({nets['en']} ), .out({nets['out']} ));")
    flat = flat.replace("endmodule", "\n".join(models) + "\nendmodule", 1)
    shim = """
module ringtruth_top(input wire ref_clk, rst_n, sclk, cs_n, mosi,
                     output wire miso, obs_out, aux_out, done);
  wire miso_n, done_n, obs_n, aux_n;
  ringtruth_block u_core(.ref_clk(ref_clk), .rst_n(rst_n), .sclk(sclk), .cs_n(cs_n),
      .mosi(mosi), .miso_n(miso_n), .done_n(done_n), .obs_n(obs_n), .aux_n(aux_n));
  assign miso = ~miso_n; assign done = ~done_n;
  assign obs_out = ~obs_n; assign aux_out = ~aux_n;
endmodule
"""
    return flat + shim


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--m1", action="store_true", help="bank A only")
    ap.add_argument("--chip", action="store_true", help="pad-level test with SCL models")
    ap.add_argument("--gls", action="store_true", help="M1 gate-level netlist")
    ap.add_argument("--routed", default=None, metavar="DIR",
                    help="with --gls: routed ringtruth_block netlist from this P&R directory")
    ap.add_argument("-k", dest="testcase", default=None)
    args = ap.parse_args()

    en = "0" if args.m1 else "1"
    os.environ["RT_M1"] = "1" if args.m1 else "0"
    sources = sorted((ROOT / "rtl").glob("*.v")) + [ROOT / "tb/models/ro_models.v"]
    top, module = "ringtruth_top", "test_ringtruth"
    if args.chip:
        sources += [ROOT / "rtl/chip/ringtruth_block.v", ROOT / "rtl/chip/ringtruth_chip.v", ROOT / C1D_VLOG]
        top, module = "ringtruth_chip", "test_chip"
    params = {"EN_B": en, "EN_C": en, "EN_D": en}
    if args.gls:
        # Synthesized M1 netlist; the RO rings are swapped back to behavioural
        # models (the SCL cell models have zero delay, so a gate-level ring
        # would never settle).
        os.environ["RT_M1"] = os.environ["RT_GLS"] = "1"
        if args.routed:
            netlist = routed_netlist(Path(args.routed))
        else:
            netlist = (ROOT / "build/synth/m1top/ringtruth_top.v").read_text()
            netlist = re.sub(r"module rt_ro_\w+.*?endmodule\n", "", netlist, flags=re.S)
        gls_dir = ROOT / "tb/sim_build/gls"
        gls_dir.mkdir(parents=True, exist_ok=True)
        (gls_dir / "netlist.v").write_text(netlist)
        sources = [gls_dir / "netlist.v", ROOT / "tb/models/ro_models.v", ROOT / C1D_VLOG]
        params = {}
    build = ROOT / "tb/sim_build" / ("gls" if args.gls else "chip" if args.chip else "m1" if args.m1 else "full")

    runner = get_runner("icarus")
    runner.build(
        sources=sources,
        hdl_toplevel=top,
        parameters=params,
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
