"""Recompute the values of the Hijaiyyah Vector Metric and of the Exomatrix quoted in the article.
Standard library only; every value comes from data/hm28.csv."""
import csv, itertools, math
from collections import Counter, defaultdict
from fractions import Fraction as Fr
from pathlib import Path
rows = list(csv.reader((Path(__file__).resolve().parents[1] / "data/hm28.csv").open(encoding="utf-8-sig")))[1:]
name = [r[2] for r in rows]; V = [tuple(map(int, r[4:22])) for r in rows]; X = [v[:14] for v in V]; I = range(28)
ix = {n: i for i, n in enumerate(name)}
def P(k, v): print(f"{k}: {v}")
BL = {"Theta": range(0, 1), "N": range(1, 4), "K": range(4, 9), "Q": range(9, 14)}
U = lambda v: v[10] + v[11] + v[12] + 4*v[13]
dot = lambda x, y: sum(a*b for a, b in zip(x, y))
pairs = list(itertools.combinations(I, 2)); D = lambda i, j: sum((a-b)**2 for a, b in zip(X[i], X[j]))
def nm(p): return tuple(name[i] for i in p)
# Vektronometry
A = [(v[14], v[15], v[16]) for v in V]
def kind(a):
    n, k, q = a; m = max(a); s = sum(x > 0 for x in a)
    if s == 1: return "pure " + "dot line curve".split()[[x > 0 for x in a].index(True)]
    if n == k == q: return "balanced"
    return ("dot line curve".split()[a.index(m)] + " dominant") if a.count(m) == 1 else "partly balanced"
P("components total", (sum(map(sum, A)), [sum(a[i] for a in A) for i in range(3)]))
P("types", dict(Counter(map(kind, A))))
nb = {b: [sum(x[i]**2 for i in r) for x in X] for b, r in BL.items()}
P("sum of squared norms by block", ({b: sum(v) for b, v in nb.items()}, sum(dot(x, x) for x in X)))
P("all turning from loops", [name[i] for i in I if X[i][0] and 4*X[i][13] == X[i][0]])
P("norm range", (min((dot(x, x), name[i]) for i, x in enumerate(X)), max((dot(x, x), name[i]) for i, x in enumerate(X))))
# Normvektor
one = defaultdict(list)
for i, j in pairs:
    b = [k for k, r in BL.items() if any(X[i][t] != X[j][t] for t in r)]
    if len(b) == 1: one[b[0]].append((name[i], name[j]))
P("pairs differing in one block", {k: (len(v), v if len(v) < 5 else "") for k, v in one.items()})
def diag(a, b): return [sum((X[ix[a]][t]-X[ix[b]][t])**2 for t in r) for r in BL.values()]
for p in (("Ba", "Ta"), ("Ba", "Jim"), ("Alif", "Ba"), ("Dal", "Ra"), ("Sin", "Shad"), ("Alif", "Haa")): P("blocks of D " + "-".join(p), (diag(*p), sum(diag(*p))))
P("polarization", sum(2*dot(X[i], X[j]) == dot(X[i], X[i]) + dot(X[j], X[j]) - D(i, j) for i, j in pairs))
# Intrametric
d1 = lambda i, j: sum(abs(a-b) for a, b in zip(X[i], X[j])); dH = lambda i, j: sum(a != b for a, b in zip(X[i], X[j]))
for n, f in (("d2^2", D), ("d1", d1), ("dH", dH)):
    m = max(f(*p) for p in pairs); lo = min(f(*p) for p in pairs)
    P("max " + n, (m, [nm(p) for p in pairs if f(*p) == m])); P("min " + n, (lo, sum(f(*p) == lo for p in pairs)))
P("Ba-Ta d2^2,d1,dH", (D(1, 2), d1(1, 2), dH(1, 2)))
P("dH<=d1<=d2^2", all(dH(*p) <= d1(*p) <= D(*p) for p in pairs))
P("pairs at distance one", [nm(p) for p in pairs if D(*p) == 1])
P("orthogonal pairs", (sum(dot(X[i], X[j]) == 0 for i, j in pairs), all("Alif" in nm(p) for p in pairs if dot(X[p[0]], X[p[1]]) == 0)))
P("triangle d2,d1,dH", tuple(sum((math.sqrt(D(i, k)) <= math.sqrt(D(i, j)) + math.sqrt(D(j, k)) + 1e-12) if f is D else f(i, k) <= f(i, j) + f(j, k) for i in I for j in I for k in I) for f in (D, d1, dH)))
near = {}
for i in I:
    m = min(D(i, j) for j in I if j != i); near[name[i]] = (m, [name[j] for j in I if j != i and D(i, j) == m])
P("letters with a neighbour at 1", sum(v[0] == 1 for v in near.values())); P("nearest", near)
def rank(M, p=None):
    M = [[Fr(x) if p is None else x % p for x in r] for r in M]; r = 0
    for c in range(len(M[0])):
        q = next((i for i in range(r, len(M)) if M[i][c]), None)
        if q is None: continue
        M[r], M[q] = M[q], M[r]
        for i in range(r+1, len(M)):
            f = M[i][c]/M[r][c]; M[i] = [a - f*b for a, b in zip(M[i], M[r])]
        r += 1
    return r
G = [[dot(x, y) for y in X] for x in X]
P("rank Gram, M14, M18", (rank(G), rank(X), rank(V)))
mu = [Fr(sum(x[t] for x in X), 28) for t in range(14)]; P("column sums", [sum(x[t] for x in X) for t in range(14)])
P("distance to mean", sorted((round(math.sqrt(sum((a-b)**2 for a, b in zip(x, mu))), 2), name[i]) for i, x in enumerate(X))[::27])
# Aggregametric
def cod(w): return tuple(map(sum, zip(*(V[ix[a]] for a in w))))
for w in (("Ba", "Sin", "Mim"), ("Alif", "Lam", "Lam", "Haa")): c = cod(w); P("word " + "-".join(w), (c, "U,rho", U(c), c[0]-U(c), "A", c[14:17]))
S = defaultdict(list)
for i, j in itertools.combinations_with_replacement(I, 2): S[tuple(a+b for a, b in zip(V[i], V[j]))].append(nm((i, j)))
cl = [v for v in S.values() if len(v) > 1]
P("two-letter sums, classes, multisets", (len(S), len(cl), sum(map(len, cl)), max(map(len, cl))))
up = [(i, j) for i in I for j in I if tuple(b-a for a, b in zip(V[i], V[j])) == (0, 1) + (0,)*12 + (1, 0, 0, 0)]
P("one upper dot added", [nm(p) for p in up])
fam = {tuple(a+b for a, b in zip(V[p[0]], V[q[1]])) for p, q in itertools.combinations(up, 2)}
P("classes from upper dots / others", (len(fam), [v for k, v in S.items() if len(v) > 1 and k not in fam], [v for v in cl if len(v) == 3]))
# Exometric
def E(v):
    u = U(v); return [[v[0], v[1], v[4], v[9], v[17]], [u, v[2], v[5], v[10], 0], [v[0]-u, v[3], v[6], v[11], 0], [0, 0, v[7], v[12], v[15]], [0, v[14], v[8], v[13], v[16]]]
def R(e): return (e[0][0] == e[1][0]+e[2][0], e[4][1] == e[0][1]+e[1][1]+e[2][1], e[3][4] == sum(e[t][2] for t in range(5)), e[4][4] == sum(e[t][3] for t in range(5)), e[1][0] == e[1][3]+e[2][3]+e[3][3]+4*e[4][3])
P("R1-R5 on the alphabet", sum(sum(R(E(v))) for v in V))
seen = Counter(); tot = 0; sig = defaultdict(set)
for v in V:
    for r in range(5):
        for c in range(5):
            e = E(v); e[r][c] += 1; sig[(r, c)].add(tuple(k+1 for k, t in enumerate(R(e)) if not t))
P("cells by failure pattern", Counter(next(iter(s)) if len(s) == 1 else "varies" for s in sig.values()))
P("entry sum identity", sum(sum(map(sum, E(v))) == 2*(v[0]+v[14]+v[15]+v[16])+v[17] for v in V))
phi = [sum(a*a for r in E(v) for a in r) for v in V]
P("Phi > norm, Phi Jim, Haa", (sum(phi[i] > dot(X[i], X[i]) for i in I), phi[ix["Jim"]], phi[ix["Haa"]]))
def mul(a, b, p=None): return [[(sum(a[i][k]*b[k][j] for k in range(5)) % p) if p else sum(a[i][k]*b[k][j] for k in range(5)) for j in range(5)] for i in range(5)]
def charpoly(a):
    n = 5; M = [[Fr(0)]*n for _ in range(n)]; c = [Fr(1)]
    for k in range(1, n+1):
        M = mul(a, M); M = [[M[i][j] + (c[-1] if i == j else 0) for j in range(n)] for i in range(n)]
        AM = mul(a, M); c.append(-sum(AM[i][i] for i in range(n))/k)
    return [int(x) for x in c]
P("char poly of E(Jim)", charpoly(E(V[ix["Jim"]]))); P("letters with det 0", sum(charpoly(E(v))[-1] == 0 for v in V))
def period(a, p):
    a = [[x % p for x in r] for r in a]; s = {}; m = a; k = 1
    while (t := tuple(map(tuple, m))) not in s: s[t] = k; m = mul(m, a, p); k += 1
    return s[t], k - s[t]
for p in (2, 5):
    q = {n: period(E(V[ix[n]]), p) for n in name}; m = max(b for _, b in q.values()); P(f"max (tail, period) over GF({p})", {n: v for n, v in q.items() if v[1] == m})
# Codex space
P("letters with rho=0", [name[i] for i in I if V[i][0] == U(V[i])]); P("sum Theta,U,rho", (sum(v[0] for v in V), sum(map(U, V)), sum(v[0]-U(v) for v in V)))
P("H*=K_a on all rows", all(v[17] == v[7] for v in V))
