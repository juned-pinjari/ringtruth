#!/usr/bin/env python3
"""Routed DEF -> GDS with the real C1D cell layouts (KLayout).

    python3 scripts/def2gds.py <design.def> <out.gds>
"""
import os
import sys

import klayout.db as db

SCL = os.environ["SCL"]
LEF = f"{SCL}/digital_c1d/lef"
GDS = f"{SCL}/digital_c1d/gds"
MAP = f"{SCL}/libs.tech/klayout/tech/scl_c1d.map"


def main():
    def_path, out = sys.argv[1], sys.argv[2]
    cfg = db.LEFDEFReaderConfiguration()
    cfg.lef_files = [f"{LEF}/tech_c1d.lef", f"{LEF}/core_c1d.lef", f"{LEF}/io_c1d.lef"]
    cfg.macro_layout_files = [f"{GDS}/core_c1d.gds", f"{GDS}/io_c1d.gds"]
    cfg.map_file = MAP
    cfg.produce_pins = True
    cfg.produce_labels = True
    cfg.produce_obstructions = False
    cfg.produce_blockages = False
    cfg.produce_cell_outlines = False
    cfg.produce_regions = False
    cfg.produce_via_geometry = True
    cfg.separate_groups = False

    opt = db.LoadLayoutOptions()
    opt.lefdef_config = cfg
    lay = db.Layout()
    lay.read(def_path, opt)

    # Keep only layers that exist in the process (drop DEF bookkeeping layers).
    for li in list(lay.layer_indexes()):
        info = lay.get_info(li)
        if info.layer < 0 or info.name and info.layer < 0:
            lay.delete_layer(li)
    lay.write(out)
    print(f"{out}: top {lay.top_cell().name}, {lay.cells()} cells")


if __name__ == "__main__":
    main()
