import pickle, collections, bisect, struct, re
from lib import *
b13=Build(P13,'13'); b15=Build(P15,'15')
d=pickle.load(open('step5.pkl','rb')); p=pickle.load(open('prop4.pkl','rb')); t=pickle.load(open('tp.pkl','rb'))
pairs=t['pairs']; rev=t['rev']; M=p['Mdata']
s13=d['s13']; n13={k[0]:k[1] for k in s13}; m13={k[0]:v[1] for k,v in s13.items()}
sg13={k[0]:v[0] for k,v in s13.items()}; sg15={k[0]:v[0] for k,v in d['s15'].items()}
st13=sorted(n13); st15=sorted(k[0] for k in d['s15'])
pdb=load_pdb(); nm=collections.defaultdict(set)
for va,ln,name,mi in pdb['procs']: nm[va].add(name)
pubs=collections.defaultdict(set)
for k,v in pdb['pubs'].items(): pubs[v].add(k)
# 1. edges
ne=0; nr=0; njt=0
for c13,c15 in p['pairs'].items():
    if sg13[c13]!=sg15[c15]: continue
    ne+=len(m13[c13])
    for o in b13.reloc_offs(c13,n13[c13]):
        if 0<=o<=n13[c13]-4:
            nr+=1
            tt=b13.u32(c13+o)
            if b13.tlo<=tt<b13.thi: njt+=1
print('identical-body chunk pairs:',sum(1 for a,b in p['pairs'].items() if sg13[a]==sg15[b]),'rel32 edges checked:',ne,'relocated dwords in code checked:',nr,'of which code-pointer relocs:',njt)
# 2. BSS map monotonicity
va,vs,ro,rs=b13.secs['.data']; bss_lo=BASE+va+rs
bss=sorted((a,b) for a,b in M.items() if a>=bss_lo and b13.sec_of(a)=='.data')
deltas=[b-a for a,b in bss]
print('BSS anchors',len(bss),'distinct deltas',len(set(deltas)),'range',hex(min(deltas)),hex(max(deltas)))
inv=sum(1 for i in range(len(bss)-1) if bss[i+1][1]<=bss[i][1])
print('order inversions in 2015 address order:',inv)
out=[]
for i in range(1,len(bss)-1):
    if deltas[i]!=deltas[i-1] and deltas[i]!=deltas[i+1]: out.append((hex(bss[i][0]),hex(bss[i][1]),hex(deltas[i-1]),hex(deltas[i]),hex(deltas[i+1])))
print('isolated delta outliers:',len(out),out[:12])
runs=[]
for (a,b),dl in zip(bss,deltas):
    if runs and runs[-1][2]==dl: runs[-1][1]=a; runs[-1][3]+=1
    else: runs.append([a,a,dl,1])
print('delta runs',len(runs)); print([(hex(r[0]),hex(r[1]),hex(r[2]),r[3]) for r in runs][:40])
# initialized data anchors: order inversions
ini=sorted((a,b) for a,b in M.items() if a<bss_lo)
print('initialised-data anchors',len(ini))
# 3. ElementalMod refs
def refs(b,lo,hi):
    o=[]
    for r in b.relocs:
        f=b.r2f(r)
        if f is None or f+4>len(b.img): continue
        x=struct.unpack_from('<I',b.img,f)[0]
        if lo<=x<hi: o.append((r+BASE,x))
    return o
def own(va):
    i=bisect.bisect_right(st13,va)-1; return st13[i]
print('ElementalModPKModifier 2013 0x822C50 pubs:',pubs.get(0x822C50),'refs:',[(hex(x),sorted(nm.get(own(x),['?']))[0][:50]) for x,_ in refs(b13,0x822C50,0x822C58)])
print('30-entry table fn:',sorted(nm.get(own(0x58B68E),['?'])),sorted(nm.get(own(0x58BA68),['?'])))
# 4. callers of new functions in 2015
def callers(b,st,target):
    out=[]; img=b.img
    lo=b.tlo-BASE; hi=b.thi-BASE; pos=lo
    while True:
        j=img.find(b'\xE8',pos,hi)
        if j<0: break
        if (j+5+struct.unpack_from('<i',img,j+1)[0]+BASE)&0xffffffff==target: out.append(j+BASE)
        pos=j+1
    return out
for tg in (0x466D20,0x5B7F80,0x5D4740,0x5D4750,0x6A56F0,0x6A5790):
    cs=callers(b15,st15,tg)
    rr=refs(b15,tg,tg+1)
    def c15(x):
        i=bisect.bisect_right(st15,x)-1; return st15[i]
    print('new fn %08X: E8 callers'%tg,[(hex(x),sorted(nm.get(rev.get(c15(x)),['?']))[0][:45]) for x in cs],' pointer refs',[(hex(x),b15.sec_of(x)) for x,_ in rr])
