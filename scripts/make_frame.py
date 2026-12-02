#!/usr/bin/env python3
"""Build the RingTruth pad frame from SCL's stock 3x3 mm frame.

Swaps the pads listed in PAD_MAPS[size] for other SCL I/O cells. Each new pad uses the
same placement as the stock pad it replaces; all C1D pad cells have their
bond opening (layer 11) at the same offset, so openings stay where the
bonding diagram expects them. Writes a GDS and a matching CDL for LVS.

    python3 scripts/make_frame.py <out_dir> [3|4]      (die size in mm, default 4)
"""
import os
import re
import sys
from pathlib import Path

import klayout.db as db

# die size -> {pad number: (cell, signal)}
PAD_MAPS = {
    3: {2: ("IPAD3U", "REF_CLK"), 4: ("IPAD3U", "RST_N"), 6: ("IPAD3U", "SCLK"),
        8: ("IPAD3U", "CS_N"), 10: ("IPAD3U", "MOSI"), 12: ("OPAD02", "MISO"),
        14: ("OPAD02", "DONE"), 16: ("OPAD02", "OBS_OUT"), 18: ("OPAD02", "AUX_OUT")},
    4: {2: ("IPAD3U", "REF_CLK"), 4: ("IPAD3U", "RST_N"), 6: ("IPAD3U", "SCLK"),
        8: ("IPAD3U", "CS_N"), 10: ("IPAD3U", "MOSI"), 18: ("OPAD02", "MISO"),
        20: ("OPAD02", "DONE"), 22: ("OPAD02", "OBS_OUT"), 24: ("OPAD02", "AUX_OUT")},
}
SIZE = int(sys.argv[2]) if len(sys.argv) > 2 else 4
FRAME = f"frame{SIZE}mmx{SIZE}mm"
PADS = PAD_MAPS[SIZE]
LABEL_LAYER = (10, 7)   # metal2 label


def main():
    frames = Path(os.environ["C1D_FRAMES"])
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)

    lay = db.Layout()
    lay.read(str(frames / f"pad_frame_gds/{FRAME}.gds"))
    io = db.Layout()
    io.read(str(frames / "klayout/gds/io_pad_c1d.gds"))
    top = lay.cell(FRAME)
    lbl = lay.layer(*LABEL_LAYER)

    # Find the stock pad under each PADn label.
    labels = {}
    for s in top.shapes(lbl).each():
        if s.is_text():
            labels[s.text_string] = s.text_pos
    insts = list(top.each_inst())

    def pad_at(point):
        for inst in insts:
            if inst.bbox().contains(point) and lay.cell(inst.cell_index).name in ("IPAD00", "AIPAD00"):
                return inst
        raise RuntimeError(f"no pad under {point}")

    new_cells, swapped = {}, {}
    for n, (cell, _) in PADS.items():
        inst = pad_at(labels[f"PAD{n}"])
        swapped[n] = inst
        if cell not in new_cells:
            target = lay.cell(cell) or lay.create_cell(cell)
            if target.is_empty():
                target.copy_tree(io.cell(cell))
            new_cells[cell] = target.cell_index()
        inst.cell_index = new_cells[cell]

    # Drop core-side labels of swapped stock pads (their metal moved).
    for s in list(top.shapes(lbl).each()):
        if s.is_text() and re.fullmatch(r"PAD(\d+)_OUT", s.text_string):
            if int(s.text_string[3:-4]) in PADS:
                top.shapes(lbl).erase(s)

    # Label the core-side pin of each new pad so frame-only LVS sees it.
    pins = core_pins(Path(os.environ["C1D_LEF"]) / "io_c1d.lef")
    for n, (cell, _) in PADS.items():
        inst = swapped[n]
        pin, (x, y) = pins[cell]
        net = f"PAD{n}_OUT" if cell.startswith("IPAD") else f"PAD{n}_IN"
        pos = inst.dcplx_trans * db.DPoint(x, y)
        top.shapes(lbl).insert(db.DText(net, db.DTrans(pos.x, pos.y)))

    lay.write(str(out / f"{FRAME}_rt.gds"))
    write_cdl(frames / f"pad_frame_cdl/{FRAME}.cdl", out / f"{FRAME}_rt.cdl", frames)
    print(f"wrote {out}/{FRAME}_rt.gds and .cdl")


def core_pins(lef_path):
    """Centre of the core-side metal2 rect (the one touching y = 0) of each pad."""
    txt = lef_path.read_text()
    out = {}
    for cell, pin in (("IPAD3U", "OUT1"), ("OPAD02", "IN1")):
        body = re.search(rf"MACRO\s+{cell}\b(.*?)END\s+{cell}", txt, re.S | re.I).group(1)
        pbody = re.search(rf"PIN\s+{pin}\b(.*?)END\s+{pin}", body, re.S).group(1)
        rects = [tuple(map(float, r)) for r in
                 re.findall(r"RECT\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)", pbody)]
        x0, y0, x1, y1 = min(rects, key=lambda r: min(r[1], r[3]))
        out[cell] = (pin, ((x0 + x1) / 2, min(y0, y1) + 1.0))
    return out


def write_cdl(src, dst, frames):
    """Stock frame CDL with the swapped pads replaced."""
    lines = []
    for line in src.read_text().splitlines():
        m = re.match(r"\s*x(\d+)\s+VSS\s+PAD(\d+)\s", line)
        if m and int(m.group(2)) in PADS and int(m.group(1)) == int(m.group(2)):
            n = int(m.group(2))
            cell, _ = PADS[n]
            if cell.startswith("IPAD"):
                line = f"x{n} VSS PAD{n} VDD PAD{n}_OUT {cell}"
            else:
                line = f"x{n} VSS PAD{n} PAD{n}_IN VDD {cell}"
        if line.startswith(".SUBCKT"):
            extra = [f"PAD{n}_IN" for n, (c, _) in PADS.items() if c.startswith("OPAD")]
            ins = [f"PAD{n}_OUT" for n, (c, _) in PADS.items() if c.startswith("IPAD")]
            have = line.split()
            line += "".join(f" {p}" for p in ins + extra if p not in have)
        if line.startswith(".include"):
            line = f".include {frames}/klayout/lvs_cdl/io_pad_c1d.cdl"
        lines.append(line)
    dst.write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
