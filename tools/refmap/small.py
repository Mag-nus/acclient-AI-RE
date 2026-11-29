import pickle, collections, bisect, struct
from lib import *
b13=Build(P13,'13'); b15=Build(P15,'15')
d=pickle.load(open('step5.pkl','rb'))
pdb=load_pdb()
procs=pdb['procs']; mods=pdb['mods']
# (a) counting rules
print('proc rows',len(procs))
rows_small=[p for p in procs if p[1]<32]
print('rule A: PDB proc rows with len<32:',len(rows_small),sum(p[1] for p in rows_small))
dv=set((p[0],p[1]) for p in procs)
sm=[k for k in dv if k[1]<32]
print('rule B: distinct (va,len) with len<32:',len(sm),sum(k[1] for k in sm))
mx={}
for p in procs: mx[p[0]]=max(mx.get(p[0],0),p[1])
s=[(v,l) for v,l in mx.items() if l<32]
print('rule C: distinct va, max len<32:',len(s),sum(l for v,l in s))
dn=set((p[0],p[1],p[2]) for p in procs if p[1]<32)
print('rule D: distinct (va,len,name) len<32:',len(dn))
big=[k for k in dv if k[1]>=32]
print('distinct (va,len)>=32:',len(big),sum(k[1] for k in big),' all distinct (va,len):',len(dv),sum(k[1] for k in dv))
# zero-length?
print('len==0 rows',sum(1 for p in procs if p[1]==0),' distinct va total',len(mx))
# changed small: only13 16B chunks
byva=collections.defaultdict(list)
for va,ln,nm,mi in procs: byva[va].append((ln,nm,mi))
o13=[k for k in d['only13'] if k[1]==16]
o15=[k for k in d['only15'] if k[1]==16]
def dec(b,va):
    x=b.rd(va,16)
    if x[0:2]==b'\xC7\x05' and x[10]==0xC3:
        return struct.unpack('<II',x[2:10])
    return None
c13=collections.Counter(); c15=collections.Counter(); bad=[]
tg13=[];tg15=[]
for va,n in o13:
    r=dec(b13,va)
    if r is None: bad.append(('13',hex(va),b13.rd(va,16).hex())); continue
    c13[r[1]]+=1; tg13.append((va,r[0],r[1]))
for va,n in o15:
    r=dec(b15,va)
    if r is None: bad.append(('15',hex(va),b15.rd(va,16).hex())); continue
    c15[r[1]]+=1; tg15.append((va,r[0],r[1]))
print('2013 imm values',{hex(k):v for k,v in c13.items()},'2015',{hex(k):v for k,v in c15.items()},'non-matching form:',bad)
# all functions of this form in both builds (any imm)
def scan(b):
    out=[]
    img=b.img; lo=b.tlo-BASE; hi=b.thi-BASE
    pos=lo
    while True:
        j=img.find(b'\xC7\x05',pos,hi)
        if j<0: break
        if img[j+10]==0xC3 and (j in b.relset or (j+2) in b.relset) and (j%16==0):
            a,imm=struct.unpack_from('<II',img,j+2); out.append((j+BASE,a,imm))
        pos=j+1
    return out
a13=scan(b13); a15=scan(b15)
print('all mov-imm-ret 16-aligned funcs: 2013',len(a13),'2015',len(a15))
print(' 2013 imm hist',collections.Counter(hex(x[2]) for x in a13).most_common(8))
print(' 2015 imm hist',collections.Counter(hex(x[2]) for x in a15).most_common(8))
# modules of the changed ones
mm=collections.Counter()
names=collections.Counter()
for va,a,imm in tg13:
    for ln,nm,mi in byva.get(va,[]):
        mm[mods[mi]['mod'].split('\\')[-1]]+=1; names[nm[:3]]+=1
print('distinct objs',len(mm),'name prefixes',names, 'procs per changed va',collections.Counter(len(byva.get(v,[])) for v,_,_ in tg13))
# targets: sections, and who else references them
tset13=set(a for _,a,_ in tg13); tset15=set(a for _,a,_ in tg15)
print('distinct target globals 2013',len(tset13),'2015',len(tset15),'sections',collections.Counter(b13.sec_of(a) for a in tset13), 'in BSS?',sum(1 for a in tset13 if a-BASE-b13.secs['.data'][0]>=b13.secs['.data'][3]))
def refs(b,targets,skip):
    # relocated dwords anywhere that equal a target
    cnt=collections.defaultdict(list)
    for r in b.relocs:
        f=b.r2f(r)
        if f is None or f+4>len(b.img): continue
        t=struct.unpack_from('<I',b.img,f)[0]
        if t in targets: cnt[t].append(r+BASE)
    other=[(t,x) for t,xs in cnt.items() for x in xs if (x-2) not in skip]
    return cnt,other
cnt13,oth13=refs(b13,tset13,set(v for v,_,_ in tg13))
cnt15,oth15=refs(b15,tset15,set(v for v,_,_ in tg15))
print('refs to changed-initializer globals other than the initializers: 2013',len(oth13),'2015',len(oth15))
print(' sample',[(hex(t),hex(x)) for t,x in oth13[:10]])
# also refs at interior offsets (target+1..3)?
with open('changed_small_functions.tsv','w') as f:
    f.write('va_2013\tva_2015\tpdb_name\tobj\ttarget_global_2013\timm_2013\ttarget_global_2015\timm_2015\n')
    for (v13,a13_,i13),(v15,a15_,i15) in zip(sorted(tg13),sorted(tg15)):
        nm=';'.join(sorted(set(x[1] for x in byva.get(v13,[])))); ob=';'.join(sorted(set(mods[x[2]]['mod'].split('\\')[-1] for x in byva.get(v13,[]))))
        f.write('0x%08X\t0x%08X\t%s\t%s\t0x%08X\t0x%X\t0x%08X\t0x%X\n'%(v13,v15,nm,ob,a13_,i13,a15_,i15))
pickle.dump((tg13,tg15),open('small.pkl','wb'))
