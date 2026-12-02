#!/usr/bin/env bash
# Synthesize rt_core onto C1D cells and report cell area.
#   scripts/synth_core.sh m1     bank A only (8 ROs)
#   scripts/synth_core.sh full   banks A-D (84 ROs)
set -euo pipefail
source "$(dirname "$0")/pdk_env.sh"
cfg="${1:-full}"
case "$cfg" in
    m1)   n_ro=8;  n_d=0; pair=0 ;;
    full) n_ro=84; n_d=4; pair=1 ;;
    *)    echo "usage: $0 m1|full"; exit 1 ;;
esac
out="$RT_ROOT/build/synth/$cfg"
mkdir -p "$out"
yosys -q -l "$out/yosys.log" -p "
    read_liberty -lib $C1D_LIB
    read_verilog $RT_ROOT/rtl/rt_sync.v $RT_ROOT/rtl/spi_slave.v $RT_ROOT/rtl/ro_counter.v
    read_verilog $RT_ROOT/rtl/meas_engine.v $RT_ROOT/rtl/rt_core.v
    chparam -set N_RO $n_ro -set N_D $n_d -set PAIR $pair rt_core
    synth -top rt_core -flatten
    dfflibmap -liberty $C1D_LIB
    abc -liberty $C1D_LIB
    opt_clean -purge
    write_verilog -noattr $out/rt_core.v"
python3 "$RT_ROOT/scripts/area.py" "$C1D_LEF/core_c1d.lef" "$out/rt_core.v"
