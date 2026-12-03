#!/usr/bin/env python3
"""Simulate a ring oscillator built from C1D standard cells in ngspice.

The ring is one NND201 (enable) followed by a chain of inverting stages.
Wire load per stage can be added as a lumped capacitor (pre-layout estimate).

    python3 spice/ro_sim.py --stage INVR01 --n 20
    python3 spice/ro_sim.py --stage INVR01 --n 20 --corner SLOW --vdd 4.5
"""
import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PDK_TOP = ROOT / "pdk/SCL_C1D_PDK_17092026"
CDL = (PDK_TOP / "Digital_C1D/my_dtech/Open_Source_SCL_1.2micron_PDK_digital/"
       "open_source_scl_c1d/open_pdks/sclc1d/digital_c1d/cdl/core_iolib_c1d.cdl")
MODELS = (PDK_TOP / "Analog_C1D/Open_Source_SCL_1.2micron_PDK/Open_Source_SCL_1.2micron_PDK/"
          "open_source_scl_c1d/open_pdks/scl_c1d/libs.tech/ngpsice/model/hspice/models49/mos")
CORNER_FILE = {"NOM": "tntp49_5v", "FAST": "bnbp49_5v", "SLOW": "wnwp49_5v",
               "FS": "bnwp49_5v", "SF": "wnbp49_5v"}
FIXED_MODELS = ROOT / "build/models"


def model_file(corner):
    """Corner model, with CGDOM/CGSOM/CGBOM renamed to CGDO/CGSO/CGBO.

    The kit's corner files misspell the overlap-capacitance parameters, so
    ngspice ignores them and the corners come out too fast. The typical file
    is already correct; the fix makes the others match it.
    """
    src = MODELS / CORNER_FILE[corner]
    dst = FIXED_MODELS / CORNER_FILE[corner]
    if not dst.exists():
        FIXED_MODELS.mkdir(parents=True, exist_ok=True)
        text = re.sub(r"\b(CG[DSB]O)M\b", r"\1", src.read_text(), flags=re.I)
        dst.write_text(text)
    return dst

# Stage wiring: cell -> (signal input, tied inputs, output, inverting)
# Tied inputs: 'H' = VDD, 'L' = VSS.
STAGES = {
    "INVR01": ("IN1", {}, "OUT1", True),
    "INVR02": ("IN1", {}, "OUT1", True),
    "INVR04": ("IN1", {}, "OUT1", True),
    "NND201": ("IN1", {"IN2": "H"}, "OUT1", True),
    "NOR201": ("IN1", {"IN2": "L"}, "OUT1", True),
    "NOR200": ("IN1", {"IN2": "L"}, "OUT1", True),
    "XNR201": ("IN1", {"IN2": "L"}, "OUT1", True),
    "XOR201": ("IN1", {"IN2": "L"}, "OUT1", False),
    "DELBUF": ("IN1", {}, "OUT1", False),
    "MX2101": ("D0", {"D1": "L", "A0": "L"}, "OUT1", False),   # pass-gate mux: no gain
    "AOI401": ("A", {"B": "H", "C": "L", "D": "L"}, "OUT1", True),
    "ADNR01": ("A", {"B": "H", "C": "L"}, "OUT1", True),
    "ORND01": ("A", {"B": "L", "C": "H"}, "OUT1", True),
}


def cell_pins():
    """Pin order of every subckt in the cell CDL."""
    pins = {}
    for m in re.finditer(r"^\.subckt\s+(\w+)\s+([^\n]*)", CDL.read_text(), re.M | re.I):
        pins[m.group(1)] = m.group(2).split()
    return pins


def instance(name, cell, conn, pins):
    nodes = [conn[p] for p in pins[cell]]
    return f"X{name} {' '.join(nodes)} {cell}"


def netlist(stage, n, cwire_ff, corner, vdd, tstop_ns=1500):
    pins = cell_pins()
    sig_in, tied, sig_out, _ = STAGES[stage]
    rail = {"H": "VDD", "L": "VSS"}
    lines = [
        "* RingTruth RO", f".include {CDL}", f".include {model_file(corner)}",
        f"VDD VDD 0 {vdd}", "VSS VSS 0 0",
        "VEN EN 0 PWL(0 0 2n 0 2.1n {vdd})".replace("{vdd}", str(vdd)),
    ]
    # enable NAND: IN1 = loop feedback, IN2 = EN
    lines.append(instance("EN", "NND201", {"IN1": f"n{n}", "IN2": "EN", "OUT1": "n0",
                                           "VDD": "VDD", "VSS": "VSS"}, pins))
    # output buffer, as in the RO macros (scripts/gen_ro.py)
    lines.append(instance("OUT", "INVR01", {"IN1": "n0", "OUT1": "out",
                                            "VDD": "VDD", "VSS": "VSS"}, pins))
    for i in range(n):
        conn = {"VDD": "VDD", "VSS": "VSS", sig_in: f"n{i}", sig_out: f"n{i + 1}"}
        for p, v in tied.items():
            conn[p] = rail[v]
        lines.append(instance(f"S{i}", stage, conn, pins))
    # wire load: one value for every node, or a list (one per node n0..nN)
    loads = cwire_ff if isinstance(cwire_ff, (list, tuple)) else [cwire_ff] * (n + 1)
    for i, c in enumerate(loads):
        if c:
            lines.append(f"CW{i} n{i} 0 {c:.3f}f")
    lines += [
        ".options method=gear reltol=1e-4",
        f".tran 0.05n {tstop_ns}n 0 0.1n",
        f".meas tran t1 when v(n0)={vdd / 2} rise=10",
        f".meas tran t2 when v(n0)={vdd / 2} rise=30",
        ".end",
    ]
    return "\n".join(lines) + "\n"


def simulate(stage, n, cwire_ff=0.0, corner="NOM", vdd=5.0, timeout=1200):
    """Return frequency in MHz (None if it did not oscillate or timed out)."""
    if STAGES[stage][3] and n % 2:
        raise ValueError("inverting chain length must be even (the NAND adds the odd inversion)")
    for tstop in (1500, 3000, 6000):
        with tempfile.TemporaryDirectory() as d:
            cir = Path(d) / "ro.cir"
            cir.write_text(netlist(stage, n, cwire_ff, corner, vdd, tstop))
            try:
                res = subprocess.run(["ngspice", "-b", str(cir)], capture_output=True,
                                     text=True, timeout=timeout)
            except subprocess.TimeoutExpired:
                return None
        t1 = re.search(r"^t1\s*=\s*([-\d.eE+]+)", res.stdout, re.M)
        t2 = re.search(r"^t2\s*=\s*([-\d.eE+]+)", res.stdout, re.M)
        if t1 and t2:
            period = (float(t2.group(1)) - float(t1.group(1))) / 20
            return 1e-6 / period
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="INVR01", choices=sorted(STAGES))
    ap.add_argument("--n", type=int, default=20, help="stages after the NAND (even if inverting)")
    ap.add_argument("--cwire", type=float, default=0.0, help="wire cap per stage, fF")
    ap.add_argument("--corner", default="NOM", choices=sorted(CORNER_FILE))
    ap.add_argument("--vdd", type=float, default=5.0)
    a = ap.parse_args()
    f = simulate(a.stage, a.n, a.cwire, a.corner, a.vdd)
    if f is None:
        sys.exit("no oscillation")
    print(f"{a.stage} x{a.n} +NND201, {a.corner} {a.vdd} V: {f:.2f} MHz")


if __name__ == "__main__":
    main()
