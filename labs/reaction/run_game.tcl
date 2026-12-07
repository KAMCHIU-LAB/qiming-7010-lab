# Run only on the known idle boot-ROM loop. CPU1 is never halted.
proc rd {addr} { lindex [read_memory $addr 32 1] 0 }
proc wr {addr val} { write_memory $addr 32 [list $val] }
proc bit7 {addr} { expr {([rd $addr] >> 7) & 1} }
proc set_bit7 {addr val} { wr $addr [expr {([rd $addr] & ~128) | ($val << 7)}] }
proc mio7 {value} {
    set locked [expr {[rd 0xf800000c] & 1}]
    if {$locked} { wr 0xf8000008 0xdf0d }
    set err [catch {wr 0xf800071c $value} msg]
    if {$locked} { wr 0xf8000004 0x767b }
    if {$err || [rd 0xf800071c] != $value} { error "MIO7 configuration failed: $msg" }
}
proc file_data {path} {
    set f [open $path rb]
    set data [read $f]
    close $f
    return $data
}
proc verify_ram {path} {
    global snapshot
    set probe "$snapshot.check"
    dump_image $probe 0x20000 [file size $path]
    set ok [string equal [file_data $path] [file_data $probe]]
    file delete $probe
    if {!$ok} {error "On-chip RAM readback mismatch"}
}
proc standby {pc} {
    expr {$pc == 0xffffff20 || $pc == 0xffffff24 || $pc == 0xffffff28}
}
proc check_board {} {
    targets bus
    if {[rd 0xf8000530] != 0x13722093 || ([rd 0xf8000910] & 7) != 0} {
        error "Unexpected chip or on-chip RAM layout"
    }
    if {[rd 0xffffff20] != 0xf57ff04f || [rd 0xffffff24] != 0xe320f002 || [rd 0xffffff28] != 0xeafffffc} {
        error "CPU0 boot wait loop is not present"
    }
    if {([rd 0xf800012c] & 0x400000) == 0 || ([rd 0xf800071c] & 0xfe) != 0} {
        error "GPIO clock or LED pin mux differs"
    }
    foreach addr {0xf800072c 0xf8000730} {
        if {([rd $addr] & 0x8fe) != 0} { error "Button pin is not a GPIO input" }
    }
    if {([rd 0xe000a204] & 0x1800) != 0} { error "Key pin already configured for output" }
    if {[rd 0xf8002008] != 0 || [rd 0xf8002014] != 0x21 || [rd 0xf8002068] != 0 || [rd 0xf8002020] != 0} {
        error "TTC1 channel 2 already in use"
    }
    targets debugbus
    if {![standby [rd 0x80090084]]} { error "CPU0 is running another application" }
}
proc calibrate {} {
    # Use a long prescaler; the game extends the 16-bit counter in software.
    wr 0xf8002008 0x1d
    wr 0xf8002014 0x30
    set rates {}
    for {set n 0} {$n < 3} {incr n} {
        set a [clock microseconds]
        set start [rd 0xf8002020]
        set b [clock microseconds]
        sleep 400
        set c [clock microseconds]
        set end [rd 0xf8002020]
        set d [clock microseconds]
        set us [expr {(($c-$a)+($d-$b))/2}]
        if {$us < 200000 || $us > 2000000} {error "Clock calibration interrupted"}
        lappend rates [expr {wide(($end-$start)&65535)*1000000/$us}]
    }
    set rates [lsort -integer $rates]
    set hz [lindex $rates 1]
    if {$hz < 100 || $hz > 16000 || [lindex $rates 2]-[lindex $rates 0] > $hz/30} {
        error "Timer calibration failed: $rates"
    }
    echo "板上计时器 TTC1：每秒约 $hz 拍；三次校准：$rates"
    return $hz
}
proc play {} {
    global mode snapshot
    check_board
    targets a9
    halt 1000
    set haveRegs 0
    set savedRam 0
    set touchedIO 0
    set err [catch {
        set context [get_reg {r0 r1 r2 r3 r4 r5 r6 r7 r8 r9 r10 r11 r12 sp lr pc cpsr}]
        if {![standby [dict get $context pc]] || ([dict get $context cpsr] & 0x3f) != 0x1f || ([arm mrc 15 0 1 0 0] & 0x1005) != 0} {
            error "CPU0 is not in the expected uncached ARM standby state"
        }
        set haveRegs 1
        targets bus
        dump_image $snapshot 0x20000 0x2000
        set words [read_memory 0x20000 32 2048]
        foreach val $words {if {$val != 0} {error "RAM scratch space is not unused"}}
        set pin [rd 0xf800071c]
        set dir [bit7 0xe000a204]
        set oe [bit7 0xe000a208]
        set latch [bit7 0xe000a040]
        set lock [expr {[rd 0xf800000c] & 1}]
        set touchedIO 1
        set hz [calibrate]
        wr 0xe000a000 0xff7f0000
        set_bit7 0xe000a204 1
        set_bit7 0xe000a208 1
        mio7 [expr {$pin & ~1}]
        set savedRam 1
        load_image reaction.bin 0x20000 bin
        verify_ram reaction.bin
        set test [expr {$mode eq "test"}]
        set seed [expr {([clock microseconds] & 0x7fffffff) | 1}]
        write_memory 0x21100 32 [list $hz $seed $test 5 0 0 0 0]
        if {!$test} {
            echo "认灯：看底板，接下来连闪三下的就是游戏灯。先别按键。"
            for {set i 0} {$i < 3} {incr i} {
                wr 0xe000a000 0xff7f0080
                sleep 400
                wr 0xe000a000 0xff7f0000
                sleep 400
            }
        }
        targets a9
        set_reg [dict create sp 0x22000 cpsr [expr {[dict get $context cpsr] | 0xc0}]]
        if {$test} {echo "自检：模拟按键输入，板上 ARM 执行游戏，真实计时器计时。"} else {
            echo "开局了。等刚才那盏灯再次亮起，再按同一个键。"
        }
        resume 0x20000
        targets bus
        set until [expr {[clock milliseconds]+110000}]
        set seen 0
        set hits {}
        set armed 0
        set lastState 0
        while {1} {
            if {[clock milliseconds] > $until} {error "Firmware response timeout"}
            sleep 80
            lassign [read_memory 0x21110 32 4] magic state current finished
            if {$magic != 0x52454143} {error "Firmware startup or mailbox read failed"}
            if {$finished > 5 || $state < 1 || $state > 5} {error "Invalid firmware state"}
            if {!$armed} {set armed 1; echo "准备就绪，盯住底板 PS_LED0。"}
            if {!$test && $state == 3 && $lastState != 3} {echo "灯亮了！按下再松开。"}
            set lastState $state
            while {$seen < $finished} {
                lassign [read_memory [expr {0x21120 + 12*$seen}] 32 3] code delta glitches
                incr seen
                set ms [expr {($delta*1000+$hz/2)/$hz}]
                set glitches [expr {$glitches + 0}]
                switch [expr {$code + 0}] {
                    1 {set label "命中，反应 $ms 毫秒（[expr {$delta + 0}] 个计时器刻度）"; lappend hits $ms}
                    2 {set label "抢按，本轮无成绩"}
                    3 {set label "亮灯后已超时"}
                    4 {set label "按键未松开，本轮无成绩"}
                    default {error "Invalid result $code"}
                }
                echo "第 $seen 轮：$label （过滤短脉冲 $glitches 次）"
                if {$test} {
                    set expected [lindex {1 2 3 1 4} [expr {$seen-1}]]
                    if {$code != $expected || ($seen == 1 && abs($ms-250) > 4) || ($seen == 4 && (abs($ms-333)>4 || $glitches != 1))} {
                        error "Self-test result mismatch: round $seen code $code time $ms glitches $glitches"
                    }
                }
            }
            if {$state == 5 && $seen == 5} {
                if {[llength $hits]} {
                    set hits [lsort -integer $hits]
                    set n [llength $hits]
                    set med [expr {([lindex $hits [expr {($n-1)/2}]] + [lindex $hits [expr {$n/2}]])/2.0}]
                    echo "有效 $n/5，最快 [lindex $hits 0] 毫秒，中位数 $med 毫秒。"
                } else {echo "这场没有有效成绩。"}
                if {$test} {echo "PASS：板端五项自检通过。"}
                break
            }
        }
    } why]
    targets a9
    halt 1000
    targets bus
    if {$touchedIO} {
        set_bit7 0xe000a208 0
        mio7 $pin
        wr 0xe000a000 [expr {0xff7f0000 | ($latch << 7)}]
        set_bit7 0xe000a204 $dir
        set_bit7 0xe000a208 $oe
        wr 0xf8002014 0x31
        wr 0xf8002014 0x21
        wr 0xf8002008 0
    }
    set ramRestoreFailed 0
    if {$savedRam} {set ramRestoreFailed [catch {load_image $snapshot 0x20000 bin; verify_ram $snapshot} ramMessage]}
    targets a9
    if {$haveRegs} {set_reg $context}
    resume
    if {$ramRestoreFailed} {error "RAM restoration: $ramMessage"}
    targets bus
    if {$touchedIO && ([rd 0xf8002014] != 0x21 || [rd 0xf8002008] != 0 || [rd 0xf8002020] != 0 || [rd 0xf800071c] != $pin || [bit7 0xe000a204] != $dir || [bit7 0xe000a208] != $oe || [bit7 0xe000a040] != $latch || ([rd 0xf800000c] & 1) != $lock)} {error "Peripheral restoration check failed"}
    targets debugbus
    if {![standby [rd 0x80090084]]} {error "CPU0 did not return to standby"}
    echo "恢复检查通过：CPU0 已回到等待循环，临时内存和外设已复原。"
    if {$err} {error $why}
}
if {[catch {play} why]} {echo "ERROR: $why"; shutdown error}
shutdown
