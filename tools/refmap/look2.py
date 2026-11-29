import pickle, collections, bisect
from lib import *
d=pickle.load(open('step4.pkl','rb'))
pdb=load_pdb()
procs=sorted(set((va,ln,nm) for va,ln,nm,mi in pdb['procs']))
pva=[p[0] for p in procs]
def owner(va):
    # PDB proc containing va (largest containing)
    i=bisect.bisect_right(pva,va)-1
    best=None
    j=i
    while j>=0 and va-procs[j][0]<0x4000:
        if procs[j][0]<=va<procs[j][0]+procs[j][1]:
            if best is None or procs[j][1]>best[1]: best=procs[j]
        j-=1
    return best
tool={}
for l in open(BDIFF):
    if l.startswith('CHANGED'):
        p=l.split(None,3); tool[int(p[1],16)]=(int(p[2]),p[3].strip())
only13=d['only13']; only15=d['only15']
c=collections.Counter(); rows=[]
for va,n in only13:
    o=owner(va)
    if o is None: cat='nopdb'
    elif o[0] in tool: cat='tool46'
    elif o[1]<32: cat='small'
    else: cat='big'
    c[cat]+=1; rows.append((va,n,cat,o))
print(c, 'distinct tool46 owners',len(set(r[3][0] for r in rows if r[2]=='tool46')))
print('tool46 not hit:',[hex(x) for x in sorted(set(tool)-set(r[3][0] for r in rows if r[3]))])
for r in rows:
    if r[2] in('big','nopdb'): print('%08X %5d %s %s'%(r[0],r[1],r[2],('%08X %d %s'%r[3]) if r[3] else ''))
sm=[r for r in rows if r[2]=='small']
print(len(sm),collections.Counter((r[1],r[3][1]) for r in sm))
print('imb:')
for a,cc in d['imb']:
    o=owner(a[0][0])
    print(len(a),len(cc),a[0][1],[hex(x[0]) for x in a[:5]],[hex(x[0]) for x in cc[:5]], o[2][:50] if o else '')
pickle.dump(rows,open('rows13.pkl','wb'))
