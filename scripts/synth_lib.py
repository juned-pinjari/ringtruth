#!/usr/bin/env python3
"""Copy of the C1D Liberty with dont_use on cells the flow must not pick.

    python3 scripts/synth_lib.py <in.lib> <out.lib>
"""
import re
import sys

DONT_USE = [
    # not multiples of the 4.2 um site, tri-states, tie and pad-driver cells
    "MX2101", "MX201B", "TBUF01", "TINV01", "VDDCON", "VSSCON", "PDDR02", "PDDR04",
    # 5+ input gates: some pins have no legal router access on 2 metals
    "AND501", "AND601", "AND701", "AND801", "NND501", "NND601", "NND701",
    "NOR501", "NOR601", "NOR701", "NOR801", "OR5101", "OR7101", "OR8101",
    # pins the router cannot reach on 2 metals (found by scripts/pnr_iterate.py)
    "AOI401", "NND300", "OR3101", "NND401", "MX4122", "ADNR01", "DFPR11", "DFPC11",
]

src, dst = sys.argv[1], sys.argv[2]
text = open(src).read()
for cell in DONT_USE:
    text, n = re.subn(rf'(cell\s*\(\s*"?{cell}"?\s*\)\s*\{{)', r"\1\n    dont_use : true ;", text)
    if n != 1:
        sys.exit(f"{cell}: found {n} times")
open(dst, "w").write(text)
print(f"dont_use on {len(DONT_USE)} cells -> {dst}")
