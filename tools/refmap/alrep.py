import pickle, collections, bisect, struct
from lib import *
b13=Build(P13,'13'); b15=Build(P15,'15')
p=pickle.load(open('prop4.pkl','rb'))
al=p['aligned']; segN=p['segN']
print('segN',len(segN),'aligned',len(al))
def pr(x):
    return ''.join(chr(c) if 32<=c<127 else '.' for c in x)
tot=collections.Counter(); n=0
for (a13,a15),res in sorted(al.items()):
    seg=[s for s in segN if s[0]==a13 and s[1]==a15]
    if not seg: continue   # stale alignment from earlier pass
    L13,L15=seg[0][2],seg[0][3]
    if not res: tot['clean-seg']+=1; continue
    print('SEG %08X(%d) -> %08X(%d)  %s'%(a13,L13,a15,L15,b13.sec_of(a13)))
    for r in res:
        if r[0]=='kind': print('   kind-mismatch %08X %08X'%(r[1],r[2])); tot['kind']+=1; continue
        tag,(x,lx),(y,ly)=r
        tot[tag+'13']+=lx; tot[tag+'15']+=ly
        A=b13.rd(x,min(lx,48)) if lx else b''; B=b15.rd(y,min(ly,48)) if ly else b''
        print('   %s 13:%08X+%d 15:%08X+%d | %s | %s || %s | %s'%(tag,x,lx,y,ly,A[:24].hex(),B[:24].hex(),pr(A),pr(B)))
print(tot)
