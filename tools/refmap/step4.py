import lib, pickle, time, hashlib, collections, sys, bisect
from lib import *
t=time.time()
b13=Build(P13,'13'); b15=Build(P15,'15')
d=pickle.load(open('step3.pkl','rb'))
e13=set(d['e13']); e15=set(d['e15'])
def chunks(b,es):
    es=sorted(es); out=[]
    for i,e in enumerate(es):
        nx=es[i+1] if i+1<len(es) else b.thi
        out.append((e,nx-e))
    return out
def sig(b,va,n,m):
    return hashlib.sha1(b.norm(va,n,m)+repr(tuple(b.reloc_offs(va,n))).encode()).digest()
def sigs(b,ch,name):
    m=b.rel32_masks(ch,name)
    return {k:(sig(b,k[0],k[1],m[k]),m[k]) for k in ch}
def analyse(s13,s15):
    h13=collections.defaultdict(list); h15=collections.defaultdict(list)
    for k,(h,m) in s13.items(): h13[h].append(k)
    for k,(h,m) in s15.items(): h15[h].append(k)
    only13=[];only15=[];imb=[]
    for h in set(h13)|set(h15):
        a=h13.get(h,[]);c=h15.get(h,[])
        if len(a)!=len(c):
            if not c: only13+=a
            elif not a: only15+=c
            else: imb.append((sorted(a),sorted(c)))
    return h13,h15,sorted(only13),sorted(only15),imb
def key(b,va,n,m):
    L=min(n,4)
    return b.norm(va,L,[o for o in m if o+4<=L])
def exact_sites(bA,va,n,m,bB,regions):
    """find sites in bB (within regions list of (va,n)) where chunk (va,n) of bA occurs exactly"""
    relA=bA.reloc_offs(va,n)
    mask=set()
    for o in relA:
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
    if best[1]<3: return []
    A=bA.zimg[va-BASE:va-BASE+n]
    anc=A[best[0]:best[0]+best[1]]
    keep=[i for i in range(n) if i not in mask]
    out=[]
    for rva,rn in regions:
        lo=rva-BASE; hi=lo+rn; pos=lo
        while True:
            j=bB.zimg.find(anc,pos,hi)
            if j<0: break
            c=j-best[0]
            if c>=lo and c+n<=hi:
                B=bB.zimg[c:c+n]
                if all(A[i]==B[i] for i in keep) and bB.reloc_offs(c+BASE,n)==relA:
                    out.append(c+BASE)
            pos=j+1
    return out
for it in range(60):
    c13=chunks(b13,e13); c15=chunks(b15,e15)
    s13=sigs(b13,c13,'c'); s15=sigs(b15,c15,'c')
    h13,h15,only13,only15,imb=analyse(s13,s15)
    nb13=sum(k[1] for k in only13); nb15=sum(k[1] for k in only15)
    imbb=sum((len(c)-len(a))*a[0][1] for a,c in imb)
    print('iter',it,'chunks',len(c13),len(c15),'only13',len(only13),nb13,'only15',len(only15),nb15,'imbalanced sigs',len(imb),'net bytes',imbb,'total',nb15-nb13+imbb,round(time.time()-t,1)); sys.stdout.flush()
    def split(bB,onlyB,sB,bA,sA,hA,eB):
        idx=collections.defaultdict(set)
        for (va,n),(h,m) in sA.items(): idx[key(bA,va,n,m)].add(n)
        added=0
        for k in onlyB:
            va,n=k; m=sB[k][1]
            base=0
            while base<n:
                rem=n-base
                mm0=[o-base for o in m if o>=base]
                cands=sorted(L for L in idx.get(key(bB,va+base,rem,mm0),()) if L<rem)
                hit=None
                for L in cands:
                    mm=[o for o in mm0 if o+4<=L]
                    if sig(bB,va+base,L,mm) in hA: hit=L; break
                if hit is None: break
                if va+base+hit not in eB: eB.add(va+base+hit); added+=1
                base+=hit
        return added
    a1=split(b15,only15,s15,b13,s13,h13,e15)
    a2=split(b13,only13,s13,b15,s15,h15,e13)
    def interior(bA,onlyA,sA,bB,onlyB,eB):
        added=0
        for k in onlyA:
            va,n=k
            if n<8: continue
            for c in exact_sites(bA,va,n,sA[k][1],bB,onlyB):
                for x in (c,c+n):
                    if x not in eB and x<bB.thi: eB.add(x); added+=1
        return added
    a3=a4=0
    if a1+a2==0:
        ex13=[a[0] for a,c in imb if len(a)>len(c) and a[0][1]>=16]; ex15=[c[0] for a,c in imb if len(c)>len(a) and c[0][1]>=16]
        a3=interior(b13,only13+ex13,s13,b15,only15,e15)
        a4=interior(b15,only15+ex15,s15,b13,only13,e13)
    print('  added entries: prefix 2015',a1,'2013',a2,'interior 2015',a3,'2013',a4)
    if a1+a2+a3+a4==0: break
d.update(e13=sorted(e13),e15=sorted(e15),c13=c13,c15=c15,s13=s13,s15=s15,only13=only13,only15=only15,imb=imb)
pickle.dump(d,open('step4.pkl','wb'))
