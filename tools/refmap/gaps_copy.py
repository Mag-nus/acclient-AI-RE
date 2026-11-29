import sys,os,pickle,collections,bisect
R=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))+"/"
sys.path.insert(0,R+"tools")
from relnorm import load
D=os.getcwd()   # needs rel32.pkl and cnt.pkl here; their generators are not in this folder (see README.md)
jobs,res=pickle.load(open(os.path.join(D,'rel32.pkl'),'rb'))
cnt=pickle.load(open(os.path.join(D,'cnt.pkl'),'rb'))
b13,s13,_,rel13=load(R+"2013-09 11.4186/acclient.exe"); b15,s15,_,rel15=load(R+"2015-10 11.6096/acclient.exe")
def norm(b,rel,tlen):
    n=bytearray(b)
    for r in rel:
        if 0x1000<=r<0x1000+tlen: n[r:r+4]=b'\0\0\0\0'
    return n
n15=norm(b15,rel15,s15['.text'][1]); n13=norm(b13,rel13,s13['.text'][1])
for (t,va,l),pos in zip(jobs,res):
    tgt=n15 if t=='15' else n13
    for p in pos:
        if p+4<=va+l: tgt[p-0x400000:p-0x400000+4]=b'\0\0\0\0'
T15=bytes(n15[0x1000:0x1000+s15['.text'][1]])
anch=[]
for (va,l),c in cnt.items():
    if c==1 and l>=32:
        i=T15.find(bytes(n13[va-0x400000:va-0x400000+l])); anch.append((va,i+0x401000,l))
anch.sort()
# keep longest increasing subsequence in 2015 order (patience) to drop reordered anchors
import bisect
tails=[];idx=[];prev=[None]*len(anch)
for k,(a,b,l) in enumerate(anch):
    j=bisect.bisect_left(tails,b)
    if j==len(tails): tails.append(b); idx.append(k)
    else: tails[j]=b; idx[j]=k
    prev[k]=idx[j-1] if j>0 else None
seq=[];k=idx[-1]
while k is not None: seq.append(anch[k]); k=prev[k]
seq.reverse(); print('anchors',len(anch),'monotone kept',len(seq))
chg=[int(x,16) for x in open(sys.argv[1]).read().split()]
new15=[0x466D20,0x5D4740,0x5D4750,0x5B7F80,0x6A56F0,0x6A5790,0x6F2BF0,0x6F2E30]
tot=0; attributed=0; rows=[]
for (a,a2,l),(b,b2,lb) in zip(seq,seq[1:]):
    d=(b2-a2)-(b-a)
    if d==0: continue
    tot+=d
    inc=[hex(x) for x in chg if a<x<b]; nn=[hex(x) for x in new15 if a2<x<b2]
    if inc or nn: attributed+=d
    rows.append((d,hex(a),hex(b),inc,nn))
print('sum of gap deltas',tot,'attributed to gaps containing changed/new fns',attributed)
for r in sorted(rows,key=lambda r:-abs(r[0]))[:40]: print(r)
A=[r for r in rows if r[3] or r[4]]; N=[r for r in rows if not(r[3] or r[4])]
print('attributed rows',len(A),sum(r[0] for r in A),'other rows',len(N),'net',sum(r[0] for r in N),'abs',sum(abs(r[0]) for r in N))
for r in A: print(r)
# changed fns not inside any nonzero gap
covered={x for r in A for x in r[3]}|{x for r in A for x in r[4]}
print('not covered',[hex(x) for x in chg if hex(x) not in covered],[hex(x) for x in new15 if hex(x) not in covered])
