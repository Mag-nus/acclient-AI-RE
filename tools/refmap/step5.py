import lib, pickle, time, hashlib, collections, sys, bisect
from lib import *
b13=Build(P13,'13'); b15=Build(P15,'15')
d=pickle.load(open('step4.pkl','rb'))
e13=set(d['e13']); e15=set(d['e15'])
for x in (0x6C6163,0x726568,0x747361,0x4A1B8D,0x4A1B9D,0x676DA0+201): e15.discard(x)
e13.discard(0x675D40+201)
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
c13=chunks(b13,e13); c15=chunks(b15,e15)
s13=sigs(b13,c13,'e'); s15=sigs(b15,c15,'e')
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
only13.sort(); only15.sort()
print('chunks',len(c13),len(c15),'only13',len(only13),sum(k[1] for k in only13),'only15',len(only15),sum(k[1] for k in only15))
for a,c in imb: print('imb',len(a),len(c),a[0][1],hex(a[0][0]),hex(c[0][0]))
print('only13 non16:',[(hex(k[0]),k[1]) for k in only13 if k[1]!=16])
print('only15 non16:',[(hex(k[0]),k[1]) for k in only15 if k[1]!=16])
print('only15 16:',len([k for k in only15 if k[1]==16]),'only13 16:',len([k for k in only13 if k[1]==16]))
d.update(e13=sorted(e13),e15=sorted(e15),c13=c13,c15=c15,s13=s13,s15=s15,only13=only13,only15=only15,imb=imb)
pickle.dump(d,open('step5.pkl','wb'))
