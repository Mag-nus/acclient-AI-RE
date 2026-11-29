import pickle, collections, bisect, struct
from lib import *
b13=Build(P13,'13'); b15=Build(P15,'15')
d=pickle.load(open('step5.pkl','rb')); p=pickle.load(open('prop4.pkl','rb'))
n13={k[0]:k[1] for k in d['s13']}; n15={k[0]:k[1] for k in d['s15']}
sg13={k[0]:v[0] for k,v in d['s13'].items()}; sg15={k[0]:v[0] for k,v in d['s15'].items()}
pdb=load_pdb(); nm=collections.defaultdict(set)
for va,ln,name,mi in pdb['procs']: nm[va].add(name)
procs=sorted(set((va,ln,n) for va,ln,n,mi in pdb['procs'])); pva=[x[0] for x in procs]
def owner(va):
    i=bisect.bisect_right(pva,va)-1; j=i; best=None
    while j>=0 and va-procs[j][0]<0x4000:
        if procs[j][0]<=va<procs[j][0]+procs[j][1] and (best is None or procs[j][1]>best[1]): best=procs[j]
        j-=1
    return best
tool=set()
for l in open(BDIFF):
    if l.startswith('CHANGED'): tool.add(int(l.split()[1],16))
print('--- unpaired 2013 chunks')
for c in p['unp13']:
    o=owner(c); print('%08X %5d %s %s'%(c,n13[c],'TOOL46' if o and o[0] in tool else '', (o[2] if o else '?')[:70]))
print('--- unpaired 2015 chunks')
for c in p['unp15']: print('%08X %5d'%(c,n15[c]))
print('--- sigdiff non-16B')
k=0
for c13,(c15,src) in sorted(p['sigdiff'].items()):
    if n13[c13]==16 and n15[c15]==16: k+=1; continue
    o=owner(c13); print('%08X -> %08X %5d %5d %s %s'%(c13,c15,n13[c13],n15[c15],'TOOL46' if o and o[0] in tool else 'NOT-IN-46',(o[2] if o else '?')[:60]))
print('16B sigdiff pairs',k)
hit=set()
for c13 in list(p['sigdiff'])+p['unp13']:
    o=owner(c13)
    if o and o[0] in tool: hit.add(o[0])
print('tool46 covered by sigdiff+unpaired:',len(hit))
print('conflicts',p['conflicts'])
