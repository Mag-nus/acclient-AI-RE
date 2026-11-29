import pickle, collections, bisect, struct
from lib import *
b13=Build(P13,'13'); b15=Build(P15,'15')
p=pickle.load(open('prop4.pkl','rb'))
vd=p['valdiff']
ks=sorted(vd)
# merge into ranges: contiguous in both builds, allow gaps<=3 bytes (same dword)
ranges=[]
for k in ks:
    a15=vd[k][0]
    if ranges and k-ranges[-1][1]<=4 and (a15-k)==ranges[-1][2]: ranges[-1][1]=k+1
    else: ranges.append([k,k+1,a15-k])
print('valdiff bytes',len(ks),'ranges',len(ranges))
# dword-align ranges
out=[]
for s,e,sh in ranges:
    s4=s&~3; e4=(e+3)&~3
    out.append((s4,e4-s4,sh,b13.rd(s4,e4-s4),b15.rd(s4+sh,e4-s4)))
pat=collections.Counter((o[3].hex(),o[4].hex()) for o in out)
print('distinct (old,new) patterns',len(pat))
secs=collections.Counter(b13.sec_of(o[0]) for o in out)
print('by section',secs, 'bytes by section',{s:sum(1 for k in ks if b13.sec_of(k)==s) for s in secs})
for (o,n),c in pat.most_common(60):
    print('%4d x  %s -> %s'%(c,o[:80],n[:80]))
pickle.dump(out,open('valranges.pkl','wb'))
