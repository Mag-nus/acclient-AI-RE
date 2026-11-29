import struct, collections, bisect, pickle
from lib import *
b13=Build(P13,'13'); b15=Build(P15,'15')
pdb=load_pdb()
procs=sorted(set((va,ln,n) for va,ln,n,mi in pdb['procs'])); pva=[x[0] for x in procs]
def owner(va):
    i=bisect.bisect_right(pva,va)-1; j=i; best=None
    while j>=0 and va-procs[j][0]<0x4000:
        if procs[j][0]<=va<procs[j][0]+procs[j][1] and (best is None or procs[j][1]>best[1]): best=procs[j]
        j-=1
    return best
def cstr(b,va):
    x=b.rd(va,64); return x[:x.find(b'\0')].decode('latin1')
def table(b,names,ids,n):
    return [(cstr(b,b.u32(names+4*i)),b.u32(ids+4*i)) for i in range(n)]
t13=table(b13,0x803DF0,0x804450,408); t15=table(b15,0x804F48,0x8055B8,412)
print('2013 first/last',t13[0],t13[-1],' 2015',t15[0],t15[-1])
d13=dict(t13); d15=dict(t15)
print('distinct names',len(d13),len(d15))
shared=set(d13)&set(d15)
delta=collections.Counter(d15[n]-d13[n] for n in shared)
print('shared',len(shared),'delta histogram',dict(delta))
hb=collections.Counter(d13[n]>>24 for n in shared if d15[n]-d13[n]==3)
print('shifted by high byte (2013 ID):',{hex(k):v for k,v in sorted(hb.items())},' by 2015 high byte:',{hex(k):v for k,v in sorted(collections.Counter(d15[n]>>24 for n in shared if d15[n]-d13[n]==3).items())})
hbchg=[(n,hex(d13[n]),hex(d15[n])) for n in shared if (d13[n]>>24)!=(d15[n]>>24)]
print('high byte changed for',len(hbchg))
sh=sorted((d13[n],n) for n in shared if d15[n]-d13[n]==3)
print('lowest shifted by ordinal:',min(((d13[n]&0xFFFFFF),n,hex(d13[n])) for n in shared if d15[n]!=d13[n]),' highest unshifted ordinal:',max(((d13[n]&0xFFFFFF),n) for n in shared if d15[n]==d13[n]))
print('added',[(n,hex(d15[n])) for n in d15 if n not in d13],'removed',[(n,hex(d13[n])) for n in d13 if n not in d15])
# ordinal = low 16 bits == table index?
print('index==ordinal 2013:',all((i==(v&0xFFFF)) for i,(n,v) in enumerate(t13)),' 2015:',all((i==(v&0xFFFF)) for i,(n,v) in enumerate(t15)))
# wire tables
for (a13,a15,lbl) in ((0x7C73E8,0x7C8190,'A'),(0x7C7D38,0x7C8AF0,'B')):
    w13=[b13.u32(a13+4*i) for i in range(408)]; w15=[b15.u32(a15+4*i) for i in range(412)]
    print('wire table',lbl,'2013==id table:',w13==[v for n,v in t13],' 2015==id table:',w15==[v for n,v in t15], ' next dwords 2013:',hex(b13.u32(a13+4*408)),hex(b13.u32(a13+4*409)),'2015:',hex(b15.u32(a15+4*412)))
    diffidx=[i for i in range(408) if w13[i]!=w15[i]]
    print('   indices decoding differently (0..407):',len(diffidx),'first',hex(diffidx[0]),'last',hex(diffidx[-1]),' idx 0x10F: 2013',hex(w13[0x10F]),[n for n,v in t13 if v==w13[0x10F]],'2015',hex(w15[0x10F]),[n for n,v in t15 if v==w15[0x10F]])
    def refs(b,lo,hi):
        out=[]
        for r in b.relocs:
            f=b.r2f(r)
            if f is None or f+4>len(b.img): continue
            t=struct.unpack_from('<I',b.img,f)[0]
            if lo<=t<hi: out.append((r+BASE,t))
        return out
    rr=refs(b13,a13,a13+4*408)
    print('   2013 refs:',[(hex(x),hex(t),(owner(x) or (0,0,'?'))[2]) for x,t in rr])
    rr5=refs(b15,a15,a15+4*412); print('   2015 refs:',[(hex(x),hex(t)) for x,t in rr5])
rr=refs(b13,0x804450,0x804450+4*408); print('id table 0x804450 refs 2013:',[(hex(x),hex(t),(owner(x) or (0,0,'?'))[2]) for x,t in rr])
rr=refs(b13,0x803DF0,0x803DF0+4*408); print('name table refs 2013:',[(hex(x),hex(t),(owner(x) or (0,0,'?'))[2]) for x,t in rr])
