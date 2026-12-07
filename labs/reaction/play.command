#!/bin/zsh
set -euo pipefail
cd "${0:A:h}"
mode=play
if [[ "${1:-}" == "--self-test" ]]; then mode=test; fi
"${PYTHON:-python3}" build.py
saved=$(mktemp -d "${TMPDIR:-/tmp}/reaction7010.XXXXXXXX")
run_debugger() {
    ../scenes/jtag -f ../scenes/board.cfg "$@" 2>&1 |
        tee -a "$saved/session.log" |
        while IFS= read -r line; do
            case "$line" in
                (等待*|仍在*|收到*|板上*|自检*|认灯*|开局*|准备*|灯亮*|第*|有效*|这场*|PASS*|恢复*|ERROR*|Error*) print -r -- "$line" ;;
            esac
        done
}
print -r -- '启明星 · 五轮反应力挑战'
print -r -- '正在连接板子，保持供电和 USB 连接。'
if [[ "$mode" == play ]]; then
    if ! run_debugger -f wait_for_key.tcl || ! grep -q '^收到松开，准备点灯。$' "$saved/session.log"; then
        print -r -- "按键监听已结束。诊断记录 $saved/session.log"
        exit 1
    fi
fi
# Once running, allow the bounded game to finish and restore the board.
trap '' INT HUP
if run_debugger -c "set mode $mode" -c "set snapshot {$saved/original.bin}" -f run_game.tcl; then
    if [[ "$mode" == play ]]; then
        {
            date '+%Y-%m-%d %H:%M:%S'
            grep -E '^(第 [1-5] 轮|有效 [0-5]/5|这场没有有效成绩)' "$saved/session.log"
            print
        } >> 真人成绩.txt
        print -r -- "本局已保存到 $PWD/真人成绩.txt"
    fi
    rm -f "$saved/original.bin" "$saved/session.log"
    rmdir "$saved"
else
    print -r -- "连接或运行中断，完整诊断见 $saved/session.log"
    exit 1
fi
