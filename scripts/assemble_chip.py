#!/usr/bin/env python3
"""Assemble the full chip: pad frame + core block + pad wiring + power straps.

Signal wires run in the gap between the pad ring and the block, from each
pad's core pin (labelled PADn_OUT / PADn_IN in the frame) to the matching
block pin. Power straps (metal2) run from the top and bottom power pads to
the block's core ring, with via1 arrays onto the ring. Also writes the CDL
netlist of the chip for LVS.

    python3 scripts/assemble_chip.py <frame.gds> <frame.cdl> <block.gds> <block.def>
                                     <block.cdl> <out_dir> [top_cell] [silicon_no.gds]

The silicon-number GDS block from SCL is placed as issued (own cell, no
rotation or scaling) at chip_plan.SN_ORIGIN.
"""
import os
import re
import sys

BLOCK_NAME = os.environ.get("BLOCK_NAME", "ringtruth_block")

import klayout.db as db

sys.path.insert(0, os.path.dirname(__file__))
from chip_plan import BLOCK, ORIGIN, PAD_EDGE, PINS, SN_ORIGIN, STRAPS  # noqa: E402

M1, VIA1, M2 = (8, 0), (9, 0), (10, 0)
W = 3.0            # signal wire width
VIA, VIA_PITCH, VIA_ENC = 1.5, 3.0, 0.75

PAD_NET = {"ref_clk": "PAD2_OUT", "rst_n": "PAD4_OUT", "sclk": "PAD6_OUT",
           "cs_n": "PAD8_OUT", "mosi": "PAD10_OUT", "miso_n": "PAD18_IN",
           "done_n": "PAD20_IN", "obs_n": "PAD22_IN", "aux_n": "PAD24_IN"}


def def_pins(text):
    """Block pin centres (die coordinates) from the DEF PINS section."""
    pins = {}
    sec = re.search(r"^PINS.*?^END PINS", text, re.S | re.M).group(0)
    for entry in re.split(r"\n\s*-\s+", sec)[1:]:
        m = re.match(r"(\w+).*?LAYER\s+(\w+)\s+\(\s*(-?\d+)\s+(-?\d+)\s*\)\s+"
                     r"\(\s*(-?\d+)\s+(-?\d+)\s*\).*?(?:PLACED|FIXED)\s+\(\s*(-?\d+)\s+(-?\d+)\s*\)",
                     entry, re.S)
        if not m or "USE SIGNAL" not in entry:
            continue
        name, layer = m.group(1), m.group(2)
        x0, y0, x1, y1, px, py = (int(v) / 1000 for v in m.groups()[2:])
        pins[name] = (layer, ORIGIN + px + (x0 + x1) / 2, ORIGIN + py + (y0 + y1) / 2)
    return pins


def def_rings(text):
    """{net: [(y0, y1, x0, x1)]} of the horizontal metal1 ring wires (die coordinates)."""
    rings = {}
    for net in ("VDD", "VSS"):
        body = re.search(rf"^\s*-\s+{net}\b.*?;", text.split("SPECIALNETS", 1)[1], re.S | re.M).group(0)
        for w, xa, ya, xb, yb in re.findall(
                r"metal1\s+(\d+)\s+\+ SHAPE RING\s+\(\s*(\d+)\s+(\d+)\s*\)\s+\(\s*(\d+)\s+(\d+)\s*\)", body):
            w, xa, ya, xb, yb = (int(v) / 1000 for v in (w, xa, ya, xb, yb))
            if ya == yb and w > 0:
                rings.setdefault(net, []).append(
                    (ORIGIN + ya - w / 2, ORIGIN + ya + w / 2, ORIGIN + xa - w / 2, ORIGIN + xb + w / 2))
    return rings


def via_array(box):
    """via1 cuts inside box, keeping VIA_ENC to every edge."""
    cuts = []
    nx = int((box.width() - 2 * VIA_ENC - VIA) // VIA_PITCH) + 1
    ny = int((box.height() - 2 * VIA_ENC - VIA) // VIA_PITCH) + 1
    x0 = box.left + (box.width() - (nx - 1) * VIA_PITCH - VIA) / 2
    y0 = box.bottom + (box.height() - (ny - 1) * VIA_PITCH - VIA) / 2
    for i in range(nx):
        for j in range(ny):
            x, y = snap(x0 + i * VIA_PITCH), snap(y0 + j * VIA_PITCH)
            cuts.append(db.DBox(x, y, x + VIA, y + VIA))
    return cuts


def snap(v, g=0.005):
    return round(round(v / g) * g, 3)


def wire(points, width=W):
    return db.DPath([db.DPoint(*p) for p in points], width, width / 2, width / 2).polygon()


def main():
    frame_gds, frame_cdl, block_gds, block_def, block_cdl, out = sys.argv[1:7]
    top_name = sys.argv[7] if len(sys.argv) > 7 else "OS0000"
    sn_gds = sys.argv[8] if len(sys.argv) > 8 else None
    os.makedirs(out, exist_ok=True)

    ly = db.Layout()
    ly.read(frame_gds)
    frame = ly.top_cell()
    frame_name = os.environ.get("FRAME_NAME", frame.name)   # optional new name for the customised frame
    old_frame = frame.name
    frame.name = frame_name
    ly.read(block_gds)
    block = ly.cell(BLOCK_NAME)
    top = ly.create_cell(top_name)
    top.insert(db.DCellInstArray(frame.cell_index(), db.DTrans()))
    top.insert(db.DCellInstArray(block.cell_index(), db.DTrans(ORIGIN, ORIGIN)))
    if sn_gds:
        before = {c.cell_index() for c in ly.each_cell()}
        ly.read(sn_gds)
        sn = [c for c in ly.top_cells() if c.cell_index() not in before]
        assert len(sn) == 1, "silicon-number GDS must have one top cell"
        top.insert(db.DCellInstArray(sn[0].cell_index(), db.DTrans(*SN_ORIGIN)))

    labels = {}
    for s in frame.shapes(ly.layer(10, 7)).each():
        if s.is_text():
            labels[s.text_string] = (s.text_dpos.x, s.text_dpos.y) if hasattr(s, "text_dpos") \
                else (s.text_pos.x * ly.dbu, s.text_pos.y * ly.dbu)

    # Chip pins: the frame's bond-pad and supply labels, repeated in the top cell.
    for li in ly.layer_indexes():
        for s in frame.shapes(li).each():
            if s.is_text() and re.fullmatch(r"PAD\d+|VDD|VSS", s.text_string):
                txt = s.text.dup()
                txt.x, txt.y = (round(v / 5) * 5 for v in (txt.x, txt.y))  # 5 nm grid
                top.shapes(li).insert(txt)

    deftext = open(block_def).read()
    bpins = def_pins(deftext)
    shapes = {k: [] for k in (M1, VIA1, M2)}
    lo_gap = (PAD_EDGE + ORIGIN) / 2
    hi_gap = 4000 - lo_gap
    block_hi = ORIGIN + BLOCK

    for pin, net in PAD_NET.items():
        layer, bx, by = bpins[pin]
        px, py = labels[net]
        edge = PINS[pin][0]
        if edge == "bottom":
            shapes[M2].append(wire([(px, PAD_EDGE - 2), (px, lo_gap), (bx, lo_gap), (bx, ORIGIN + 1.5)]))
        elif edge == "top":
            ext = 4000 - PAD_EDGE
            shapes[M2].append(wire([(px, ext + 2), (px, hi_gap), (bx, hi_gap), (bx, block_hi - 1.5)]))
        else:  # right side: metal2 from the pad, via, metal1 into the block
            ext = 4000 - PAD_EDGE
            xm = snap((block_hi + ext) / 2)
            shapes[M2].append(wire([(ext + 2, py), (xm, py), (xm, by)]))
            shapes[M2].append(db.DPolygon(db.DBox(xm - 2.25, by - 2.25, xm + 2.25, by + 2.25)))
            shapes[VIA1].append(db.DPolygon(db.DBox(xm - 0.75, by - 0.75, xm + 0.75, by + 0.75)))
            shapes[M1].append(db.DPolygon(db.DBox(xm - 2.25, by - 2.25, xm + 2.25, by + 2.25)))
            shapes[M1].append(wire([(xm, by), (block_hi - 1.5, by)]))

    rings = def_rings(deftext)
    for edge, net, x0, x1 in STRAPS:
        ring = sorted(rings[net])
        ry0, ry1, rx0, rx1 = ring[0] if edge == "bottom" else ring[-1]
        if edge == "bottom":
            strap = db.DBox(x0, PAD_EDGE - 2, x1, ry1)
        else:
            strap = db.DBox(x0, ry0, x1, 4000 - PAD_EDGE + 2)
        shapes[M2].append(db.DPolygon(strap))
        for cut in via_array(db.DBox(x0, ry0, x1, ry1)):
            shapes[VIA1].append(db.DPolygon(cut))

    for ld, polys in shapes.items():
        li = ly.layer(*ld)
        reg = db.Region()
        for p in polys:
            reg.insert(p.to_itype(ly.dbu))
        top.shapes(li).insert(reg.merged())

    gds = os.path.join(out, f"{top_name}.gds")
    ly.write(gds, db.SaveLayoutOptions())
    write_cdl(frame_cdl, block_cdl, os.path.join(out, f"{top_name}.cdl"), top_name,
              old_frame, frame_name)
    print(f"wrote {gds}")


INCLUDE = re.compile(r"^\.include\s+(\S+)\s*$", re.M | re.I)
SUBCKT = re.compile(r"^\.subckt\s+(\S+).*?^\.ends\b[^\n]*\n?", re.M | re.I | re.S)


def merged_library(paths):
    """Cell subcircuits from several library CDLs; the first definition of a cell wins
    (the pad library comes first, matching the frame-level LVS)."""
    seen, out = set(), []
    for path in paths:
        for m in SUBCKT.finditer(open(path).read()):
            if m.group(1).upper() not in seen:
                seen.add(m.group(1).upper())
                out.append(m.group(0).rstrip() + "\n")
    return "".join(out)


def write_cdl(frame_cdl, block_cdl, dst, top_name, old_frame="frame4mmx4mm", frame_name="frame4mmx4mm"):
    ftext, btext = open(frame_cdl).read(), open(block_cdl).read()
    ftext = re.sub(rf"(?im)^(\.(?:SUBCKT|ENDS)\s+){old_frame}\b", rf"\g<1>{frame_name}", ftext)
    libs = INCLUDE.findall(ftext) + INCLUDE.findall(btext)
    fports = re.search(r"^\.SUBCKT\s+\S+\s+(.*)$", ftext, re.M | re.I).group(1).split()
    bports = re.search(rf"^\.SUBCKT\s+{BLOCK_NAME}\s+(.*)$", btext, re.M | re.I).group(1).split()
    net_of = {v: k for k, v in PAD_NET.items()}
    frame_nets = [net_of.get(p, p) for p in fports]
    pads = [f"PAD{i}" for i in range(1, 33)]
    top = [f".SUBCKT {top_name} {' '.join(pads)} VDD VSS",
           f"Xframe {' '.join(frame_nets)} {frame_name}",
           f"Xcore {' '.join(bports)} {BLOCK_NAME}",
           ".ENDS"]
    body = lambda text: INCLUDE.sub("", text).strip()
    open(dst, "w").write("\n\n".join([merged_library(libs), body(ftext), body(btext),
                                       "\n".join(top)]) + "\n")

if __name__ == "__main__":
    main()
