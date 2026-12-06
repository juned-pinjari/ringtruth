#!/usr/bin/env python3
"""Post-layout SPICE predictions for Bank A.

Wire capacitance of every ring node comes from the routed DEF: each metal1 /
metal2 segment contributes length x (width x area cap + 2 x edge cap), with
the per-layer values from SCL's tech LEF (the kit has no RC-extraction deck).
Via pads add their metal area. The ring is then simulated with that load on
each node (spice/ro_sim.py), at the same corners as the pre-layout numbers.

Adds spice_post_* and wire-load columns to data/predictions.csv.

    python3 spice/postlayout_bank_a.py build/pnr/blk_v4/ringtruth_block.def
"""
import csv
import json
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from ro_sim import simulate  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
POINTS = [("NOM", 5.0), ("NOM", 4.5), ("NOM", 5.5),
          ("FAST", 5.0), ("SLOW", 5.0), ("FS", 5.0), ("SF", 5.0)]
# tech_c1d.lef: CPERSQDIST (pF/um^2), EDGECAPACITANCE (pF/um), default width (um)
LAYER = {"metal1": (0.000027, 1e-4, 2.4), "metal2": (0.0000156, 1e-4, 2.5)}
VIA_PAD = {"metal1": 3.0 * 3.0, "metal2": 3.0 * 3.0}   # via1 landing pads, um^2


def net_caps(def_text):
    """{net name: wire capacitance in fF} for every routed net."""
    body = def_text.split("\nNETS", 1)[1].split("END NETS", 1)[0]
    caps = {}
    for entry in re.split(r"\n\s*-\s+", body)[1:]:
        name = entry.split()[0]
        c, x, y = 0.0, None, None
        for seg in re.finditer(r"(?:ROUTED|NEW)\s+(metal[12])\s+(.*?)(?=\s+NEW|\s*;|$)", entry, re.S):
            layer, rest = seg.group(1), seg.group(2)
            ca, ce, w = LAYER[layer]
            pts = re.findall(r"\(\s*(\S+)\s+(\S+)(?:\s+\S+)?\s*\)", rest)
            coords = []
            for px, py in pts:
                x = x if px == "*" else int(px) / 1000
                y = y if py == "*" else int(py) / 1000
                coords.append((x, y))
            for (x0, y0), (x1, y1) in zip(coords, coords[1:]):
                length = abs(x1 - x0) + abs(y1 - y0)
                c += length * (w * ca + 2 * ce)
            if re.search(r"\bVIA\w*", rest):
                c += sum(VIA_PAD[l] * LAYER[l][0] for l in LAYER)
        caps[name] = c * 1000  # pF -> fF
    return caps


def main():
    caps = net_caps(Path(sys.argv[1]).read_text())
    path = ROOT / "data/predictions.csv"
    rows = list(csv.DictReader(open(path)))
    loads = {}
    for r in rows:
        tag = r["ro"].split("_")[-1]                      # rt_ro_a0 -> a0
        n = int(r["stages"])
        loads[r["ro"]] = [caps.get(f"u_top.u_ro.u_{tag}/n[{i}]", 0.0) for i in range(n + 1)]
        missing = sum(1 for i in range(n + 1) if f"u_top.u_ro.u_{tag}/n[{i}]" not in caps)
        if missing:
            print(f"{r['ro']}: {missing} ring nets not found in DEF", file=sys.stderr)
    # Each finished simulation is cached, so an interrupted run resumes.
    cache_path = ROOT / "build/cache" / f"post_{Path(sys.argv[1]).stem}.json"
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache = json.loads(cache_path.read_text()) if cache_path.exists() else {}
    lock = threading.Lock()

    def run(job):
        r, corner, vdd = job
        key = f"{r['ro']}|{corner}|{vdd}"
        if cache.get(key) is None:
            f = simulate(r["cell"], int(r["stages"]), loads[r["ro"]], corner, vdd, timeout=5400)
            with lock:
                cache[key] = f
                cache_path.write_text(json.dumps(cache, indent=1))
                print(f"{key}: {f}", flush=True)
        return cache[key]

    jobs = [(r, c, v) for r in rows for c, v in POINTS]
    with ThreadPoolExecutor(4) as ex:
        freqs = list(ex.map(run, jobs))
    cols = [f"spice_post_{c.lower()}_{v:.1f}v_mhz" for c, v in POINTS]
    for i, r in enumerate(rows):
        f = freqs[i * len(POINTS):(i + 1) * len(POINTS)]
        for col, val in zip(cols, f):
            r[col] = f"{val:.2f}" if val else ""
        ld = loads[r["ro"]]
        r["wire_cap_total_ff"] = f"{sum(ld):.1f}"
        r["wire_cap_per_stage_ff"] = f"{sum(ld) / len(ld):.1f}"
        pre, post = float(r["spice_nom_5.0v_mhz"]), f[0]
        r["post_vs_pre_pct"] = f"{100 * (post - pre) / pre:.1f}" if post else ""
        print(f"{r['ro']:9s} {r['cell']:7s} wire {sum(ld):7.1f} fF  pre {pre:6.2f}  post "
              f"{post if post else float('nan'):6.2f} MHz")
    fields = list(rows[0].keys())
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
