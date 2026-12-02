#!/usr/bin/env python3
"""STA (Liberty, pre-layout) frequency of each Bank A ring, via OpenSTA in docker."""
import csv
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMAGE = os.environ.get("OPENLANE_IMAGE", "efabless/openlane:2023.07.19")
LIB = Path(os.environ["C1D_LIB"])


def loop(top, netlist, slew):
    env = {"LIB": str(LIB), "NETLIST": str(netlist), "TOP": top, "SLEW": f"{slew:.4f}"}
    cmd = ["docker", "run", "--rm", "-v", f"{ROOT}:{ROOT}", "-v", f"{LIB.parent}:{LIB.parent}"]
    for k, v in env.items():
        cmd += ["-e", f"{k}={v}"]
    cmd += [IMAGE, "sta", "-exit", str(ROOT / "sta/ro_sta.tcl")]
    out = subprocess.run(cmd, capture_output=True, text=True).stdout
    res = {}
    for edge, block in re.findall(r"EDGE (\w+)\n(.*?)(?=EDGE |\Z)", out, re.S):
        arr = re.search(r"([\d.]+)\s+data arrival time", block)
        slews = re.findall(r"^\s*([\d.]+)\s+[\d.]+\s+[\d.]+\s+[\^v]\s+loop_out", block, re.M)
        res[edge] = (float(arr.group(1)), float(slews[-1]) if slews else slew)
    return res


def main():
    rows = list(csv.DictReader(open(ROOT / "rtl/ro/ro_table.csv")))
    out = []
    for r in rows:
        top = f"{r['ro']}_open"
        netlist = ROOT / f"sta/ro_open/{top}.v"
        slew = 1.0
        for _ in range(3):  # make input slew match output slew
            res = loop(top, netlist, slew)
            slew = (res["rise"][1] + res["fall"][1]) / 2
        period = res["rise"][0] + res["fall"][0]
        f = 1e3 / period
        out.append({**r, "sta_period_ns": f"{period:.3f}", "sta_mhz": f"{f:.2f}"})
        print(f"{r['ro']}  {r['cell']:7s} x{r['stages']:>3}  STA {f:7.2f} MHz")
    with open(ROOT / "data/sta_prelayout.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)


if __name__ == "__main__":
    main()
