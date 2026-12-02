#!/usr/bin/env bash
# Run openlane/pnr.tcl in the OpenLane docker image.
#   scripts/pnr.sh <design> <netlist> <core_w> <core_h> <density> [clock] [out_dir]
set -euo pipefail
source "$(dirname "$0")/pdk_env.sh"
design="$1"; netlist="$(realpath "$2")"; w="$3"; h="$4"; dens="$5"
clock="${6:-}"; out="$(realpath -m "${7:-$RT_ROOT/build/pnr/$design}")"
mkdir -p "$out"
image="${OPENLANE_IMAGE:-efabless/openlane:2023.07.19}"

cell_lef="$RT_ROOT/build/lef/core_c1d_grid.lef"
if [ ! -f "$cell_lef" ]; then
    mkdir -p "$(dirname "$cell_lef")"
    python3 "$RT_ROOT/scripts/fix_lef_grid.py" "$C1D_LEF/core_c1d.lef" "$cell_lef"
fi

docker run --rm -u "$(id -u):$(id -g)" \
    -v "$RT_ROOT:$RT_ROOT" -w "$RT_ROOT" \
    -e SCL="$SCL" -e DESIGN="$design" -e NETLIST="$netlist" -e OUT="$out" \
    -e CELL_LEF="$cell_lef" -e CORE_W="$w" -e CORE_H="$h" -e DENSITY="$dens" -e CLOCK="$clock" \
    "$image" openroad -exit "$RT_ROOT/openlane/pnr.tcl" > "$out/pnr.log" 2>&1 || true

grep -E "Design area|worst slack|Total wire|violations|PNR_DONE|ERROR|\[ERROR" "$out/pnr.log" | tail -12
