#!/usr/bin/env bash
# Run openlane/pnr.tcl in the OpenLane docker image.
#   scripts/pnr.sh <design> <netlist> <core_w> <core_h> <density> [clock] [out_dir]
set -euo pipefail
source "$(dirname "$0")/pdk_env.sh"
design="$1"; netlist="$(realpath "$2")"; w="$3"; h="$4"; dens="$5"
clock="${6:-}"; out="$(realpath -m "${7:-$RT_ROOT/build/pnr/$design}")"
mkdir -p "$out"
image="${OPENLANE_IMAGE:-efabless/openlane:2023.07.19}"

# Router-only cell LEF: on-grid copy, metal abstract rebuilt from the cell GDS.
cell_lef="${ROUTER_LEF:-$RT_ROOT/build/lef/core_c1d_router.lef}"
if [ ! -f "$cell_lef" ]; then
    mkdir -p "$(dirname "$cell_lef")"
    python3 "$RT_ROOT/scripts/fix_lef_grid.py" "$C1D_LEF/core_c1d.lef" "$RT_ROOT/build/lef/core_c1d_grid.lef"
    python3 "$RT_ROOT/scripts/router_lef.py" "$RT_ROOT/build/lef/core_c1d_grid.lef" \
        "$C1D_GDS/core_c1d.gds" "$cell_lef"
fi

tech_lef="$RT_ROOT/build/lef/tech_c1d_site.lef"
site_w="${SITE_W:-4.2}"
sed -E "/^SITE +CORE/,/^END +CORE/ s/SIZE[[:space:]]+0\.01 BY/SIZE $site_w BY/" \
    "$C1D_LEF/tech_c1d.lef" > "$tech_lef"

docker run --rm -u "$(id -u):$(id -g)" \
    -v "$RT_ROOT:$RT_ROOT" -w "$RT_ROOT" \
    -e SCL="$SCL" -e DESIGN="$design" -e NETLIST="$netlist" -e OUT="$out" \
    -e CELL_LEF="$cell_lef" -e TECH_LEF="$tech_lef" -e THREADS="${THREADS:-4}" -e PAD_CELLS="${PAD_CELLS:-}" -e PAD_ALL="${PAD_ALL:-0}" -e ROW_PITCH="${ROW_PITCH:-100.8}" -e GR_ONLY="${GR_ONLY:-0}" -e CORE_W="$w" -e CORE_H="$h" -e DENSITY="$dens" -e CLOCK="$clock" -e PIN_TCL="${PIN_TCL:-}" -e DRT_END_ITER="${DRT_END_ITER:-}" -e RESUME="${RESUME:-}" -e FINISH="${FINISH:-}" -e GPL_ROUTABILITY="${GPL_ROUTABILITY:-}" \
    "$image" "${OPENROAD_BIN:-openroad}" -exit "$RT_ROOT/openlane/pnr.tcl" > "$out/pnr.log" 2>&1 || true

grep -E "Design area|worst slack|Total wire|violations|PNR_DONE|ERROR|\[ERROR" "$out/pnr.log" | tail -12
