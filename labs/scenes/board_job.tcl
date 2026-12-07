# Only execute a job from the verified boot-ROM idle loop.
proc rd {a} {lindex [read_memory $a 32 1] 0}
proc wr {a v} {write_memory $a 32 [list $v]}
proc contents {path} {
    set f [open $path rb]
    set data [read $f]
    close $f
    return $data
}
proc matches {address path} {
    dump_image check.bin $address [file size $path]
    return [string equal [contents $path] [contents check.bin]]
}
proc parked {pc} {expr {$pc == 0xffffff20 || $pc == 0xffffff24 || $pc == 0xffffff28}}
proc calibrate {} {
    wr 0xf8002008 0x1d
    wr 0xf8002014 0x30
    set rates {}
    for {set j 0} {$j < 3} {incr j} {
        set a [clock microseconds]
        set x [rd 0xf8002020]
        set b [clock microseconds]
        sleep 350
        set c [clock microseconds]
        set y [rd 0xf8002020]
        set d [clock microseconds]
        lappend rates [expr {wide(($y-$x)&65535)*2000000/($c+$d-$a-$b)}]
    }
    set rates [lsort -integer $rates]
    set hz [lindex $rates 1]
    if {$hz < 100 || $hz > 16000 || [lindex $rates 2]-[lindex $rates 0] > $hz/30} {error "Timer calibration unstable: $rates"}
    return $hz
}
proc runjob {} {
    global scope nonce
    targets bus
    if {[rd 0xf8000530] != 0x13722093 || ([rd 0xf8000910]&7) != 0} {error "Chip or OCM layout changed"}
    if {[rd 0xffffff20] != 0xf57ff04f || [rd 0xffffff24] != 0xe320f002 || [rd 0xffffff28] != 0xeafffffc} {error "Boot idle code changed"}
    if {$scope && (([rd 0xf800012c]&0x400000) == 0 || ([rd 0xe000a204]&0x1800) != 0 || ([rd 0xf800072c]&0xfe) != 0 || ([rd 0xf8000730]&0xfe) != 0 || [rd 0xf8002008] != 0 || [rd 0xf8002014] != 0x21 || [rd 0xf8002068] != 0 || [rd 0xf8002020] != 0)} {error "GPIO or TTC not available"}
    targets debugbus
    if {![parked [rd 0x80090084]]} {error "CPU0 is busy"}
    targets a9
    halt 1000
    set regs {}
    set dirty 0
    set timer 0
    set err [catch {
        set regs [get_reg {r0 r1 r2 r3 r4 r5 r6 r7 r8 r9 r10 r11 r12 sp lr pc cpsr}]
        if {![parked [dict get $regs pc]] || ([dict get $regs cpsr]&0x3f) != 0x1f || ([arm mrc 15 0 1 0 0]&0x1005) != 0} {error "Unexpected CPU0 execution state"}
        targets bus
        dump_image original.bin 0x20000 65536
        if {![string equal [contents original.bin] [contents zeros.bin]]} {error "Workspace RAM is already occupied"}
        set hz 0
        if {$scope} {set timer 1; set hz [calibrate]}
        if {[llength [info commands observer_prepare]]} {observer_prepare}
        set dirty 1
        load_image firmware.bin 0x20000 bin
        load_image input.bin 0x23000 bin
        if {![matches 0x20000 firmware.bin] || ![matches 0x23000 input.bin]} {error "Input or firmware readback mismatch"}
        write_memory 0x22000 32 [list [file size input.bin] $nonce $hz 0 0 0]
        targets a9
        set_reg [dict create sp 0x30000 cpsr [expr {[dict get $regs cpsr]|0xc0}]]
        if {$scope} {echo "SCOPE_ARMED"}
        resume 0x20000
        targets bus
        if {[llength [info commands observer_run]]} {observer_run}
        set deadline [expr {[clock milliseconds]+35000}]
        while {[rd 0x22014] != 0x52454144} {
            if {[clock milliseconds] > $deadline} {error "Job timed out"}
            sleep 20
        }
        set length [expr {0+[rd 0x2200c]}]
        if {[rd 0x22010] != $nonce || $length <= 0 || $length > 28672} {error "Invalid job reply: length=$length"}
        dump_image result.bin 0x27000 $length
        echo "BOARD_RESULT bytes=$length hz=$hz nonce=$nonce"
    } why]
    targets a9
    halt 1000
    targets bus
    set errors {}
    if {[llength [info commands observer_restore]] && [catch {observer_restore} msg]} {lappend errors $msg}
    if {$timer && [catch {
        wr 0xf8002014 0x31
        wr 0xf8002014 0x21
        wr 0xf8002008 0
        if {[rd 0xf8002014] != 0x21 || [rd 0xf8002008] != 0 || [rd 0xf8002020] != 0} {error "TTC restoration mismatch"}
    } msg]} {lappend errors $msg}
    if {$dirty && [catch {load_image original.bin 0x20000 bin; if {![matches 0x20000 original.bin]} {error "OCM restoration mismatch"}} msg]} {lappend errors $msg}
    targets a9
    if {[dict size $regs]} {set_reg $regs}
    resume
    targets debugbus
    if {![parked [rd 0x80090084]]} {lappend errors "CPU0 did not return to idle"}
    if {[llength $errors]} {error "Restoration failed: $errors"}
    echo "BOARD_RESTORED"
    if {$err} {error $why}
}
if {[catch {runjob} why]} {echo "JOB_ERROR: $why"; shutdown error}
shutdown
