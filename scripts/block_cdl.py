#!/usr/bin/env python3
"""Routed Verilog (with power pins) -> CDL for LVS, using SCL's verilog2spice.py.

Two clean-ups run first, because verilog2spice cannot handle them:
  * escaped identifiers (e.g. backslash-u_core.sel_a [0]) are renamed to plain
    unique names (verilog2spice truncates them, merging unrelated nets);
  * pins left unconnected (e.g. outputs of CTS dummy loads) get their own net.

    python3 scripts/block_cdl.py <routed_pwr.v> <out.cdl>
"""
import os
import re
import subprocess
import sys
import tempfile

CDL = os.environ["C1D_CDL"]
V2S = os.path.join(os.environ["C1D_KLAYOUT"], "verilog2spice.py")


def cell_pins():
    pins = {}
    for m in re.finditer(r"^\.subckt\s+(\w+)\s+([^\n]*)", open(CDL).read(), re.M | re.I):
        pins[m.group(1)] = [p for p in m.group(2).split() if "=" not in p]
    return pins


def complete_pins(text, pins):
    n = 0

    def fix(m):
        nonlocal n
        cell, inst, body = m.group(1), m.group(2), m.group(3)
        if cell not in pins:
            return m.group(0)
        have = set(re.findall(r"\.(\w+)\s*\(", body))
        extra = []
        for p in pins[cell]:
            if p not in have and p not in ("VDD", "VSS"):
                n += 1
                extra.append(f".{p}(unconnected_{n})")
        if not extra:
            return m.group(0)
        sep = ",\n    " if body.strip() else ""
        return f"{cell} {inst} ({body.rstrip()}{sep}{', '.join(extra)});"

    text = re.sub(r"\b([A-Z][A-Z0-9]+)\s+(\\?\S+)\s*\((.*?)\);", fix, text, flags=re.S)
    return text, n


def plain_names(text):
    """Replace escaped identifiers (plus an optional bit select) with plain names."""
    names = {}

    def rename(m):
        key = m.group(0)
        if key not in names:
            base = re.sub(r"\W", "_", m.group(1) + (m.group(2) or "").strip())
            names[key] = f"n_{base}_{len(names)}"
        return names[key]

    return re.sub(r"\\(\S+)(\s*\[\d+\])?", rename, text), len(names)


def main():
    src, out = sys.argv[1], sys.argv[2]
    text, renamed = plain_names(open(src).read())
    text, n = complete_pins(text, cell_pins())
    with tempfile.NamedTemporaryFile("w", suffix=".v", delete=False) as f:
        f.write(text)
        tmp = f.name
    res = subprocess.run([sys.executable, V2S, "-spice", CDL, "-verilog", tmp, "-output", out,
                          "-pos_pwr", "VDD", "-neg_pwr", "VSS", "-delimiter"],
                         capture_output=True, text=True)
    os.unlink(tmp)
    errors = [l for l in res.stdout.splitlines() if "ERROR" in l]
    # point the .INCLUDE at the library CDL
    cdl = open(out).read().replace(".INCLUDE core_iolib_c1d.cdl", f".INCLUDE {CDL}")
    open(out, "w").write(cdl)
    print(f"{out}: {renamed} escaped names renamed, {n} unconnected pins tied off, "
          f"{len(errors)} converter errors")
    for e in errors[:5]:
        print(" ", e)
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
