# vivado -mode batch -source labs/rtl/build.tcl -tclargs PART PINS.xdc HZ KEY_LOW RESET_LOW LED_LOW ?ila?
if {$argc != 6 && ($argc != 7 || [lindex $argv 6] ne "ila")} {
    error "Usage: PART verified.xdc HZ KEY_LOW RESET_LOW LED_LOW ?ila?"
}
lassign $argv part constraints hz key_low reset_low led_low mode
if {![regexp {^[A-Za-z0-9][A-Za-z0-9-]*$} $part]} {error "Supply the full FPGA part name"}
if {![file isfile $constraints] || ![file readable $constraints] || [file size $constraints] == 0} {
    error "Supply a readable, non-empty board-specific XDC"
}
if {![regexp {^[1-9][0-9]*$} $hz] || $hz < 200 || $hz > 500000000} {
    error "Clock rate must be an integer from 200 to 500000000 Hz"
}
foreach flag [list $key_low $reset_low $led_low] {
    if {$flag ni {0 1}} {error "Polarity flags must be 0 or 1"}
}
if {[llength [get_parts -quiet $part]] != 1} {error "Part $part is unavailable in this Vivado installation"}

# Resolve each marked bit by exact name. The timer hierarchy can survive synthesis.
proc probe_net {name} {
    foreach candidate [list $name timer/$name] {
        set nets [get_nets -quiet -hierarchical -filter [format {NAME == "%s" && MARK_DEBUG == 1} $candidate]]
        if {[llength $nets] == 1} {return $nets}
    }
    error "Could not find marked ILA net $name in the synthesized design"
}

proc add_reaction_ila {primary_clock hz} {
    set cue [probe_net cue]
    foreach {bus width} {state 3 result_cycles 32} {
        set nets {}
        for {set bit 0} {$bit < $width} {incr bit} {
            lappend nets {*}[probe_net [format {%s[%d]} $bus $bit]]
        }
        set $bus $nets
    }

    # Trace the state register's Q to its clock pin so the ILA uses the same
    # buffered PL clock even if the synthesized clock net is renamed.
    set q [get_pins -quiet -leaf -of_objects [lindex $state 0] -filter {DIRECTION == OUT && REF_PIN_NAME == Q}]
    if {[llength $q] != 1} {error "Could not locate the timer state register"}
    set c [get_pins -quiet -of_objects [get_cells -of_objects $q] -filter {REF_PIN_NAME == C}]
    if {[llength $c] != 1} {error "Could not locate the timer clock pin"}
    set clk_net [get_nets -quiet -of_objects $c]
    if {[llength $clk_net] != 1 || [get_clocks -quiet -of_objects $c] ne $primary_clock} {
        error "The timer and ILA must use the primary clock on clk"
    }

    create_debug_core reaction_ila ila
    set_property C_DATA_DEPTH 1024 [get_debug_cores reaction_ila]
    set_property PORT_WIDTH 1 [get_debug_ports reaction_ila/clk]
    connect_debug_port reaction_ila/clk $clk_net
    foreach {index nets} [list 0 $cue 1 $state 2 $result_cycles] {
        if {$index != 0} {create_debug_port reaction_ila probe}
        set port reaction_ila/probe$index
        set_property PROBE_TYPE DATA_AND_TRIGGER [get_debug_ports $port]
        set_property PORT_WIDTH [llength $nets] [get_debug_ports $port]
        connect_debug_port $port $nets
    }
    set_property C_CLK_INPUT_FREQ_HZ $hz [get_debug_cores dbg_hub]
    connect_debug_port dbg_hub/clk $clk_net
}

set src [file dirname [file normalize [info script]]]
set out [file normalize [file join $src .. .. build vivado]]
set_part $part
read_verilog -sv [list [file join $src reaction_timer.sv] [file join $src board_top.sv]]
read_xdc [file normalize $constraints]
synth_design -top board_top -part $part -generic [list CLK_HZ=$hz KEY_ACTIVE_LOW=$key_low RESET_ACTIVE_LOW=$reset_low LED_ACTIVE_LOW=$led_low]
set clocks [get_clocks -quiet -of_objects [get_ports clk]]
if {[llength $clocks] != 1 || [get_property IS_GENERATED $clocks]} {
    error "Define exactly one primary clock on port clk in the XDC"
}
set period [get_property PERIOD $clocks]
if {abs($period - 1.0e9/$hz) > 0.01} {error "XDC period $period ns does not match $hz Hz"}
set package_pins {}
foreach name {clk key_pin reset_pin led_pin} {
    set p [get_ports $name]
    set pin [get_property PACKAGE_PIN $p]
    if {$pin eq "" || [get_property IOSTANDARD $p] in {"" DEFAULT}} {
        error "Missing package pin or I/O standard for $name"
    }
    if {$pin in $package_pins} {error "Package pin $pin is assigned to multiple ports"}
    lappend package_pins $pin
}

if {$mode eq "ila"} {
    add_reaction_ila $clocks $hz
    # Keep one run's bitstream, probes, and reports together across rebuilds.
    set out [file join $out ila [clock microseconds]-[pid]]
}
file mkdir $out
opt_design
if {$mode eq "ila"} {write_debug_probes -force [file join $out reaction.ltx]}
place_design
route_design
report_timing_summary -file [file join $out timing.rpt]
report_drc -file [file join $out drc.rpt]
report_io -file [file join $out pins.rpt]
write_checkpoint -force [file join $out routed.dcp]
foreach delay {min max} {
    set path [get_timing_paths -quiet -delay_type $delay -max_paths 1]
    if {![llength $path] || [get_property SLACK $path] < 0} {
        error "Review [file join $out timing.rpt] before generating a bitstream"
    }
}
set bitstream [file join $out reaction.bit]
write_bitstream -force $bitstream
puts "Bitstream: $bitstream"
if {$mode eq "ila"} {puts "Paired debug probes: [file join $out reaction.ltx]"}
