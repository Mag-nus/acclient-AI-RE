import pickle, collections, bisect, struct, hashlib, sys, time
from lib import *
b13=Build(P13,'13'); b15=Build(P15,'15')
pdb=load_pdb()
funcs=sorted({(p[0],p[1]) for p in pdb['procs']})
t=time.time()
masks=b13.rel32_masks(funcs,'u')
print('procs distinct (va,len)',len(funcs),'masks',round(time.time()-t,1))
hay=b15.zimg; lo=b15.tlo-BASE; hi=b15.thi-BASE
rawhay=bytes(b15.img)
def sites(va,n,strict,cap=2):
    m=masks[(va,n)]
    rel=[o for o in b13.reloc_offs(va,n)]
    mask=set()
    for o in rel:
        for k in range(4):
            if 0<=o+k<n: mask.add(o+k)
    for o in m:
        for k in range(4): mask.add(o+k)
    best=(0,0); s=None
    for i in range(n+1):
        keep=i<n and i not in mask
        if keep:
            if s is None: s=i
        else:
            if s is not None and i-s>best[1]: best=(s,i-s)
            s=None
    if best[1]<4: return None
    A=b13.zimg[va-BASE:va-BASE+n]; anc=A[best[0]:best[0]+best[1]]
    keep=[i for i in range(n) if i not in mask]
    out=[]; pos=lo
    relin=[o for o in rel if 0<=o<=n-4]
    while True:
        j=rawhay.find(anc,pos,hi)
        if j<0: break
        c=j-best[0]
        if c>=lo and c+n<=hi:
            if strict:
                B=hay[c:c+n]
                ok=all(A[i]==B[i] for i in keep) and [o for o in b15.reloc_offs(c+BASE,n) if 0<=o<=n-4]==relin
            else:
                B=rawhay[c:c+n]; m15=set()
                for o in b15.reloc_offs(c+BASE,n):
                    for k in range(4): m15.add(o+k)
                ok=all(A[i]==B[i] for i in keep if i not in m15)
            if ok:
                out.append(c+BASE)
                if len(out)>=cap: break
        pos=j+1
    return out
res={}
for idx,(va,n) in enumerate(funcs):
    if n<8: continue
    res[(va,n)]=(sites(va,n,True),sites(va,n,False) if n>=32 else None)
    if idx%5000==0: print(idx,round(time.time()-t,1)); sys.stdout.flush()
pickle.dump(dict(res=res,masks=masks),open('uniq.pkl','wb'))
for thr in (32,8,12):
    for which,lab in ((0,'strict'),(1,'lenient')):
        if which==1 and thr<32: continue
        c=collections.Counter()
        for (va,n),r in res.items():
            if n<thr: continue
            x=r[which]
            c['short' if x is None else ('none','unique','multi')[min(len(x),2)]]+=1
        print('>=%d'%thr,lab,dict(c),'total',sum(c.values()))
