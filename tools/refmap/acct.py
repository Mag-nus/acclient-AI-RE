import pickle, collections, bisect, difflib
from lib import *
b13=Build(P13,'13'); b15=Build(P15,'15')
d=pickle.load(open('step4.pkl','rb'))
pdb=load_pdb()
tool={}
for l in open(BDIFF):
    if l.startswith('CHANGED'):
        q=l.split(None,3); tool[int(q[1],16)]=(int(q[2]),q[3].strip())
E13=sorted(d['E13_0']); 
s13=d['s13']; s15=d['s15']
h13=collections.defaultdict(list); h15=collections.defaultdict(list)
for k,(h,m) in s13.items(): h13[h].append(k)
for k,(h,m) in s15.items(): h15[h].append(k)
bal15=set()   # 2015 chunks whose signature is balanced or imbalanced-but-present in 2013
for h,ks in h15.items():
    if h in h13:
        for k in ks: bal15.add(k)
c15=sorted(d['c15']); c13=sorted(d['c13'])
only15=set(d['only15']); only13=set(d['only13'])
# maximal runs of consecutive only15 chunks, also absorbing tiny (<16B) matched chunks between/after them
def runs(cs,only):
    out=[];cur=None
    for k in cs:
        if k in only or (cur is not None and k[1]<16 ) or (cur is not None and k[1]==16 and (k[0]&15)!=0):
            if cur is None: cur=[k[0],0,[]]
            cur[1]=k[0]+k[1]-cur[0]; cur[2].append(k)
        else:
            if cur: out.append(tuple(cur)); cur=None
    if cur: out.append(tuple(cur))
    return out
r15=runs(c15,only15); r13=runs(c13,only13)
print('runs13',len(r13),sum(r[1] for r in r13),'runs15',len(r15),sum(r[1] for r in r15))
big13=[r for r in r13 if not (r[1]==16)]
big15=[r for r in r15 if not (r[1]==16)]
print('non-16B runs: 13:',len(big13),'15:',len(big15))
for r in big13: print('13 %08X %6d  %s'%(r[0],r[1],' '.join('%X:%d'%k for k in r[2])[:100]))
for r in big15: print('15 %08X %6d  %s'%(r[0],r[1],' '.join('%X:%d'%k for k in r[2])[:100]))
pickle.dump((r13,r15),open('runs.pkl','wb'))
