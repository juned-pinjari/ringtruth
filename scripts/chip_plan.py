#!/usr/bin/env python3
"""Floorplan of the full chip: the core block inside the 4x4 mm frame.

Shared by the block P&R (pin positions, keep-out areas for the power straps)
and by scripts/assemble_chip.py.

    python3 scripts/chip_plan.py <pins.tcl>      write OpenROAD pin/keep-out commands
"""
import sys

BLOCK = 3300.0           # block size (um)
ORIGIN = 350.0           # block lower-left corner in the die
PAD_EDGE = 304.9         # core-side edge of the pad ring

# block pin -> (edge, layer, position along the edge in block coordinates)
# Positions are the pad core pins (frame labels PADn_OUT / PADn_IN) minus ORIGIN;
# top-side pads are numbered right to left.
# Bottom/top pins sit under their pad's core pin; CS_N's pad lies beyond the
# block's right edge, so its wire jogs in the gap. MOSI comes from the right
# side and enters on metal1 between two cell rows (clear of the rail stripes).
PINS = {
    "ref_clk": ("bottom", "metal2", 925.65 - ORIGIN),
    "rst_n":   ("bottom", "metal2", 1975.65 - ORIGIN),
    "sclk":    ("bottom", "metal2", 3025.65 - ORIGIN),
    "cs_n":    ("bottom", "metal2", 3250.0),
    "mosi":    ("right",  "metal1", 526.6),
    "miso_n":  ("top",    "metal2", 3333.65 - ORIGIN),
    "done_n":  ("top",    "metal2", 2283.65 - ORIGIN),
    "obs_n":   ("top",    "metal2", 1233.65 - ORIGIN),
    "aux_n":   ("top",    "metal2", 533.65 - ORIGIN),
}

# Power straps (metal2, die x range) from the top and bottom power pads to
# the block's core ring. The side power pads are joined to these through the
# frame's own supply rings.
STRAPS = [
    ("bottom", "VSS", 1420.0, 1530.0),
    ("bottom", "VDD", 2470.0, 2555.0),
    ("top",    "VDD", 1420.0, 1505.0),
    ("top",    "VSS", 2470.0, 2580.0),
]


# SCL silicon-number block (270 x 60 um), placed as issued in the block's top
# channel (above the last cell row, below the core ring), clear of the top pins
# and straps. Routing keeps SN_MARGIN away from it.
SN_ORIGIN = (1700.0, 3490.0)
SN_SIZE = (270.0, 60.0)
SN_MARGIN = 15.0


def sn_keepout():
    """Routing keep-out around the silicon-number block, in block coordinates."""
    x0, y0 = SN_ORIGIN[0] - ORIGIN - SN_MARGIN, SN_ORIGIN[1] - ORIGIN - SN_MARGIN
    return x0, y0, x0 + SN_SIZE[0] + 2 * SN_MARGIN, y0 + SN_SIZE[1] + 2 * SN_MARGIN


def pins_tcl():
    out = []
    for name, (edge, layer, pos) in PINS.items():
        x, y = {"bottom": (pos, 0), "top": (pos, BLOCK),
                "left": (0, pos), "right": (BLOCK, pos)}[edge]
        out.append(f"place_pin -pin_name {name} -layer {layer} -location {{{x:.2f} {y:.2f}}} "
                   f"-pin_size {{3.0 3.0}} -force_to_die_boundary")
    for edge, net, x0, x1 in STRAPS:
        out.append(f"lappend strap_keepout {{{edge} {net} {x0 - ORIGIN - 2:.2f} {x1 - ORIGIN + 2:.2f}}}")
    x0, y0, x1, y1 = sn_keepout()
    out.append("set um [ord::microns_to_dbu 1.0]")
    out.append("foreach l {metal1 via1 metal2} {")
    out.append("    odb::dbObstruction_create [ord::get_db_block] [[ord::get_db_tech] findLayer $l] "
               f"[expr {{int({x0:.3f} * $um)}}] [expr {{int({y0:.3f} * $um)}}] "
               f"[expr {{int({x1:.3f} * $um)}}] [expr {{int({y1:.3f} * $um)}}]")
    out.append("}")
    out.append('puts "Silicon-number keep-out: ' + f'{x0:.1f} {y0:.1f} {x1:.1f} {y1:.1f}"')
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    open(sys.argv[1], "w").write(pins_tcl())
