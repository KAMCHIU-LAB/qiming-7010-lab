from pathlib import Path
import json
from html import escape

BASE=Path(__file__).resolve().parent
NAMES={"vision":"机器视觉 · 测试图轮廓","scope":"仪器测量 · 捕捉按键电平","audio":"电子乐器 · 听见两种波形","pong":"电子游戏 · 回放一场乒乓球","link":"工业通信 · 找出损坏的数据帧"}
LESSONS={
"vision":"左边是程序生成的灰度测试图，右边是板上 Sobel 运算的结果。比较矩形边缘、渐变和平坦区域，看看哪些像素被突出。",
"scope":"上面两条线是真实按键引脚，按下时应从高变低。下面是板上计时器的一位，会周期性翻转。即使没有人按键，也能用它核对采样是否工作。",
"audio":"点播放。前后是同一段旋律，第一次用三角波，第二次用方波。注意音高保持一致时音色怎样改变。采样值在板上生成，由 Mac 播放。",
"pong":"回放中的球、球拍、碰撞和比分由板上程序逐帧计算。两侧球拍使用可重复的输入指令。在回放中暂停或拖动进度条可检查任意一帧。",
"link":"向板端解析器依次送入八段字节。先看两帧正确读请求，再比较数据位翻转、字段错误和截断时的判定。这些测试字节经 JTAG 装入片上内存。"}
def render():
    root=BASE/"验收结果"; root.mkdir(exist_ok=True)
    parts=['''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>启明星 7010 · 实板实验台</title><style>
*{box-sizing:border-box}body{margin:0;background:#f4f6f2;color:#1c342d;font:17px/1.65 system-ui,sans-serif}main{max-width:1000px;margin:auto;padding:clamp(18px,4vw,45px)}header{border-bottom:3px solid #245846;margin-bottom:24px}h1{font-size:clamp(30px,5vw,53px);line-height:1.18;margin:.3em 0}h2{font-size:1.4em;margin:0}h3{font-size:1.05em}section{padding:24px;background:white;border:1px solid #d3ddd6;border-radius:10px;margin:18px 0}p{margin:.65em 0}nav a,footer a{margin-right:1em}a{color:#19624b}img{display:block;width:100%;height:auto;border:1px solid #d3ddd6}audio{width:min(100%,530px);display:block;margin:15px 0}iframe{width:100%;height:clamp(305px,50vw,520px);border:none}table{border-collapse:collapse;width:100%;font-size:.9em}td,th{text-align:left;padding:.42em;border-bottom:1px solid #dae4da}small{color:#496055}.scroll{overflow-x:auto}.result{font-weight:650;color:#12513c}footer{margin-top:15px}</style><main><header><h1>启明星 7010 实板实验台</h1><p>五个场景，共用一块板。Cortex-A9 计算或采样，Mac 负责显示和播放。</p></header>''']
    jobs=[(k,json.loads((root/k/"验收.json").read_text())) for k in NAMES if (root/k/"验收.json").is_file()]
    parts.append('<nav>'+''.join(f'<a href="#{k}">{NAMES[k].split(" · ")[0]}</a>' for k,_ in jobs)+'</nav>')
    for case,r in jobs:
        prefix=case+"/"; files=r["files"]; first=prefix+files[0]
        parts.append(f'<section id="{case}"><h2>{NAMES[case]}</h2><p>{LESSONS[case]}</p><p class="result">{escape(r["summary"])}</p>')
        if case in ("vision","scope"): parts.append(f'<img src="{first}" alt="{NAMES[case]}">')
        elif case=="audio": parts.append(f'<audio controls preload="metadata" src="{first}"></audio>')
        elif case=="pong": parts.append(f'<iframe loading="lazy" title="板上帧回放" src="{first}"></iframe>')
        else:
            parts.append('<div class="scroll"><table><tr><th>情景</th><th>输入字节</th><th>板端判定</th><th>重算 CRC</th></tr>')
            for row in r["rows"]: parts.append('<tr>'+''.join(f'<td>{escape(s)}</td>' for s in row)+'</tr>')
            parts.append('</table></div>')
        if r.get("rtl"): parts.append('<p>对应的可编程逻辑设计已在 Mac 仿真验证。实际 FPGA 逻辑区和 HDMI 输出尚待上板验证。</p>' if case=="pong" else '<p>逐字节 CRC 电路已在 Mac 仿真验证。外部串口与 RS-485 收发器尚待接入。</p>')
        parts.append('<footer>'+''.join(f'<a href="{prefix+f}">{escape(f)}</a>' for f in [*files,"验收.json","board.log"])+'</footer>')
        parts.append(f'<small>实测 {escape(r["timestamp"])} · 片上 RAM 已回读复原</small></section>')
    parts.append('</main></html>')
    (root/"打开实验台.html").write_text("".join(parts))
