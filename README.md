# 启明星 7010 实板学习实验室

[English](README.en.md) · [中文玩家手册](docs/handbook.zh-CN.md) · [下载打印版 PDF](docs/handbook.zh-CN.pdf)

用正点原子启明星 Zynq-7010（实物标记 ATK91130A）从按键和 LED 学到 ARM 裸机程序、可观察的数字电路和软硬件协同。先玩反应力游戏，再逐步查看按键、串口帧或数字识别的中间值，最后用 Verilog 写一个反应裁判。电脑可以显示球场、播放音频、保存波形。

```mermaid
flowchart TD
    A["lab.py replay"] --> B["Python 参考模型"]
    C["观察器网页或命令行"] --> D["编译 ARM 固件并通过 OpenOCD 装入 OCM"]
    D --> E["Cortex-A9 CPU0 执行场景"]
    E --> F["JTAG 读取检查点与 RAM"]
    F --> G["网页四列值与验收记录"]
    B --> G
    H["五个综合实验"] --> I["CPU0 计算或采样并经 JTAG 回读"]
    I --> J["图像、声音、回放和通信报告"]
    K["RTL testbench"] --> L["Icarus 仿真并输出 VCD"]
```

[主机入口](lab.py) · [观察器引擎](labs/observer/engine.py) · [裸机入口](labs/observer/entry.c) · [综合场景入口](labs/scenes/run.py) · [计时器电路](labs/rtl/reaction_timer.sv)

## 五分钟开始

任何人都可以克隆仓库，在自己的电脑上复算归档、查看展台或运行 RTL 仿真。要操作实板，把兼容的启明星 7010 通过 USB/JTAG 接到运行观察器的电脑。观察器只监听本机地址。下面的命令可离线验收已下载的结果；macOS 使用 `open`，其他系统可用浏览器打开同一个文件。

```sh
git clone https://github.com/KAMCHIU-LAB/qiming-7010-lab.git
cd qiming-7010-lab
python3 tools/verify_examples.py
python3 lab.py replay uart
open examples/index.html
```

应看到 `PASS 23 scenarios, 440 archived checkpoints, RAM SHA-256 matches`。第二行确认展台文件的长度与 SHA-256。验收摘要保存了采集时的 Git 提交、工作区状态和当时运行的工具版本。UART 第 10、20、30 步的末列分别为 65、165、−2。展台内可听板端合成的 2.94 秒旋律、看 420 帧乒乓球，或检查一次真实按键采样。[验收摘要](examples/evidence.json) · [板端检查点归档](examples/checkpoints.json)

## 连接板子后

一次运行一个实板实验。连接供电和 JTAG，用对应的 PS 用户键操作游戏。加载器适用于进入已识别 Boot ROM 空闲状态、OCM 工作区空闲的 XC7Z010。启动已有系统的设备须先按手册核对运行状态。

| 想做什么 | 在项目根目录执行 | 去哪里验收 |
| --- | --- | --- |
| 识别当前芯片 | `./labs/scenes/jtag -f labs/scenes/board.cfg -c scan_chain -c shutdown` | 终端看 PL 与 ARM 的两个 TAP |
| 第一次按键，验证自己的预测 | `python3 lab.py keys` | 先猜引脚和有效电平，再用同一颗键做松开、按住、松开三次采样，终端显示预测和实测并保存本轮记录 |
| 玩真人反应赛 | `./labs/reaction/play.command` | PS_LED0、用户键、终端成绩；加 `--self-test` 可跑自动五轮 |
| 观察板上中间值 | `python3 labs/observer/inspect_board.py --serve` | 在本机网页选 gpio 或 uart，按单步、读寄存器或连续 |
| 重做五个综合实验 | `python3 labs/scenes/run.py all` | 打开新生成的 `labs/scenes/验收结果/打开实验台.html` |
| 观察 PL 计时器电路 | `python3 labs/rtl/sim.py` | 看 `build/reaction.vcd` 中的 7 拍命中，再看 `build/reaction_board.vcd` 中引脚极性怎样影响 LED |
| 核对整数神经元电路 | `python3 labs/observer/inspect_board.py --case neural`，再运行 `python3 labs/observer/neural_rtl/check.py` | 实板分类与主机 RTL 的 11,900 个时钟沿逐一比对 |

要重建同一版展台，在干净的采集版本依次运行 `python3 labs/observer/inspect_board.py --case all`、`python3 labs/scenes/run.py all`、`python3 tools/publish_examples.py`，再运行离线校验。采集版本可以从 `examples/evidence.json` 的 `provenance.git.commit` 查到。

## 环境与覆盖面

- 主机参考和归档复查使用 Python 3.9+ 标准库。重新上板使用 macOS 或 Linux、支持 Cortex-A9 裸机目标的 Clang、带 FTDI 与 Digilent HS2 脚本的 OpenOCD。真人游戏启动器使用 zsh。本次验证使用 macOS。
- FPGA 仿真和完整的五场景重跑需 Icarus Verilog（iverilog 和 vvp）。GTKWave 可查看波形；Vivado 和适配该底板的 XDC 用于进一步实现。依赖可从 PATH 查找；可选配置有 `CLANG`、`OPENOCD_ROOT`（xPack）、`ICARUS_ROOT` 及多适配器时的 `QIMING_JTAG_SERIAL`。实验无需云端服务或 AI 密钥。
- 实板证据包括 PS 按键电平、定时器、23 个场景的 440 个检查点和五个综合实验。各场景在 `python3 lab.py list` 中标明输入来源。音频与球场由电脑播放。新计时器已在主机做 RTL 仿真。
- 底板版次、PL 专用管脚及真实 PL 位流尚待确认。具备对应 XDC 与 Vivado 后可生成配对的 bit/ltx，导出 ILA CSV 核对真实命中。手册第 7 课列出 AXI、DDR/DMA、显示、通信和独立启动的验收标准。[PL 构建及抓取步骤](labs/rtl/README.md) · [完整学习路线](docs/handbook.zh-CN.md)
