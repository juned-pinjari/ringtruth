#!/usr/bin/env python3
"""Replace fillers whose metal1 rails would touch signal routing.

Fillers are inserted after routing, so a signal wire crossing a filler gap
lands on the filler's rail metal. Those fillers are swapped for a copy
without metal1 (RT_<name>_NR); the rows stay powered through the followpin
stripes, and the well/implant layers stay continuous.

    python3 scripts/fix_fillers.py <in.gds> <out.gds> [--remove]

--remove deletes those fillers instead (no custom cells; the gaps stay empty).
"""
import sys

import klayout.db as db

M1 = (8, 0)
SPACE = 1.5      # metal1 spacing (um)
SIGNAL_MAX = 5.0 # routed paths narrower than this are signal wires


def main():
    src, dst = sys.argv[1:3]
    remove = "--remove" in sys.argv[3:]
    ly = db.Layout()
    ly.read(src)
    top = ly.top_cell()
    m1 = ly.layer(*M1)
    um = lambda v: int(round(v / ly.dbu))

    signal = db.Region()
    for s in top.shapes(m1).each():
        if s.is_path() and s.path.width < um(SIGNAL_MAX):
            signal.insert(s.polygon)
    for inst in top.each_inst():
        if inst.cell.name.startswith("VIA"):
            signal += db.Region(inst.cell.begin_shapes_rec(m1)).transformed(inst.cplx_trans)
    near = signal.merged().sized(um(SPACE) - 1)

    variants, swapped = {}, 0
    for inst in list(top.each_inst()):
        name = inst.cell.name
        if not name.startswith("FILLER"):
            continue
        rails = db.Region(inst.cell.begin_shapes_rec(m1)).transformed(inst.cplx_trans)
        if (rails & near).is_empty():
            continue
        if remove:
            inst.delete()
            swapped += 1
            continue
        if name not in variants:
            nr = ly.create_cell(f"RT_{name}_NR")
            nr.copy_shapes(inst.cell)
            nr.shapes(m1).clear()
            variants[name] = nr.cell_index()
        inst.cell_index = variants[name]
        swapped += 1

    ly.write(dst)
    what = "removed" if remove else "swapped for rail-less copies"
    print(f"{dst}: {swapped} fillers {what}")


if __name__ == "__main__":
    main()
