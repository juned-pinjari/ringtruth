place_pin -pin_name ref_clk -layer metal2 -location {575.65 0.00} -pin_size {3.0 3.0} -force_to_die_boundary
place_pin -pin_name rst_n -layer metal2 -location {1625.65 0.00} -pin_size {3.0 3.0} -force_to_die_boundary
place_pin -pin_name sclk -layer metal2 -location {2675.65 0.00} -pin_size {3.0 3.0} -force_to_die_boundary
place_pin -pin_name cs_n -layer metal2 -location {3250.00 0.00} -pin_size {3.0 3.0} -force_to_die_boundary
place_pin -pin_name mosi -layer metal1 -location {3300.00 526.60} -pin_size {3.0 3.0} -force_to_die_boundary
place_pin -pin_name miso_n -layer metal2 -location {2983.65 3300.00} -pin_size {3.0 3.0} -force_to_die_boundary
place_pin -pin_name done_n -layer metal2 -location {1933.65 3300.00} -pin_size {3.0 3.0} -force_to_die_boundary
place_pin -pin_name obs_n -layer metal2 -location {883.65 3300.00} -pin_size {3.0 3.0} -force_to_die_boundary
place_pin -pin_name aux_n -layer metal2 -location {183.65 3300.00} -pin_size {3.0 3.0} -force_to_die_boundary
lappend strap_keepout {bottom VSS 1068.00 1182.00}
lappend strap_keepout {bottom VDD 2118.00 2207.00}
lappend strap_keepout {top VDD 1068.00 1157.00}
lappend strap_keepout {top VSS 2118.00 2232.00}
set um [ord::microns_to_dbu 1.0]
foreach l {metal1 via1 metal2} {
    odb::dbObstruction_create [ord::get_db_block] [[ord::get_db_tech] findLayer $l] [expr {int(1335.000 * $um)}] [expr {int(3125.000 * $um)}] [expr {int(1635.000 * $um)}] [expr {int(3215.000 * $um)}]
}
puts "Silicon-number keep-out: 1335.0 3125.0 1635.0 3215.0"
