# Hijaiyyah Mathematics

**HOM · Hijaiyyah Operating Machine** is an English desktop application for exploring the 28 canonical letters, their 18-component vectors and the LISAN programming language.

![Interactive Exomatrix view with 28 Hijaiyyah letters](docs/exomatrix.png)

## Run locally

Use Python 3.11 or newer with Tk on a graphical desktop. From the repository root run

~~~sh
python -m pip install -r hom-gui-en/requirements.txt
python hom-gui-en/launch_hom_en.py --tour
~~~

On Windows, open [Launch-HOM.cmd](hom-gui-en/Launch-HOM.cmd) for the workbench, [Tour-HOM.cmd](hom-gui-en/Tour-HOM.cmd) for all 17 examples or [Exomatrix-3D.cmd](hom-gui-en/Exomatrix-3D.cmd) to explore energy by letter. Use F1 for the guide and Esc to return.

See the [complete operating instructions](hom-gui-en/README.md) for examples, optional RTL simulation and tests. This repository contains the desktop edition and its runtime data.

## LISAN compiler and FPGA verification

[Proofs, assumptions and reproduction steps](formal/README.md) · [Recorded checks](formal/evidence.json)

The LISAN IDE includes a **Compiler & FPGA** panel. Verification is partial. The arithmetic model uses 32-bit words. Hardware checks cover 11 opcodes in a decode/execute fixture before and after Gowin mapping. Full compiler and physical FPGA equivalence remain open.

## Credits

- Author and designer — Maulana Amratulloh
- Laboratory — Hijaiyyah Mathematical Computing Laboratory (HMCL)
- Legal entity — Amratulloh International Academy Foundation
- [Proprietary Software License](LICENSE) — All Rights Reserved
