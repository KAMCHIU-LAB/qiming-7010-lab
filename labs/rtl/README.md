# Reaction timer on the PL

Run `python3 labs/rtl/sim.py` from the repository root. The timer and board-top
testbenches write `build/reaction.vcd` and `build/reaction_board.vcd`. The board
test drives the physical reset and key inputs for active-low and active-high
configurations and checks the LED, synchronized reset release, glitch rejection,
and latched hit, early-press, and timeout states.

## Build a bitstream and optional ILA probes

Set `PART` to the full FPGA part name, `XDC` to the verified carrier constraints,
and `CLK_HZ` to the measured or documented free-running PL clock frequency in
Hz. Confirm the carrier revision against the schematic. The XDC must define
the primary clock on `clk` and assign the package pin and I/O standard of `clk`,
`key_pin`, `reset_pin`, and `led_pin`. Set each polarity flag to `1` for
active-low or `0` for active-high.

```sh
vivado -mode batch -source labs/rtl/build.tcl -tclargs \
  "$PART" "$XDC" "$CLK_HZ" "$KEY_LOW" "$RESET_LOW" "$LED_LOW" ila
```

Vivado prints the paths to `reaction.bit` and its matching `reaction.ltx` after
a successful ILA build. Take both files from that run's directory under
`build/vivado/ila/`. Timing, I/O, and DRC reports are in the same directory.
Omit the final `ila` argument to build `build/vivado/reaction.bit` with the
standard six-argument command.

## Capture one actual hit

1. In Vivado Hardware Manager, select the board's FPGA and provide the bitstream
   and matching probe file from the same run in **Program Device**. Select the
   `reaction_ila` core once it is discovered. The ILA and debug hub use the
   timer's buffered PL clock, so that clock must be running during capture.
2. Add a basic trigger on `state == 2` (`010` in binary) and set the trigger
   position to 512 in the 1024-sample window. Hold reset to clear any previous
   result, arm the ILA, then release reset. Wait for the LED cue and press the
   key. The `HIT` trigger
   catches the latched score even when the cue-to-press interval exceeds the
   capture window.
3. Inspect `state` and `result_cycles` in the captured waveform. Set both probe
   radices to **Unsigned Decimal**, export the waveform as CSV, and run the
   check below against that capture. A pass reports a sample with `HIT` and a
   positive `result_cycles`. Divide the cycles by `CLK_HZ` to get seconds.

```sh
python3 labs/rtl/check_ila.py "$CAPTURE_CSV"
```

[AMD guide to non-project ILA insertion](https://docs.amd.com/r/2023.1-English/ug908-vivado-programming-debugging/Debug-Core-Insertion-in-Non-Project-Mode)
· [AMD guide to exporting ILA data](https://docs.amd.com/r/2024.2-English/ug908-vivado-programming-debugging/Using-Waveform-ILA-Trigger-and-Export-Features)
