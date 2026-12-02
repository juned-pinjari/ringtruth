# Place and route a hard block with OpenROAD, following SCL's C1D templates
# (alternate rows removed for 2-metal routing channels).
#
# Environment:
#   SCL        PDK sclc1d directory
#   DESIGN     top module name
#   NETLIST    mapped Verilog netlist
#   OUT        output directory
#   CORE_W/H   block size in um
#   DENSITY    global placement target density
#   CLOCK      clock port (optional; CTS is skipped without it)
#   PERIOD     clock period in ns (default 250)
#   CELL_LEF   cell LEF (on-grid copy from scripts/fix_lef_grid.py)

set scl      $::env(SCL)
set design   $::env(DESIGN)
set out      $::env(OUT)
set core_w   $::env(CORE_W)
set core_h   $::env(CORE_H)
set density  $::env(DENSITY)
set clock    [expr {[info exists ::env(CLOCK)]  ? $::env(CLOCK)  : ""}]
set period   [expr {[info exists ::env(PERIOD)] ? $::env(PERIOD) : 250}]
set lib      $scl/digital_c1d/lib/c1d_core_typ.lib
set fillers  {FILLER1 FILLER2 FILLER3 FILLER4 FILLER5}

file mkdir $out

read_liberty $lib
read_lef $scl/digital_c1d/lef/tech_c1d.lef
read_lef $::env(CELL_LEF)
read_verilog $::env(NETLIST)
link_design $design

if {$clock ne ""} {
    create_clock -name clk -period $period [get_ports $clock]
}

# Floorplan: power ring sits in the 40 um margin.
set m 40
initialize_floorplan -site CORE \
    -die_area  "0 0 $core_w $core_h" \
    -core_area "$m $m [expr {$core_w - $m}] [expr {$core_h - $m}]"

set n 0
foreach row [[ord::get_db_block] getRows] {
    if {$n % 2} { odb::dbRow_destroy $row }
    incr n
}

make_tracks metal1 -x_offset 0 -x_pitch 4.0 -y_offset 0 -y_pitch 4.0
make_tracks metal2 -x_offset 0 -x_pitch 4.2 -y_offset 0 -y_pitch 4.2
place_pins -hor_layers metal1 -ver_layers metal2 -min_distance 20

# Power
add_global_connection -net VDD -pin_pattern VDD -power
add_global_connection -net VSS -pin_pattern VSS -ground
global_connect
set_voltage_domain -name CORE -power VDD -ground VSS
define_pdn_grid -name core -voltage_domain CORE -pins metal2
add_pdn_ring   -grid core -layers {metal1 metal2} -widths {6 6} -spacings {4 4} -core_offsets {10 10}
add_pdn_stripe -grid core -layer metal1 -width 9.0 -followpins -extend_to_core_ring
add_pdn_connect -grid core -layers {metal1 metal2}
pdngen

# Placement
global_placement -density $density
detailed_placement -max_displacement {2000 500}
check_placement

if {$clock ne ""} {
    clock_tree_synthesis -root_buf INVR01 -buf_list INVR01 -sink_clustering_enable
    set_propagated_clock [all_clocks]
    detailed_placement -max_displacement {2000 500}
}

filler_placement $fillers
write_db $out/$design.place.odb

# Routing
set_routing_layers -signal metal1-metal2 -clock metal1-metal2
global_route -allow_congestion -congestion_report_file $out/congestion.rpt
detailed_route -output_drc $out/route_drc.rpt -top_routing_layer metal2 \
    -via_in_pin_bottom_layer metal1 -via_in_pin_top_layer metal2 -verbose 0

write_def $out/$design.def
write_db  $out/$design.odb
write_verilog -include_pwr_gnd $out/${design}_pwr.v
write_verilog -remove_cells $fillers $out/${design}.v

# Summary
report_design_area
if {$clock ne ""} {
    report_worst_slack -max
    report_worst_slack -min
}
puts "PNR_DONE"
