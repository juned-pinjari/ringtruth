#!/usr/bin/env python3
"""Make a router-only copy of a cell LEF with every RECT on the 5 nm grid.

Some C1D cell LEFs have off-grid shapes, which OpenROAD's detailed router
rejects (DRT-0416). Pin shapes are snapped inward (never larger than the
real metal); OBS shapes are snapped outward (blockage never smaller).
Only the LEF abstract changes; cell GDS, CDL and Liberty are untouched.

    python3 scripts/fix_lef_grid.py <in.lef> <out.lef>
"""
import math
import re
import sys

GRID = 5  # nm


def snap(rect, inward):
    x0, y0, x1, y1 = (round(float(v) * 1000) for v in rect)
    lo = (lambda v: math.ceil(v / GRID) * GRID) if inward else (lambda v: math.floor(v / GRID) * GRID)
    hi = (lambda v: math.floor(v / GRID) * GRID) if inward else (lambda v: math.ceil(v / GRID) * GRID)
    a, b, c, d = lo(min(x0, x1)), lo(min(y0, y1)), hi(max(x0, x1)), hi(max(y0, y1))
    if c <= a or d <= b:  # pin too thin to shrink: keep the nearest on-grid shape
        a, b, c, d = (math.floor(min(x0, x1) / GRID) * GRID, math.floor(min(y0, y1) / GRID) * GRID,
                      math.ceil(max(x0, x1) / GRID) * GRID, math.ceil(max(y0, y1) / GRID) * GRID)
    return " ".join(f"{v / 1000:.3f}" for v in (a, b, c, d))


def main():
    src, dst = sys.argv[1], sys.argv[2]
    out, in_obs, changed = [], False, 0
    rect_re = re.compile(r"(RECT\s+)([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)")
    for line in open(src):
        tokens = line.split()
        if tokens:
            key = tokens[0].upper()
            if key == "OBS":
                in_obs = True
            elif key in ("PIN", "MACRO") or (key == "END" and len(tokens) == 1):
                in_obs = False
        m = rect_re.search(line)
        if m:
            new = snap(m.groups()[1:], inward=not in_obs)
            old = " ".join(m.groups()[1:])
            if [round(float(v) * 1000) for v in old.split()] != [round(float(v) * 1000) for v in new.split()]:
                changed += 1
            line = line[:m.start()] + m.group(1) + new + line[m.end():]
        out.append(line)
    open(dst, "w").writelines(out)
    print(f"{changed} rects snapped -> {dst}")


if __name__ == "__main__":
    main()
