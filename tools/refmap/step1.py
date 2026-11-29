import lib, pickle, time, hashlib, collections, sys
from lib import *
t=time.time()
b13=Build(P13,'13'); b15=Build(P15,'15')
pdb=load_pdb()
hr13=markers(REPO+'/2013-09 11.4186/acclient.c'); hr15=markers(REPO+'/2015-10 11.6096/acclient.c')
e13=set(x for x in hr13 if b13.tlo<=x<b13.thi)|set(p[0] for p in pdb['procs'] if b13.tlo<=p[0]<b13.thi)
e15=set(x for x in hr15 if b15.tlo<=x<b15.thi)
e13.add(b13.tlo); e15.add(b15.tlo)
E13_0=set(e13); E15_0=set(e15)
print('entries13',len(e13),'hr13',len(hr13),'pdbprocVA',len(set(p[0] for p in pdb['procs'])),'entries15',len(e15))
def chunks(b,es):
    es=sorted(es); out=[]
    for i,e in enumerate(es):
        nx=es[i+1] if i+1<len(es) else b.thi
        out.append((e,nx-e))
    return out
def sigs(b,ch,name):
    m=b.rel32_masks(ch,name)
    out={}
    for (va,n) in ch:
        nb=b.norm(va,n,m[(va,n)])
        ro=tuple(b.reloc_offs(va,n))
        out[(va,n)]=(hashlib.sha1(nb+repr(ro).encode()).digest(), m[(va,n)])
    return out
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
for it in range(30):
    c13=chunks(b13,e13); c15=chunks(b15,e15)
    s13=sigs(b13,c13,'a'); s15=sigs(b15,c15,'a')
    h13,h15,only13,only15,imb=analyse(s13,s15)
    nb13=sum(k[1] for k in only13); nb15=sum(k[1] for k in only15)
    imbb=sum((len(c)-len(a))*a[0][1] for a,c in imb)
    print('iter',it,'chunks',len(c13),len(c15),'only13',len(only13),nb13,'only15',len(only15),nb15,'imbalanced sigs',len(imb),'net bytes',imbb,'total',nb15-nb13+imbb,round(time.time()-t,1))
    def split(bA,onlyA,sA,bB,onlyB,sB,eB):
        added=0
        byfirst=collections.defaultdict(list)
        for k in onlyA:
            va,n=k; byfirst[bA.norm(va,min(n,6),[o for o in sA[k][1] if o+4<=6])].append(k)
        for k in onlyB:
            va,n=k
            pre=bB.norm(va,min(n,6),[o for o in sB[k][1] if o+4<=6])
            best=None
            for (va2,n2) in byfirst.get(pre,[]):
                if n2<n:
                    mB=[o for o in sB[k][1] if o+4<=n2]
                    mA=sA[(va2,n2)][1]
                    if mB==mA and bB.norm(va,n2,mB)==bA.norm(va2,n2,mA) and bB.reloc_offs(va,n2)==bA.reloc_offs(va2,n2):
                        if best is None or n2>best: best=n2
            if best is not None and va+best not in eB:
                eB.add(va+best); added+=1
        return added
    a1=split(b13,only13,s13,b15,only15,s15,e15)
    a2=split(b15,only15,s15,b13,only13,s13,e13)
    print('  added entries: 2015',a1,'2013',a2)
    if a1+a2==0: break
pickle.dump(dict(e13=sorted(e13),e15=sorted(e15),E13_0=E13_0,E15_0=E15_0,c13=c13,c15=c15,s13=s13,s15=s15,only13=only13,only15=only15,imb=imb),open('step1.pkl','wb'))
