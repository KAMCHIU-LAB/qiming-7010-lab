# Read GPIO while CPU0 stays in its original state. The player can take
# as long as needed or close the terminal before the game takes ownership.
proc key_levels {} {
    set value [lindex [read_memory 0xe000a060 32 1] 0]
    return [expr {($value >> 11) & 3}]
}
proc wait_for_key {} {
    targets bus
    set clockReg [lindex [read_memory 0xf800012c 32 1] 0]
    if {($clockReg & 0x400000) == 0} {error "GPIO clock is off"}
    echo "等待实体按键（无倒计时）。看板上的小字，按住 PS_KEY0 或 PS_KEY1 再松开。"
    set previous -1
    set stable -1
    set pressed 0
    set remind [expr {[clock milliseconds] + 15000}]
    while {1} {
        set value [key_levels]
        if {$value == $previous && $value != $stable} {
            set stable $value
            if {$value != 3 && !$pressed} {
                set pins {}
                if {($value & 1) == 0} {lappend pins MIO11}
                if {($value & 2) == 0} {lappend pins MIO12}
                echo "收到实体按下：$pins 已变为低电平。现在松开。"
                set pressed 1
            } elseif {$value == 3 && $pressed} {
                echo "收到松开，准备点灯。"
                return
            }
        }
        if {!$pressed && $remind && [clock milliseconds] >= $remind} {
            echo "仍在等键，两路按键输入尚未出现稳定按下。窗口会一直等；可以随时关闭。"
            set remind 0
        }
        set previous $value
        sleep 10
    }
}
if {[catch {wait_for_key} why]} {echo "ERROR: $why"; shutdown error}
shutdown
