import pickle, collections, hashlib
from lib import *
b13=Build(P13,'13')
u=pickle.load(open('uniq.pkl','rb')); res=u['res']; masks=u['masks']
for which,lab in ((0,'strict'),(1,'lenient')):
    un=sorted((va,r[which][0]) for (va,n),r in res.items() if n>=32 and r[which] is not None and len(r[which])==1)
    # dedupe by va (distinct va may have 2 lens)
    dv={}
    for va,t in un: dv.setdefault(va,t)
    seq=sorted(dv.items())
    deltas=[t-va for va,t in seq]
    steps=[deltas[i+1]-deltas[i] for i in range(len(deltas)-1)]
    nd=sum(1 for s in steps if s>=0)
    print(lab,'unique procs',len(un),'distinct va',len(seq),'distinct delta values',len(set(deltas)),'distinct nonzero step values',len(set(s for s in steps if s)),'steps',len(steps),'non-decreasing %.2f%%'%(100*nd/len(steps)),'nonzero steps',sum(1 for s in steps if s),'min/max delta',hex(min(deltas)),hex(max(deltas)),'first',hex(deltas[0]),'last',hex(deltas[-1]))
    # distinct bodies among unique
    bod=set()
    for (va,n),r in res.items():
        if n>=32 and r[which] is not None and len(r[which])==1:
            bod.add(hashlib.sha1(b13.norm(va,n,masks[(va,n)])+repr(b13.reloc_offs(va,n)).encode()).digest())
    print('   distinct normalised bodies among unique-site procs:',len(bod))
    if which==0:
        rng=[(0x401220,0x424AF0),(0x424B70,0x447270),(0x447330,0x466DB0),(0x466E60,0x489BF0),(0x489C40,0x4B6000),(0x4B60C0,0x4E4B60),(0x4E4C20,0x509820),(0x509950,0x527D50),(0x527E40,0x546810),(0x546880,0x56A8F0),(0x56A950,0x59A890),(0x59A8E0,0x5BB9A0),(0x5BBA40,0x611140),(0x611C77,0x687D70),(0x687F40,0x6A6650),(0x6A66B0,0x6C2750)]
        for lo,hi in rng:
            c=collections.Counter(t-va for va,t in seq if lo<=va<=hi)
            tot=sum(c.values()); top=c.most_common(2)
            print('   %08X-%08X n=%4d dominant %s (%.0f%%) second %s'%(lo,hi,tot,hex(top[0][0]),100*top[0][1]/tot,hex(top[1][0]) if len(top)>1 else '-'))
        print('   last unique va',hex(seq[-1][0]),'delta',hex(deltas[-1]),' unique beyond 0x6C2750:',sum(1 for va,t in seq if va>0x6C2750))
# distinct bodies >=32 overall
allb=collections.Counter()
for (va,n) in masks:
    if n>=32: allb[hashlib.sha1(b13.norm(va,n,masks[(va,n)])+repr(b13.reloc_offs(va,n)).encode()).digest()]+=1
allb2=collections.Counter()
for (va,n) in masks:
    if n>=32: allb2[hashlib.sha1(b13.norm(va,n,masks[(va,n)])).digest()]+=1
print('distinct normalised bodies >=32 (2013 side, with reloc positions):',len(allb),' without reloc positions:',len(allb2),' of procs',sum(allb.values()))
names=collections.Counter(); 
pdb=load_pdb()
print('distinct (va,len,name)>=32',len({(p[0],p[1],p[2]) for p in pdb['procs'] if p[1]>=32}),'distinct names>=32',len({p[2] for p in pdb['procs'] if p[1]>=32}))
