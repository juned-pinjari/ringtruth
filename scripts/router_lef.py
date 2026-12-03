#!/usr/bin/env python3
"""Build the router-only cell LEF from the C1D cell LEF + cell GDS.

The C1D cell abstracts don't match the cell layouts well enough for routing
on two metals, so for every cell this rebuilds the metal view from the GDS:

  * Signal pins: all metal1/metal2 electrically connected to the pin inside
    the cell (through via1) is pin geometry. SCL's LEF draws much of it as
    OBS, which walls the pin in once vias on the pin itself are forbidden.
  * Metal1/metal2 OBS: all other cell metal (power metal included), so the
    router never shorts to metal missing from the original abstract.
  * Via1 OBS from contacts and poly, matching SCL's DRC deck. TritonRoute
    keeps the via1 cut spacing (1.5 um) to via1 blockages, so:
      - contacts are blocked as drawn: no via on or within 1.5 um of a
        contact (rule 9.3.1);
      - poly is blocked shrunk by 0.3 um, which keeps vias 1.2 um from poly
        edges (rule 9.4.1), with a hole at a pin wherever a via fits fully
        inside poly and clear of contacts. Some input pins (e.g. DFPR11 C)
        have no other legal access. Rule 9's written note forbids vias over
        poly; the deck allows a via fully inside poly. Raised with SCL.

Pin and power PORT rectangles from the original LEF are kept as they are.
Only the LEF abstract changes; cell GDS, CDL and Liberty are untouched.

    python3 scripts/router_lef.py <on-grid cell.lef> <cells.gds> <out.lef>
"""
import math
import re
import sys

import klayout.db as db

GRID = 0.005
METALS = {"metal1": (8, 0), "metal2": (10, 0)}
VIA, CONTACT, POLY, DIFF = (9, 0), (7, 0), (4, 0), (2, 0)
# DIFF_EDGES=1: also block via1 along diffusion edges (SCL guideline 6:
# no via straddling a diffusion edge). The router keeps cut spacing to the
# blockage, so vias end up fully on or fully off diffusion.
import os
DIFF_EDGES = os.environ.get("DIFF_EDGES", "0") == "1"
RECT = re.compile(r"RECT\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)")


def snap_out(box, dbu):
    lo = lambda v: math.floor(v * dbu / GRID + 1e-9) * GRID
    hi = lambda v: math.ceil(v * dbu / GRID - 1e-9) * GRID
    return lo(box.left), lo(box.bottom), hi(box.right), hi(box.top)


def boxes(region, dbu):
    out = []
    for poly in region.merged().each():
        for trap in poly.decompose_trapezoids(1):
            out.append(snap_out(trap.bbox(), dbu))
    return out


def rects(text, layer):
    """RECTs on one layer inside a LEF fragment."""
    out, cur = [], None
    for line in text.splitlines():
        lm = re.search(r"LAYER\s+(\w+)", line)
        if lm:
            cur = lm.group(1)
        r = RECT.search(line)
        if r and cur == layer:
            out.append(tuple(map(float, r.groups())))
    return out


def region(rect_list, dbu):
    r = db.Region()
    for x0, y0, x1, y1 in rect_list:
        r.insert(db.DBox(x0, y0, x1, y1).to_itype(dbu))
    return r.merged()


def pin_bodies(body):
    """{pin: (text, is_power)} for every PIN block of a macro."""
    out = {}
    for pm in re.finditer(r"PIN\s+(\w+)(.*?)END\s+\1\b", body, re.S):
        out[pm.group(1)] = (pm.group(2), bool(re.search(r"USE\s+(POWER|GROUND)", pm.group(2))))
    return out


def connected(seed, metal, via):
    """Grow {layer: region} through via1 until it stops changing."""
    net = {k: metal[k].interacting(seed[k]) for k in METALS}
    while True:
        v = via.interacting(net["metal1"]) + via.interacting(net["metal2"])
        grown = {k: (metal[k].interacting(v) + net[k]).merged() for k in METALS}
        if all(grown[k].area() == net[k].area() for k in METALS):
            return grown
        net = grown


def poly_blockage(poly, contact, pins, dbu):
    """Poly shrunk by 0.3 um, with holes where a via fits inside poly on a pin."""
    um = lambda v: int(round(v / dbu))
    block = poly.sized(-um(0.3))
    for text, power in pins.values():
        if power:
            continue
        for x0, y0, x1, y1 in rects(text, "metal1"):
            # candidate via centres keep 0.5 um metal1 enclosure inside the pin
            for cx in frange(x0 + 1.25, x1 - 1.25):
                for cy in frange(y0 + 1.25, y1 - 1.25):
                    via = db.Region(db.DBox(cx - 0.75, cy - 0.75, cx + 0.75, cy + 0.75).to_itype(dbu))
                    if (via - poly).is_empty() and (via & contact.sized(um(1.5) - 1)).is_empty():
                        r = 0.75 + 1.5
                        block -= db.Region(db.DBox(cx - r, cy - r, cx + r, cy + r).to_itype(dbu))
    return block


def frange(lo, hi, step=0.25):
    v = lo
    while v <= hi + 1e-9:
        yield round(v, 3)
        v += step


def rebuild(name, body, layout):
    dbu = layout.dbu
    cell = layout.cell(name)
    reg = lambda ld: db.Region(cell.begin_shapes_rec(layout.layer(*ld))).merged()
    metal = {k: reg(ld) for k, ld in METALS.items()}
    via = reg(VIA)
    pins = pin_bodies(body)

    pin_metal, all_pin = {}, {k: db.Region() for k in METALS}
    for pin, (text, power) in pins.items():
        seed = {k: region(rects(text, k), dbu) for k in METALS}
        net = connected(seed, metal, via)
        for k in METALS:
            all_pin[k] += net[k] if not power else seed[k]
        if not power:
            pin_metal[pin] = net

    fmt = lambda bx: "".join(f"        RECT {x0:.3f} {y0:.3f} {x1:.3f} {y1:.3f} ;\n" for x0, y0, x1, y1 in bx)

    # Signal pins: original PORT plus the connected cell metal.
    for pin, net in pin_metal.items():
        extra = "".join(f"      LAYER {k} ;\n{fmt(boxes(net[k], dbu))}" for k in METALS if not net[k].is_empty())
        body = re.sub(rf"(PIN\s+{pin}\b.*?PORT\s*\n)", lambda o: o.group(1) + extra, body, count=1, flags=re.S)

    # OBS: remaining metal on both layers, plus contacts and poly for via1.
    obs_text = re.search(r"\bOBS\b(.*?)\n\s*END\b", body, re.S)
    old_obs = obs_text.group(1) if obs_text else ""
    obs = ""
    for k in METALS:
        rest = (metal[k] + region(rects(old_obs, k), dbu)).merged() - all_pin[k].merged()
        if not rest.is_empty():
            obs += f"      LAYER {k} ;\n{fmt(boxes(rest, dbu))}"
    via_block = (reg(CONTACT) + poly_blockage(reg(POLY), reg(CONTACT), pins, dbu)
                 + region(rects(old_obs, "via1"), dbu)) & db.Region(cell.bbox())
    if DIFF_EDGES:
        diff = reg(DIFF)
        via_block += (diff - diff.sized(-int(round(0.005 / dbu)))) & db.Region(cell.bbox())
    if not via_block.is_empty():
        obs += f"      LAYER via1 ;\n{fmt(boxes(via_block, dbu))}"

    body = re.sub(r"\n\s*OBS\b.*?\n\s*END\b[^\n]*", "", body, count=1, flags=re.S)
    body = body.rstrip() + f"\n  OBS\n{obs}  END\n"
    return body


def main():
    lef_in, gds, lef_out = sys.argv[1:4]
    layout = db.Layout()
    layout.read(gds)
    count = 0

    def patch(m):
        nonlocal count
        name, body = m.group(1), m.group(2)
        if layout.cell(name) is None or name.startswith("FILLER"):
            return m.group(0)
        count += 1
        return f"macro {name}{rebuild(name, body, layout)}\nEND {name}"

    text = re.sub(r"macro\s+(\w+)(.*?)END\s+\1\b", patch, open(lef_in).read(), flags=re.S | re.I)
    open(lef_out, "w").write(text)
    print(f"{count} cells rebuilt -> {lef_out}")


if __name__ == "__main__":
    main()
