# Hijaiyyah Mathematics — Foundations supplement

Reproduction files for *Hijaiyyah Mathematics: From Geometric Classification to the Foundations of Hybit Computing*, Maulana Amratulloh (HMCL).

Start at the root of this checkout. The scripts use the paper's frozen [HM-28 table](data/hm28.csv), identical to [the repository table](../../data/hm28.csv) at publication, and [Figure 1 contours](tex/fig1.tex). The processor comparison reads the machine and RTL from the checkout passed as its final argument.

Use Python 3.11 with Icarus Verilog (iverilog and vvp on PATH). The first two checks use the Python standard library. In a virtual environment, run the following commands.

~~~sh
python -m pip install PyMuPDF==1.27.2 opencv-python==4.13.0.92 numpy==2.4.2
python supplements/foundations/evidence/recheck.py
python supplements/foundations/evidence/metric.py
python supplements/foundations/evidence/outlines.py
python supplements/foundations/evidence/codex_vs_scalar.py .
~~~

| Check | Expected observations |
|---|---|
| [Finite table](evidence/recheck.py) | 378 unordered pairs, 24 aggregate profiles, separating projections of size 6/18 and 8/14 |
| [Metric](evidence/metric.py) | Recomputes metric and Exomatrix results from the frozen coordinates |
| [Contours](evidence/outlines.py) | At scales 4, 8 and 16, loop counts agree for 28 glyphs and dot counts for 27. Inspect Kaf in outline-comparison.csv. |
| [Kernel comparison](evidence/codex_vs_scalar.py) | 4,704 software programs and four RTL input pairs. Without multiplier blocks the RTL inner product takes 14 cycles versus 57 via CGET or 59 via RAM. Operand loading is excluded. |

Generated CSV files are overwritten in the evidence directory. The outline test covers the supplied contours. The kernel comparison is a simulation and requires no physical board. See the [technical guide](../../docs/hybit-computing.md) for the field definitions and execution model.
