#!/usr/bin/env bash
# SCL C1D DRC.  usage: scripts/drc.sh <gds> <top_cell> [out_dir]
set -euo pipefail
source "$(dirname "$0")/pdk_env.sh"
gds="$(realpath "$1")"; top="$2"; out="$(realpath -m "${3:-$RT_ROOT/build/drc/$top}")"
mkdir -p "$out"
klayout -b -r "$C1D_KLAYOUT/tech/drc/c1d_drc.drc" \
    -rd input="$gds" -rd top_cell="$top" -rd report1="$out/${top}_drc.txt" > "$out/drc.log" 2>&1
python3 - "$out/${top}_drc.txt" <<'PY'
import sys, klayout.rdb as rdb
db = rdb.ReportDatabase(); db.load(sys.argv[1])
cats = list(db.each_category())
bad = [(c.name(), c.num_items()) for c in cats if c.num_items()]
for name, n in bad:
    print(f"  {n:6d}  {name}")
print(f"DRC: {len(cats)} rules, {sum(n for _, n in bad)} violations -> {sys.argv[1]}")
sys.exit(1 if bad else 0)
PY
