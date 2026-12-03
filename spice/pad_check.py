#!/usr/bin/env python3
"""Transistor-level check of the I/O path through the C1D pad cells.

Uses the IPAD3U and OPAD02 subcircuits from the kit CDL with the SCL corner
models. The pad's series resistor is replaced by a plain resistor of
PAD_R_OHM ohms (set it from the kit documentation; use the larger of the
values the kit gives, for the slower case). The ESD diodes have no SPICE model
in the kit and are reverse biased in normal operation, so they are left out.

  1. IPAD3U switching thresholds (Schmitt VT+ / VT-), from a slow triangle.
  2. IPAD3U delay, pad -> core, into the largest routed input net (REF_CLK).
  3. Output delay: DFCL11 clock -> QB -> routed wire -> OPAD02 -> board load.
"""
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ro_sim import CDL, model_file  # noqa: E402

CORNERS = ["NOM", "FAST", "SLOW", "FS", "SF"]
VDDS = [4.5, 5.0, 5.5]
C_IN_NET = 900e-15     # REF_CLK net: 843 fF routed wire + clock-buffer input
C_OUT_NET = 600e-15    # worst output net: 491 fF routed (AUX_OUT) + pad wiring
C_BOARD = 20e-12       # package + PCB trace + FPGA input
R_PAD = os.environ.get("PAD_R_OHM")


def pad_lib():
    """IPAD3U and OPAD02 from the kit CDL, with the resistor and diodes replaced."""
    if not R_PAD:
        sys.exit("set PAD_R_OHM to the pad series resistance from the kit")
    text = Path(CDL).read_text()
    out = []
    for cell in ("IPAD3U", "OPAD02"):
        m = re.search(rf"^\.subckt {cell}\b.*?^\.ends", text, re.M | re.S | re.I)
        body = m.group(0)
        body = re.sub(r"^XR0 (\S+) (\S+) RNW .*$", rf"R0 \1 \2 {R_PAD}", body, flags=re.M)
        body = re.sub(r"^D\d+ .*$", "", body, flags=re.M)
        body = re.sub(rf"^\.subckt {cell}\b", f".subckt {cell}_SIM", body, flags=re.M | re.I)
        out.append(body)
    return "\n".join(out)


def run(deck):
    with tempfile.TemporaryDirectory() as d:
        cir = Path(d) / "pad.cir"
        cir.write_text(deck)
        res = subprocess.run(["ngspice", "-b", str(cir)], capture_output=True,
                             text=True, timeout=1800)
    vals = {}
    for k, v in re.findall(r"^(\w+)\s*=\s*([-\d.eE+]+)", res.stdout, re.M):
        vals[k.lower()] = float(v)
    return vals


def header(corner, vdd, lib):
    return [f"* pad check {corner} {vdd}", f".include {CDL}", f".include {model_file(corner)}",
            lib, f"VDD VDD 0 {vdd}", "VSS VSS 0 0"]


def thresholds(corner, vdd, lib):
    """Triangle 0 -> VDD -> 0 over 40 us; input level where OUT1 crosses VDD/2."""
    d = header(corner, vdd, lib) + [
        f"VIN PADIN 0 PWL(0 0 20u {vdd} 40u 0)",
        "XI VSS PADIN VDD OUT IPAD3U_SIM",
        f"CL OUT 0 {C_IN_NET}",
        ".tran 10n 40u",
        f".meas tran trise when v(out)={vdd / 2} rise=1",
        f".meas tran tfall when v(out)={vdd / 2} fall=1",
        ".end"]
    v = run("\n".join(d) + "\n")
    vtp = v["trise"] / 20e-6 * vdd
    vtn = (40e-6 - v["tfall"]) / 20e-6 * vdd
    return vtp, vtn


def in_delay(corner, vdd, lib):
    """Pad driven by a 3 ns edge through 50 ohm; delay pad 50% -> core 50%."""
    d = header(corner, vdd, lib) + [
        f"VSRC SRC 0 PULSE(0 {vdd} 50n 3n 3n 247n 500n)",
        "RS SRC PADIN 50", "CP PADIN 0 2p",
        "XI VSS PADIN VDD OUT IPAD3U_SIM",
        f"CL OUT 0 {C_IN_NET}",
        ".tran 0.1n 1100n",
        f".meas tran tr trig v(padin) val={vdd / 2} rise=2 targ v(out) val={vdd / 2} rise=2",
        f".meas tran tf trig v(padin) val={vdd / 2} fall=2 targ v(out) val={vdd / 2} fall=2",
        ".end"]
    v = run("\n".join(d) + "\n")
    return v.get("tr"), v.get("tf")


def out_delay(corner, vdd, lib):
    """Toggle flop (D = QB) clocked at 4 MHz; QB drives the wire and OPAD02."""
    d = header(corner, vdd, lib) + [
        f"VCK CK 0 PULSE(0 {vdd} 100n 2n 2n 123n 250n)",
        f"VCLR CLRB 0 PWL(0 0 20n 0 21n {vdd})",
        "XF CK QB CLRB QB Q VSS VDD DFCL11",
        f"CW QB 0 {C_OUT_NET}",
        "XO VSS PAD QB VDD OPAD02_SIM",
        f"CB PAD 0 {C_BOARD}",
        ".tran 0.1n 1600n",
        f".meas tran tr trig v(ck) val={vdd / 2} rise=1 targ v(pad) val={vdd / 2} rise=1",
        f".meas tran tf trig v(ck) val={vdd / 2} rise=2 targ v(pad) val={vdd / 2} fall=1",
        f".meas tran slew trig v(pad) val={0.1 * vdd} rise=1 targ v(pad) val={0.9 * vdd} rise=1",
        ".end"]
    v = run("\n".join(d) + "\n")
    return v.get("tr"), v.get("tf"), v.get("slew")


def main():
    lib = pad_lib()
    pts = [(c, v) for c in CORNERS for v in VDDS]

    def one(p):
        c, v = p
        return p, thresholds(c, v, lib), in_delay(c, v, lib), out_delay(c, v, lib)

    ns = lambda x: f"{x * 1e9:6.1f}" if x is not None else "   n/a"  # noqa: E731
    print("corner  VDD   VT+   VT-  | in tpd r/f (ns) | out clk->pad r/f (ns)  pad 10-90 (ns)")
    with ThreadPoolExecutor(4) as ex:
        for (c, v), (vtp, vtn), (ir, if_), (orr, of, sl) in ex.map(one, pts):
            print(f"{c:5s} {v:4.1f}  {vtp:4.2f}  {vtn:4.2f}  | {ns(ir)} {ns(if_)}    |"
                  f" {ns(orr)} {ns(of)}          {ns(sl)}", flush=True)


if __name__ == "__main__":
    main()
