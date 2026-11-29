import pickle, collections, bisect, struct
from lib import *
b13=Build(P13,'13'); b15=Build(P15,'15')
d=pickle.load(open('step5.pkl','rb')); p=pickle.load(open('prop2.pkl','rb'))
sg13={k[0]:v[0] for k,v in d['s13'].items()}; sg15={k[0]:v[0] for k,v in d['s15'].items()}
n13={k[0]:k[1] for k in d['s13']}; n15={k[0]:k[1] for k in d['s15']}
pdb=load_pdb(); nm=collections.defaultdict(set)
for va,ln,name,mi in pdb['procs']: nm[va].add(name)
seen=set()
def eqlen(bA,a,bB,b,mx=256):
    # masked common-prefix length
    k=0
    while k<mx:
        fa=bA.r2f(a+k-BASE); fb=bB.r2f(b+k-BASE)
        if fa is None or fb is None: break
        ra=(a+k-BASE) in bA.relset; rb=(b+k-BASE) in bB.relset
        if ra!=rb: break
        if ra: k+=4; continue
        if bA.img[fa]!=bB.img[fb]: break
        k+=1
    return k
for c in p['conflicts']:
    kind=c[0]
    key=(kind,c[1],c[2],c[3])
    if key in seen: continue
    seen.add(key)
    if kind in('data-multi',):
        t13,ta,tb=c[1],c[2],c[3]
        s=b13.sec_of(t13)
        va,vs,ro,rs=b13.secs[s]
        bss=(t13-BASE-va)>=rs
        if bss: print(kind,'%08X -> %08X | %08X  BSS'%(t13,ta,tb),c[4]); continue
        print(kind,'%08X -> %08X | %08X  %s  13:%s 15a:%s 15b:%s  eq(13,a)=%d eq(13,b)=%d eq(a,b)=%d'%(t13,ta,tb,s,b13.rd(t13,8).hex(),b15.rd(ta,8).hex(),b15.rd(tb,8).hex(),eqlen(b13,t13,b15,ta),eqlen(b13,t13,b15,tb),eqlen(b15,ta,b15,tb)))
    elif kind=='data-fold':
        ta,tb,t15=c[1],c[2],c[3]
        print(kind,'%08X & %08X -> %08X  13a:%s 13b:%s 15:%s eq(a,15)=%d eq(b,15)=%d eq(a,b)=%d'%(ta,tb,t15,b13.rd(ta,8).hex(),b13.rd(tb,8).hex(),b15.rd(t15,8).hex(),eqlen(b13,ta,b15,t15),eqlen(b13,tb,b15,t15),eqlen(b13,ta,b13,tb)))
    elif kind=='code-multi':
        c13,ca,cb=c[1],c[2],c[3]
        print(kind,'%08X -> %08X | %08X  sig eq a:%s b:%s  n=%d,%d,%d  %s'%(c13,ca,cb,sg13[c13]==sg15.get(ca),sg13[c13]==sg15.get(cb),n13[c13],n15.get(ca,-1),n15.get(cb,-1),';'.join(sorted(nm.get(c13,[])))[:80]),c[4])
    elif kind=='code-fold':
        ca,cb,c15=c[1],c[2],c[3]
        print(kind,'%08X & %08X -> %08X  sig eq a:%s b:%s  %s | %s'%(ca,cb,c15,sg13[ca]==sg15.get(c15),sg13.get(cb)==sg15.get(c15),';'.join(sorted(nm.get(ca,[])))[:50],';'.join(sorted(nm.get(cb,[])))[:50]),c[4])
    else: print(c)
