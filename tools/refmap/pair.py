import pickle, collections, bisect
from lib import *
d=pickle.load(open('step4.pkl','rb'))
pdb=load_pdb()
procs=sorted(set((va,ln,nm) for va,ln,nm,mi in pdb['procs']))
pva=[p[0] for p in procs]
def owner(va):
    i=bisect.bisect_right(pva,va)-1; best=None; j=i
    while j>=0 and va-procs[j][0]<0x4000:
        if procs[j][0]<=va<procs[j][0]+procs[j][1]:
            if best is None or procs[j][1]>best[1]: best=procs[j]
        j-=1
    return best
s13=d['s13']; s15=d['s15']
h13=collections.defaultdict(list); h15=collections.defaultdict(list)
for k,(h,m) in s13.items(): h13[h].append(k)
for k,(h,m) in s15.items(): h15[h].append(k)
uniq=sorted((h13[h][0][0],h15[h][0][0]) for h in h13 if len(h13[h])==1 and len(h15.get(h,[]))==1)
print('unique 1:1 chunk pairs',len(uniq))
ua=[u[0] for u in uniq]
def pred(va):
    i=bisect.bisect_right(ua,va)-1
    return va+(uniq[i][1]-uniq[i][0])
# inverse map for 2015
uq15=sorted((b,a) for a,b in uniq); ub=[u[0] for u in uq15]
def pred15(va):
    i=bisect.bisect_right(ub,va)-1
    return va+(uq15[i][1]-uq15[i][0])
only13=d['only13']; only15=d['only15']
o15=sorted(only15); used=set()
rows=[]
for va,n in only13:
    p=pred(va)
    # nearest only15 chunk start to p
    best=min(o15,key=lambda k:abs(k[0]-p))
    o=owner(va)
    rows.append((va,n,o,p,best))
tool={}
for l in open(BDIFF):
    if l.startswith('CHANGED'):
        q=l.split(None,3); tool[int(q[1],16)]=(int(q[2]),q[3].strip())
print('--- only13 not small:')
pairs={}
for va,n,o,p,best in rows:
    if o and o[1]<32:
        if best[0]==p and best[1]==n: pairs[va]=best[0]; used.add(best)
        else: print('SMALL unpaired %08X %d pred %08X best %08X %d'%(va,n,p,best[0],best[1]))
        continue
    used.add(best) if abs(best[0]-p)<=0x40 else None
    print('%08X %5d %-52s pred %08X near15 %08X %5d d=%d %s'%(va,n,(o[2] if o else '?')[:52],p,best[0],best[1],best[0]-p,'TOOL' if o and o[0] in tool else ''))
print('small paired',len(pairs))
print('--- only15 not used:')
for k in o15:
    if k not in used:
        print('%08X %5d  pred13 %08X'%(k[0],k[1],pred15(k[0])))
pickle.dump(dict(uniq=uniq,pairs=pairs),open('pair.pkl','wb'))
