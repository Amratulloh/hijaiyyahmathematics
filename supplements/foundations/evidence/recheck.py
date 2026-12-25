"""Recompute every finite mathematical value quoted in the article. Standard library only."""
import csv, itertools, math
from fractions import Fraction
from pathlib import Path
rows = list(csv.reader((Path(__file__).resolve().parents[1] / "data/hm28.csv").open(encoding="utf-8-sig")))[1:]
name = [r[2] for r in rows]; X = [tuple(map(int, r[4:22])) for r in rows]; I = range(28)
def U(v): return v[10] + v[11] + v[12] + 4*v[13]
def ok(v): return (v[14] == sum(v[1:4]) and v[15] == sum(v[4:9]) and v[16] == sum(v[9:14]) and v[0] >= U(v)
                   and (v[6] == 0 or v[13] > 0) and (v[8] == 0 or v[13] > 0))
def P(k, v): print(f"{k}: {v}")
assert len(set(X)) == 28 and all(map(ok, X))
rho = [v[0] - U(v) for v in X]
P("rho histogram", {k: rho.count(k) for k in sorted(set(rho))})
P("T premise", [name[i] for i in I if X[i][6] or X[i][8]])
P("theta histogram", {k: [v[0] for v in X].count(k) for k in range(9)})
def rank(M):
    M = [[Fraction(x) for x in r] for r in M]; r = 0
    for c in range(len(M[0])):
        p = next((i for i in range(r, len(M)) if M[i][c]), None)
        if p is None: continue
        M[r], M[p] = M[p], M[r]
        for i in range(r+1, len(M)):
            q = M[i][c]/M[r][c]; M[i] = [a - q*b for a, b in zip(M[i], M[r])]
        r += 1
    return r
P("rank 14/18", (rank([v[:14] for v in X]), rank(X)))
d2 = {(i, j): sum((a-b)**2 for a, b in zip(X[i][:14], X[j][:14])) for i, j in itertools.combinations(I, 2)}
P("pairs", len(d2)); P("min d2", (min(d2.values()), sum(x == min(d2.values()) for x in d2.values())))
P("max d2", [(name[i], name[j], x) for (i, j), x in d2.items() if x == max(d2.values())])
prof = {}
for i in I: prof.setdefault((X[i][0], *X[i][14:17]), []).append(i)
P("profiles", len(prof))
for k, g in prof.items():
    if len(g) > 1:
        a, b = g; m = sum(x*x for x in X[a][:14]); c = sum(x*y for x, y in zip(X[a][:14], X[b][:14]))
        assert d2[a, b] == 2
        P("  merged", (name[a], name[b], k, m, f"{c}/{m}", round(math.degrees(math.acos(c/m)), 2)))
for cols, label in ((18, "M18"), (14, "M14")):
    need = [sum(1 << c for c in range(cols) if X[i][c] != X[j][c]) for i, j in itertools.combinations(I, 2)]
    tried = 0
    for k in range(1, cols+1):
        hits = [s for s in itertools.combinations(range(cols), k) if all(n & sum(1 << c for c in s) for n in need)]
        if hits: P(f"minimal set {label}", (k, len(hits), "smaller sets incl. empty:", tried+1)); break
        tried += math.comb(cols, k)
sums = {}
for i, j in itertools.combinations_with_replacement(I, 2):
    sums.setdefault(tuple(a+b for a, b in zip(X[i], X[j])), []).append((i, j))
mult = [len(v) for v in sums.values()]
P("two-letter sums", (sum(mult), len(sums), {m: mult.count(m) for m in sorted(set(mult))}))
def F(v): return (v[0]-U(v), *v[1:14], v[17])
bad = 0
for x, y in itertools.product(X, X):
    m = [max(a, b) for a, b in zip(x[:14], y[:14])]
    bad += m[0] < m[10]+m[11]+m[12]+4*m[13]
    assert ok(tuple(a+b for a, b in zip(x, y)))
P("raw maxima violating G4", bad)
flips = det = 0
for v in X:
    for c in range(18):
        for b in range(4):
            w = list(v); w[c] ^= 1 << b; flips += 1; det += not ok(w)
P("single bit flips detected", (flips, det, round(100*det/flips, 1)))
P("detected by one parity bit", (flips, flips))
pack = [int("".join(f"{c:x}" for c in v), 16) for v in X]
P("min Hamming distance", min(bin(a ^ b).count("1") for a, b in itertools.combinations(pack, 2)))
P("index bits for 28 letters", math.ceil(math.log2(28)))
P("largest entry", max(max(v) for v in X)); P("copies safe in 8 bits", 255 // max(max(v) for v in X))
fa, ha = X[name.index("Fa")], X[name.index("Ha")]
P("Fa - Ha residue", (all(a >= b for a, b in zip(fa, ha)), rho[name.index("Fa")] - rho[name.index("Ha")]))
P("all-letter sum theta, U", (sum(v[0] for v in X), sum(map(U, X)), max(map(sum, zip(*X)))))

# Appendix A: Q_p against Q_s/Q_a from the turning outside loops and additional curves, and the accompanying line
C = [v for v in X if v[9] + v[11] + v[12]]
P("curve criterion", (len(C), sum((v[9] > 0) == (v[0] - 4*v[13] - v[10] >= 2 or v[5] > 0) for v in C),
   [sum(v[k] for v in C) for k in (9, 11, 12)]))
