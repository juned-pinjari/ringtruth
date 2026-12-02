#!/usr/bin/env python3
"""Check SCL's mandatory via rule, which the DRC deck does not test:
no via1 over a contact or over poly. Also reports via1 within 1.2 um of poly.

    python3 scripts/check_vias.py <layout.gds> [top_cell]
"""
import sys

import klayout.db as db

lay = db.Layout()
lay.read(sys.argv[1])
top = lay.cell(sys.argv[2]) if len(sys.argv) > 2 else lay.top_cell()
reg = lambda ld: db.Region(top.begin_shapes_rec(lay.layer(*ld))).merged()
via, contact, poly = reg((9, 0)), reg((7, 0)), reg((4, 0))
um = lambda v: int(round(v / lay.dbu))

over_contact = via.interacting(contact)
over_poly = via.interacting(poly)
near_poly = via.interacting(poly.sized(um(1.2) - 1)) - over_poly
print(f"vias: {via.count()}  over contact: {over_contact.count()}  "
      f"over poly: {over_poly.count()}  within 1.2 um of poly: {near_poly.count()}")
for name, r in (("over contact", over_contact), ("over poly", over_poly), ("near poly", near_poly)):
    for p in list(r.each())[:3]:
        print(f"  {name}: {p.bbox().to_dtype(lay.dbu)}")
sys.exit(1 if over_contact.count() or over_poly.count() or near_poly.count() else 0)
