#!/usr/bin/env python3
"""Pre-layout frequency vs chain length for each Bank A cell type (typical, 5 V)."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from ro_sim import simulate

CASES = [("INVR01", n) for n in (20, 40, 60)] + [("INVR04", n) for n in (20, 40)] + \
        [("NND201", n) for n in (20, 40)] + [("NOR201", n) for n in (20, 40)] + \
        [("DELBUF", n) for n in (10, 20)] + [("XNR201", n) for n in (10, 20)] + \
        [("MX2101", n) for n in (10, 20)]

with ThreadPoolExecutor(2) as ex:
    res = list(ex.map(lambda c: simulate(*c), CASES))
for (cell, n), f in zip(CASES, res):
    if f is None:
        print(f"{cell:7s} n={n:3d}  no result")
        continue
    per_stage = 1e3 / (2 * (n + 1) * f)
    print(f"{cell:7s} n={n:3d}  {f:7.2f} MHz   ~{per_stage:5.0f} ps/stage", flush=True)
