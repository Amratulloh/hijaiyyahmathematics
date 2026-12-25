"""Measure ink topology before opening HM28. Run from any directory."""
import csv, re, sys
from pathlib import Path
import fitz, cv2, numpy as np
root=Path(__file__).resolve().parents[1]
def outlines():
    paths=[]
    for line in (root/'tex/fig1.tex').read_text(encoding='utf8').splitlines():
        if line.startswith(r'\fill'):
            rule,d=line.split('] ',1)
            rule='evenodd' if 'even odd' in rule else 'nonzero'
            d=d.rstrip(';').replace('--cycle',' Z M ').replace('..controls',' C ').replace('and',' ').replace('..',' ').replace('--',' L ')
            d='M '+d.replace('(',' ').replace(')',' ').strip().rstrip('M')
            assert not re.search('[a-z]',d) and d.strip().endswith('Z')
            paths.append(f'<path fill-rule="{rule}" d="{d}"/>')
        if line.startswith(r'\node'):
            assert paths
            yield ''.join(paths)
            paths=[]
    assert not paths

def measure(i,paths,scale):
    x,y=i%7*64-32,i//7*84-42
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="64" height="84" viewBox="{x} {y} 64 84">{paths}</svg>'
    with fitz.open(stream=svg.encode(),filetype='svg') as doc:
        pix=doc[0].get_pixmap(matrix=fitz.Matrix(scale,scale),colorspace=fitz.csGRAY)
        ink=(np.frombuffer(pix.samples,dtype=np.uint8).reshape(pix.height,pix.width)<128).astype(np.uint8)
    assert ink.any() and not (ink[[0,-1]].any() or ink[:,[0,-1]].any())
    n,labels,stats,centres=cv2.connectedComponentsWithStats(ink,connectivity=8)
    body=1+np.argmax(stats[1:,4])
    holes=cv2.connectedComponents((labels!=body).astype(np.uint8),connectivity=4)[0]-2
    return n-2,holes
print('Versions',sys.version.split()[0],fitz.VersionBind,cv2.__version__,np.__version__)
measured={(k,i):measure(i,shape,k) for i,shape in enumerate(outlines()) for k in [4,8,16]}
assert len(measured)==84
with (root/'data/hm28.csv').open(encoding='utf-8-sig') as f:
    rows=list(csv.DictReader(f))
assert len(rows)==28
with (root/'evidence/outline-comparison.csv').open('w',newline='',encoding='utf8') as f:
    writer=csv.writer(f)
    writer.writerow(['pixels_per_unit','index','letter','components_minus_one','A_N','holes','Qc','both_match'])
    for k in [4,8,16]:
        scores=[]
        for i,row in enumerate(rows):
            n,q=measured[k,i]
            a,b=int(row['An']),int(row['Qc'])
            scores.append((n==a,q==b,n==a and q==b))
            writer.writerow([k,i+1,row['Name'],n,a,q,b,int(scores[-1][-1])])
            if not scores[-1][-1]:print(k,row['Name'],n,a,q,b)
        print(k,tuple(map(sum,zip(*scores))))

from itertools import combinations, product
from operator import itemgetter
from math import comb
A=[list(map(int,list(r.values())[4:22])) for r in rows]
assert all(measured[k,i]==(a[14]+a[17],a[13]) for k in (4,8,16) for i,a in enumerate(A))
assert [i for i,a in enumerate(A) if a[17]]==[21]
M=[a.copy() for a in A]
for i,a in enumerate(M):
    a[14]=measured[8,i][0]
remaining=M[:21]+M[22:]
witnesses=[(5,22),(4,6),(17,27),(15,23),(7,9),(5,17)]
blocks=[[j for j in range(18) if M[a][j]!=M[b][j]] for a,b in witnesses]
assert len(set(sum(blocks,[])))==sum(map(len,blocks)) and len(list(product(*blocks)))==64
def separates(table,cols):
    return len(set(map(itemgetter(*cols),table)))==len(table)
survivors=[c for c in product(*blocks) if separates(remaining,c)]
assert len(survivors)==8
for c in survivors:
    assert separates(A,c) and not separates(M,c)
    th,n,d,k,q,ak=c
    assert (th,d,ak)==(0,14,15)
    proj=itemgetter(th,d,ak,n,k,q)
    assert proj(M[1])==proj(M[21])==(2,1,1,0,0,0)
    assert separates(M,c+(17,))
# Independent exhaustive enumeration, without witness pruning.
for k in (6,7):
    good=[c for c in combinations(range(18),k) if separates(M,c)]
    print(k,comb(18,k),len(good))
    assert len(good)=={6:0,7:88}[k]
with (root/'evidence/proxy-optima.csv').open('w',newline='',encoding='utf8') as f:
    w=csv.writer(f)
    headers=list(rows[0])[4:22]
    headers[14]='D'
    w.writerow(['column_'+str(i) for i in range(1,8)])
    w.writerows([[headers[j] for j in cols] for cols in good])


assert rows[1]['Name']=='Ba' and rows[21]['Name']=='Kaf'
assert A[1][4:9]==[0,1,0,0,0] and A[21][4:9]==[0,0,0,1,0]
assert [j for j in range(14) if A[1][j]!=A[21][j]]==[3,5,7,9]
line_sets=set()
for c in survivors:
    assert len(set(map(itemgetter(*c),M)))==27
    for j in (5,7):
        selected=tuple(sorted(c+(j,)))
        assert 17 not in selected and separates(M,selected) and selected in good
        line_sets.add(selected)
assert len(line_sets)==16
with (root/'evidence/line-type-extensions.csv').open('w',newline='',encoding='utf8') as f:
    w=csv.writer(f)
    w.writerow(['column_'+str(i) for i in range(1,8)])
    w.writerows([[headers[j] for j in cols] for cols in sorted(line_sets)])
print('Verified 8 extensions with Kx and 8 with Ka, all without H_star.')
