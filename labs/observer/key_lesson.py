"""Compare a learner's prediction with three acknowledged, live PS GPIO samples."""
import select
import sys
from time import time_ns

from engine import ARCHIVE, atomic, execute, jsonbytes

POSITIONS = ("松开", "按住", "再次松开")


def compare(pin, pressed_level, samples):
    """Identify a single returning transition while the other input stays still."""
    if len(samples) != len(POSITIONS):
        raise ValueError("需要三次采样")
    channel = None
    for index, values in enumerate(zip(*samples)):
        if values[0] == values[1] == values[2]:
            continue
        if values[0] != values[2] or channel is not None:
            return "unclear", "两列同时变化或松开后未回到起点。请只操作一个键，再采三行。"
        channel = index
    if channel is None:
        return "unchanged", "这三次读数相同。检查 PS 用户键丝印，按住直到终端显示第二行。"
    actual_pin = 11 + channel
    level = samples[1][channel]
    matched = (actual_pin, level) == (pin, pressed_level)
    verdict = "预测吻合" if matched else "预测与实测不同"
    return ("matched" if matched else "different",
            f"{verdict}。变化的是 MIO{actual_pin}，按住为 {level}，松开恢复为 {samples[2][channel]}。")


def choice(prompt, options):
    while True:
        value = input(prompt).strip()
        if value in options:
            return int(value)
        print("请输入 " + " 或 ".join(options))


def run():
    print("找出底板丝印 PS_LED0 和一个 PS 用户键。反应赛用此灯提示开始计时；本练习读取按键。")
    try:
        pin = choice("预测哪个输入会变？输入 11 或 12：", ("11", "12"))
        pressed = choice("预测按住时该输入为几？输入 0 或 1：", ("0", "1"))
        input("先松开两个 PS 用户键，按电脑回车，保持松开直到第一行出现。")
    except (EOFError, KeyboardInterrupt):
        return 1

    samples = []

    def record(event):
        if len(samples) < len(POSITIONS):
            pair = event["values"][:2]
            print(f"{POSITIONS[len(samples)]}   MIO11={pair[0]}  MIO12={pair[1]}", flush=True)
            samples.append(pair)

    def advance(_work, seq):
        if seq >= len(POSITIONS):
            return True
        prompt = ("按住选好的那个键并保持，按电脑回车。" if seq == 1
                  else "松开该键，按电脑回车。")
        print(prompt + " 输入 q 或等待 90 秒可结束并复原。", flush=True)
        readable, _, _ = select.select([sys.stdin], [], [], 90)
        if not readable:
            return False
        line = sys.stdin.readline()
        return bool(line) and line.strip().lower() != "q"

    try:
        execute(["gpio"], callback=record, wait_permission=advance)
    except (OSError, RuntimeError, ValueError) as err:
        print(err, file=sys.stderr)
        return 1
    status, message = compare(pin, pressed, samples)
    report = dict(source="PS GPIO via JTAG", restored=True,
                  prediction=dict(pin=pin, pressed_level=pressed), outcome=status,
                  samples=[dict(step=i, requested=position, MIO11=a, MIO12=b)
                           for i, (position, (a, b)) in enumerate(zip(POSITIONS, samples), start=1)])
    path = ARCHIVE / f"key-lesson-{time_ns()}.json"
    atomic(path, jsonbytes(report))
    print(message, "实板已复原。", sep="\n")
    print("本轮预测与采样记录", path)
    return 0 if status in ("matched", "different") else 2
