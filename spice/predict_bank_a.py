#!/usr/bin/env python3
"""Pre-layout SPICE predictions for Bank A, merged with the STA numbers.

Writes data/predictions.csv: one row per RO with STA and SPICE frequency
(typical corner at 4.5 / 5.0 / 5.5 V, plus FAST/SLOW/FS/SF at 5.0 V).
Post-layout SPICE columns are added later from extracted netlists.
"""
import csv
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from ro_sim import simulate  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
POINTS = [("NOM", 5.0), ("NOM", 4.5), ("NOM", 5.5),
          ("FAST", 5.0), ("SLOW", 5.0), ("FS", 5.0), ("SF", 5.0)]


def main():
    sta = {r["ro"]: r for r in csv.DictReader(open(ROOT / "data/sta_prelayout.csv"))}
    jobs = [(r, c, v) for r in sta.values() for c, v in POINTS]
    with ThreadPoolExecutor(2) as ex:
        freqs = list(ex.map(lambda j: simulate(j[0]["cell"], int(j[0]["stages"]), 0.0, j[1], j[2]), jobs))

    res = {}
    for (r, c, v), f in zip(jobs, freqs):
        res.setdefault(r["ro"], {})[f"spice_{c.lower()}_{v:.1f}v_mhz"] = f"{f:.2f}" if f else ""

    rows = []
    for name, r in sta.items():
        row = {"ro": name, "index": r["index"], "cell": r["cell"], "stages": r["stages"],
               "purpose": r["purpose"], "sta_mhz": r["sta_mhz"], **res[name]}
        nom = res[name]["spice_nom_5.0v_mhz"]
        row["sta_vs_spice_pct"] = f"{100 * (float(r['sta_mhz']) / float(nom) - 1):.1f}" if nom else ""
        rows.append(row)
        print(f"{name} {r['cell']:7s} x{r['stages']:>3}  STA {float(r['sta_mhz']):6.2f}  "
              f"SPICE {nom:>6} MHz  ({row['sta_vs_spice_pct']}%)", flush=True)

    with open(ROOT / "data/predictions.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
