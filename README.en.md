# Qiming Zynq-7010 hands-on lab

[中文首页](README.md) · [Chinese field handbook](docs/handbook.zh-CN.md) · [Printable PDF](docs/handbook.zh-CN.pdf)

Learn the ALIENTEK Qiming Zynq-7010 (unit marked ATK91130A) by playing a reaction game, stepping through a Cortex-A9 program and designing a reaction timer in Verilog. The included gallery lets you hear a synthesized melody, replay a Pong match and inspect sampled GPIO. The eight-lesson Chinese handbook takes the same experiments through to board-specific PL implementation and system integration.

```mermaid
flowchart TD
    A["lab.py replay"] --> B["Python reference model"]
    C["Observer UI or CLI"] --> D["Compile ARM firmware and load OCM over OpenOCD"]
    D --> E["Cortex-A9 CPU0 executes each case"]
    E --> F["JTAG reads checkpoints and RAM"]
    F --> G["Four live values and validation records"]
    B --> G
    H["Five application labs"] --> I["CPU0 computes or samples, JTAG reads back"]
    I --> J["Images, audio, replay and protocol reports"]
    K["RTL testbench"] --> L["Icarus simulation and VCD"]
```

[Host entry](lab.py) · [Observer](labs/observer/engine.py) · [Firmware entry](labs/observer/entry.c) · [Applications](labs/scenes/run.py) · [RTL timer](labs/rtl/reaction_timer.sv)

## Start without hardware

Anyone can clone this repository to verify the archive, open the gallery or run the RTL simulation on their own computer. To run a hardware lab, connect a compatible Qiming 7010 over USB/JTAG to the computer running the observer. The observer listens on the loopback address. After cloning, the commands below work offline. On Linux, open the gallery in your browser.

```sh
git clone https://github.com/KAMCHIU-LAB/qiming-7010-lab.git
cd qiming-7010-lab
python3 tools/verify_examples.py
python3 lab.py replay uart
open examples/index.html
```

The verifier should print `PASS 23 scenarios, 440 archived checkpoints, RAM SHA-256 matches`. The second line verifies exhibit sizes and SHA-256 hashes. The run evidence records the Git commit, working tree status and tool versions at capture time. UART steps 10, 20 and 30 end in 65, 165 and −2 (a framing error). The gallery includes a 2.94-second melody and 420 Pong frames. [Run evidence](examples/evidence.json) · [Checkpoint archive](examples/checkpoints.json)

## Run the labs

Use one hardware job at a time. The loader requires the identified XC7Z010 in its verified Boot ROM idle loop with the scratch OCM window free. The handbook describes the preflight and restore checks.

| Task | Command from the repository root | Where to look |
| --- | --- | --- |
| Identify the current board | `./labs/scenes/jtag -f labs/scenes/board.cfg -c scan_chain -c shutdown` | Terminal reports PL and ARM debug TAPs |
| Predict and measure a physical key | `python3 lab.py keys` | Predict the pin and pressed level, then release, hold and release the same key. The terminal shows both GPIOs and saves the three samples with the prediction |
| Play the physical reaction game | `./labs/reaction/play.command` | Watch PS_LED0, press a PS user key and read terminal scores. Add `--self-test` for five scripted rounds |
| Inspect live checkpoints | `python3 labs/observer/inspect_board.py --serve` | Choose gpio or uart in the local browser, step and inspect registers |
| Run all five application labs | `python3 labs/scenes/run.py all` | Open the generated `labs/scenes/验收结果/打开实验台.html` |
| Simulate a PL timer | `python3 labs/rtl/sim.py` | Inspect the seven-tick hit in `build/reaction.vcd` and the effect of pin polarity on the LED in `build/reaction_board.vcd` |
| Cross-check an integer neuron | `python3 labs/observer/inspect_board.py --case neural` then `python3 labs/observer/neural_rtl/check.py` | Compare board scores with 11,900 simulated clock edges |

To reproduce the gallery, start from a clean checkout of the capture commit recorded in `examples/evidence.json` under `provenance.git.commit`. Run `python3 labs/observer/inspect_board.py --case all`, `python3 labs/scenes/run.py all` and `python3 tools/publish_examples.py` in order, then run the offline verifier.

## Requirements and evidence

- Offline reference and archive verification require Python 3.9+ and its standard library. Hardware runs require macOS or Linux, bare-metal ARM-capable Clang and OpenOCD with FTDI and the Digilent HS2 scripts. The game launcher uses zsh. This release was tested on macOS.
- Icarus Verilog (iverilog and vvp) runs RTL tests and the full five-lab suite. GTKWave is an optional viewer. Vivado and a verified board-specific XDC are required for PL implementation. Tools can be on PATH. Optional settings include `CLANG`, `OPENOCD_ROOT` (xPack), `ICARUS_ROOT` and `QIMING_JTAG_SERIAL` for multiple adapters. The labs run locally without API credentials.
- The physical run covers PS GPIO, the timer, 440 checkpoints in 23 scenarios and five application labs. Use `python3 lab.py list` to see the origin of each input. Audio playback and animation use the host. The timer RTL passed simulation.
- The carrier revision, PL pins, routed timing and an on-device bitstream still need verification. With verified carrier constraints and Vivado, build a paired bitstream and probe file, then check a physical HIT from the ILA CSV. Lesson 7 covers acceptance for AXI, DDR/DMA, displays, external communication and standalone boot. [PL build and capture](labs/rtl/README.md) · [Learning path](docs/handbook.zh-CN.md)
