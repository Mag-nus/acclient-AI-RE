import lib, pickle, time, hashlib, collections, sys
from lib import *
t=time.time()
b13=Build(P13,'13'); b15=Build(P15,'15')
d=pickle.load(open('step1b.pkl','rb'))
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
STEP=int(sys.argv[1]) if len(sys.argv)>1 else 16
for it in range(40):
    c13=chunks(b13,e13); c15=chunks(b15,e15)
    s13=sigs(b13,c13,'b'); s15=sigs(b15,c15,'b')
    h13,h15,only13,only15,imb=analyse(s13,s15)
    nb13=sum(k[1] for k in only13); nb15=sum(k[1] for k in only15)
    imbb=sum((len(c)-len(a))*a[0][1] for a,c in imb)
    print('iter',it,'chunks',len(c13),len(c15),'only13',len(only13),nb13,'only15',len(only15),nb15,'imbalanced sigs',len(imb),'net bytes',imbb,'total',nb15-nb13+imbb,round(time.time()-t,1))
    def split(bB,onlyB,sB,hA,eB):
        added=0
        for k in onlyB:
            va,n=k; m=sB[k][1]
            base=0
            L=STEP
            while base+L<n:
                mm=[o-base for o in m if base<=o and o+4<=base+L]
                if sig(bB,va+base,L,mm) in hA:
                    if va+base+L not in eB: eB.add(va+base+L); added+=1
                    base+=L; L=STEP
                else: L+=STEP
        return added
    a1=split(b15,only15,s15,h13,e15)
    a2=split(b13,only13,s13,h15,e13)
    print('  added entries: 2015',a1,'2013',a2)
    if a1+a2==0: break
d.update(e13=sorted(e13),e15=sorted(e15),c13=c13,c15=c15,s13=s13,s15=s15,only13=only13,only15=only15,imb=imb)
pickle.dump(d,open('step1b.pkl','wb'))
