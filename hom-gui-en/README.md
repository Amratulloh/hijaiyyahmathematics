# HOM English desktop · HM-28

Open the interactive **Alphabet atlas** to explore the 28 Hijaiyyah letters and their 18-component vectors. The desktop runs locally with Python and Tk. The supplied gold HOM mark, HMCL wordmark and sail are in [assets](assets/).

## Authorship and intellectual property

| Role | Details |
| --- | --- |
| Author and designer | Maulana Amratulloh |
| Laboratory | Hijaiyyah Mathematical Computing Laboratory (HMCL) |
| Legal entity | Amratulloh International Academy Foundation |
| Software license | [Proprietary Software License](../LICENSE) — All Rights Reserved |
| Software copyright | © 2026 Hijaiyyah Mathematical Computing Laboratory (HMCL) |
| Patent declaration | [Master Table MH-28-v.1.0-HC18D, March 2026](../release/HL-18E-v1.0/PATENT_RELEASE.md) |

The project declaration does not list a patent number. Release & Diagnostics displays the attribution in Report, Manifest and Citation and includes it in exported reports.

## Start

Keep the extracted folders together. From the project root, use Python 3.11 or newer with Tk and a graphical desktop. On Windows, double-click [Launch-HOM.cmd](Launch-HOM.cmd) once the dependencies are installed.

~~~powershell
python -m pip install -r hom-gui-en/requirements.txt
python hom-gui-en/launch_hom_en.py
~~~

To start directly in a workbench, append \`--view lisan_ide\`, \`--view release\` or \`--view audit\`. Check the Tk installation with \`python -m tkinter\`. For RTL simulation, install Icarus Verilog and make both \`iverilog\` and \`vvp\` available on PATH.

## Explore

- Drag the sky to orbit. Use the wheel or the plus and minus buttons to zoom. Rotate or Space starts and pauses movement. Reset restores the initial view.
- Select a letter or use Left and Right with the atlas focused. The inspector shows its guard result, turning, U, residue and vector from HM-28. **Inspect letter** opens that entry in Letter Explorer. Orbital positions are illustrative. They do not measure similarity.
- Press **Ctrl+K** to find any module. **F11** toggles full screen. The menu button changes sidebar width. Hover over an icon for its name. Workbenches with large controls have scrollbars on small screens.

| Group | Modules |
| --- | --- |
| Workspace | Overview, Mathematical Audit, Letter Explorer, Master Table, Geometry Lab, Five Fields, String Integral, Formal Theorems |
| Programming | LISAN IDE, HC IDE, HISA Machine, Bytecode Explorer, .hcell / HPG1 |
| System | CSGI Skeleton, HISAB Protocol, Release & Diagnostics, Dataset Export |

## 3D guides and automated examples

Double-click [Tour-HOM.cmd](Tour-HOM.cmd) on Windows or run `python hom-gui-en/launch_hom_en.py --tour` from the project root to start a guided tour automatically.

Open [Exomatrix-3D.cmd](Exomatrix-3D.cmd) for the energy plot, or use the options --view five_fields --guide with the launcher.

Each module has a **Workbench** and a **3D Guide**. Press **F1** to switch. The guide runs a fixed local exercise, plots the output and explains how to reproduce it manually. Open **Workbench** or press **Esc** to return. Your current editor text and diagnostic report stay in the workbench.

- **Run example** recalculates this module’s example and starts a rotating walkthrough. **Play** replays the displayed result. **Pause** and **Resume** control the walkthrough.
- **Tour all 17** starts at Overview and advances through the examples in sidebar order. **Stop tour** ends automatic navigation. Changing modules also ends the tour. A local calculation already underway can finish in the background.
- In Five Fields and Master Table, select a raised Hijaiyyah letter above its column to read the exact value. Other charts show their input letters or an alphabet reference above the graph.
- Drag to change the viewing angle, scroll to zoom, or press **Reset** to restore the camera. Select a column, a result row, or use the arrow keys to inspect a value. The gold highlight identifies the selected value. Heights are scaled to the highest value within each example.
- Examples use separate evaluator and machine instances. They never run your editor text, save exports, or send commands to a board. CSGI uses the Jim glyph in the project's data/kfgqpc/glyphs directory and can take longer to compute.

| Module | Automated exercise |
| --- | --- |
| Overview | Decompose the turning count of Jim into U and residue. |
| Mathematical Audit | Count passes for six guards across 28 letters. |
| Letter Explorer | Inspect all 18 components of Jim. |
| Master Table | Compare turning counts for every letter. |
| Geometry Lab | Compare Ba and Sin with three distance metrics. |
| Five Fields | Calculate exomatrix energy for every letter. |
| String Integral | Sum the vectors for بسم. |
| Formal Theorems | Run five finite tests and display their outcomes. |
| LISAN IDE | Run 7 + 5 through the evaluator and HVM. |
| HC IDE | Evaluate Hello Hybit and plot the Ba vector. |
| HISA Machine | Step through Load Ba to HALT. |
| Bytecode Explorer | Decode the fields of 40000001. |
| .hcell / HPG1 | Inspect the first benchmark and verify its container. |
| CSGI Skeleton | Count skeleton pixels in 36 regions of Jim. |
| HISAB Protocol | Serialize Ba and compare the decoded vector. |
| Release & Diagnostics | Run a separate local check and plot each status. |
| Dataset Export | Measure JSON, CSV and manifest sizes in memory. |

## Run LISAN

Choose one of 17 examples or open a UTF-8 \`.hij\` file. Save preserves outer blank lines. Compact and Spaced are explicit formatting actions.

- **Run · HVM** compares evaluator and virtual machine results and checks HPG1 raw and overlay outputs. **Run · RTL** requests a third result from Verilog simulation. A missing simulator yields **RTL SKIPPED**. A disagreement yields **MISMATCH**.
- **Abstract** runs the evaluator with unbounded integer semantics subject to resource limits. In Minsky experiments, counters must be nonnegative. A single base-28 literal accepts up to 28 digits. Hardware mode uses unsigned arithmetic modulo 2³².
- The [Lean source](../bahasa-hijaiyyah/hasil/formal/Simulation.lean) describes a two-counter simulation theorem for the abstract model. A successful execution only covers its chosen input. Establishing full correspondence with the Python implementation, compiler and physical FPGA requires separate work.

## Compiler and FPGA checks

Open **LISAN IDE → Compiler & FPGA**. Use **Check demo** for two wrapping arithmetic examples or **Check editor** for the current source. Enable RTL simulation to include Icarus. **Run proof suite** replays the scoped checks with external tools. The archived result is separate from the current run.

See the [verification guide](../formal/README.md) for supported syntax, prerequisites and remaining obligations. The panel reports partial coverage even when all checks pass.

## Check and export

In **Release & Diagnostics**, choose **Run checks**. **Export report** saves the most recent check snapshot, including failures, even after viewing another page. Before the first run the status is **NOT CHECKED**. A failed check gives **INCOMPLETE**. All 16 local comparisons (including RFC 8032 Ed25519 verification of the `MA-SIG` author seal) must pass for **CHECKS PASSED**.

Checks cover the in-memory dataset, ROM, structural properties, example files, model source, selected hardware files, and the detached Ed25519 author signature (`release/HL-18E-v1.0/MA-SIG.pub.pem` + `RELEASE_SEAL.txt.sig`). File digests compare against the local baseline. The application does not rerun Lean or measure a live board. The December 2026 hardware counts are historical. See the [evidence index](../bahasa-hijaiyyah/hasil/README.md).

## Test the desktop

~~~powershell
python -m pip install pytest
python -B -m pytest -o addopts= -p no:cacheprovider hom-gui-en/tests -q
~~~

The GUI tests need an active display. The source bundle includes project modules, data and diagnostic references. Python, third-party packages and optional toolchains are external.
