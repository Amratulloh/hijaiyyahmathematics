# Phase P7 — Trusted & Unsupported FPGA Configuration Resources

Resources outside the open-source Apicula `GW2A-18C` bitstream database remain explicit **Trusted Computing Base (TCB)** assumptions:

- Proprietary Gowin GW2A-18C silicon fuse-to-transistor implementation
- On-chip SRAM configuration controller & JTAG TAP physical state machine
- Global clock spine electrical skew, analog PLL VCO, and I/O pad electrical characteristics
- Hardened DSP MULT/ALU54 macros (explicitly NOT used in HCPU: built with `-nodsp`)
- Encrypted/secure bitstream modes (not used; plain documented Apicula `.fs` format)
