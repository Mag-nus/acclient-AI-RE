import pickle, collections, bisect, struct, sys
from lib import *
b13=Build(P13,'13'); b15=Build(P15,'15')
d=pickle.load(open('step5.pkl','rb'))
res=pickle.load(open('data2b.pkl','rb'))
s13=d['s13']; s15=d['s15']
st13=sorted(k[0] for k in s13); st15=sorted(k[0] for k in s15)
n13={k[0]:k[1] for k in s13}; n15={k[0]:k[1] for k in s15}
sg13={k[0]:v[0] for k,v in s13.items()}; sg15={k[0]:v[0] for k,v in s15.items()}
m13={k[0]:v[1] for k,v in s13.items()}
def cont(st,va):
    i=bisect.bisect_right(st,va)-1; return st[i],va-st[i]
h13=collections.defaultdict(list); h15=collections.defaultdict(list)
for k,v in sg13.items(): h13[v].append(k)
for k,v in sg15.items(): h15[v].append(k)
pairs={}; rev={}; queue=[]; conflicts=[]; sigdiff={}
Mdata={}; Rdata={}; Msrc={}
def pair(c13,c15,src):
    if c13 in pairs:
        if pairs[c13]!=c15: conflicts.append(('code-multi',c13,pairs[c13],c15,src))
        return
    if c15 in rev and rev[c15]!=c13:
        conflicts.append(('code-fold',c13,rev[c15],c15,src)); return
    pairs[c13]=c15; rev[c15]=c13
    if sg13[c13]==sg15[c15]: queue.append((c13,c15))
    else: sigdiff[c13]=(c15,src)
def link(t13,t15,src):
    a=b13.sec_of(t13); b=b15.sec_of(t15)
    if a!=b: conflicts.append(('sec',t13,t15,None,src)); return
    if a=='.text':
        c13,o13=cont(st13,t13); c15,o15=cont(st15,t15)
        if o13!=o15: conflicts.append(('off',t13,t15,(c13,c15),src))
        else: pair(c13,c15,src)
    else:
        if t13 in Mdata:
            if Mdata[t13]!=t15: conflicts.append(('data-multi',t13,Mdata[t13],t15,src))
            return
        if t15 in Rdata and Rdata[t15]!=t13:
            conflicts.append(('data-fold',t13,Rdata[t15],t15,src)); return
        Mdata[t13]=t15; Rdata[t15]=t13; Msrc[t13]=src
def drain():
    while queue:
        c13,c15=queue.pop()
        n=n13[c13]
        for o in b13.reloc_offs(c13,n):
            if o<0 or o+4>n: continue
            link(b13.u32(c13+o),b15.u32(c15+o),('code',c13+o))
        for o in m13[c13]:
            t13=c13+o+4+struct.unpack('<i',b13.rd(c13+o,4))[0]
            t15=c15+o+4+struct.unpack('<i',b15.rd(c15+o,4))[0]
            link(t13&0xffffffff,t15&0xffffffff,('rel32',c13+o))
for h,a in h13.items():
    c=h15.get(h,[])
    if len(a)==1 and len(c)==1: pair(a[0],c[0],('seed',))
wl=pickle.load(open('wl.pkl','rb'))
w13=collections.defaultdict(list); w15=collections.defaultdict(list)
for k,v in wl['levels13'][1].items(): w13[v].append(k)
for k,v in wl['levels15'][1].items(): w15[v].append(k)
for h,a in w13.items():
    c=w15.get(h,[])
    if len(a)==1 and len(c)==1: pair(a[0],c[0],('seed1',))
print('seeds',len(pairs))
drain()
print('after code propagation: pairs',len(pairs),'of',len(st13),'/',len(st15),'Mdata',len(Mdata),'conflicts',len(conflicts),'sigdiff',len(sigdiff))
# data positional maps
segs=[]   # (a13,a15,L,kind,sec)
for sec in ('.rdata','.data','.data1'):
    r=res[sec]
    for i,j,L in r['blocks']: segs.append((r['baseA']+i,r['baseB']+j,L,'block',sec))
    for g in r.get('gaps',[]):
        ga,gb=g[0],g[1]
        if ga[1]==gb[1] and ga[1]>0: segs.append((r['baseA']+ga[0],r['baseB']+gb[0],ga[1],'gap',sec))
segs.sort()
sa=[s[0] for s in segs]
def dmap(t13):
    i=bisect.bisect_right(sa,t13)-1
    if i>=0 and segs[i][0]<=t13<segs[i][0]+segs[i][2]: return segs[i][1]+(t13-segs[i][0]), segs[i][3]
    return None,None
relstat=collections.Counter()
def data_pass():
    for a13,a15,L,kind,sec in segs:
        ro13=set(o for o in b13.reloc_offs(a13,L) if 0<=o and o+4<=L)
        ro15=set(o for o in b15.reloc_offs(a15,L) if 0<=o and o+4<=L)
        for o in sorted(ro13&ro15):
            link(b13.u32(a13+o),b15.u32(a15+o),('data',a13+o,kind))
        for o in sorted(ro13^ro15):
            conflicts.append(('relocness',a13+o,a15+o,o in ro13,('data',kind)))
for it in range(10):
    before=(len(pairs),len(Mdata),len(conflicts))
    data_pass(); drain()
    # dedupe conflicts
    conflicts[:]=list(dict.fromkeys(conflicts))
    after=(len(pairs),len(Mdata),len(conflicts))
    print('data pass',it,after)
    if after==before: break
# check Mdata against block map
bm=collections.Counter(); bad=[]
for t13,t15 in Mdata.items():
    e,kind=dmap(t13)
    if e is None:
        s=b13.sec_of(t13)
        if s is None: bm['unmapped-nosec']+=1; continue
        va,vs,ro,rs=b13.secs[s]
        bm['unmapped-bss' if (s=='.data' and t13-BASE-va>=rs) else 'unmapped-'+str(s)]+=1
    elif e==t15: bm['agree-'+kind]+=1
    else: bm['DISAGREE']+=1; bad.append((t13,t15,e,Msrc[t13]))
print('Mdata vs block map',bm)
pickle.dump(dict(pairs=pairs,rev=rev,conflicts=conflicts,sigdiff=sigdiff,Mdata=Mdata,Msrc=Msrc,bad=bad,segs=segs),open('prop2.pkl','wb'))
print('conflict kinds',collections.Counter(c[0] for c in conflicts))
print('sigdiff pairs',len(sigdiff))
unp13=[c for c in st13 if c not in pairs]; unp15=[c for c in st15 if c not in rev]
print('unpaired chunks 2013',len(unp13),sum(n13[c] for c in unp13),'2015',len(unp15),sum(n15[c] for c in unp15))

pdb=load_pdb()
nm=collections.defaultdict(set)
for va,ln,name,mi in pdb['procs']: nm[va].add(name)
def N(va):
    c,o=cont(st13,va)
    x=';'.join(sorted(nm.get(c,[])))[:60]
    return '%s+%X'%(x,o) if o else x
print('--- conflicts')
for c in conflicts:
    kind=c[0]
    print(kind, ' '.join(('%08X'%x if isinstance(x,int) and not isinstance(x,bool) else str(x)) for x in c[1:4]), c[4], '|', N(c[1]) if b13.sec_of(c[1])=='.text' else '')
print('--- sigdiff pairs')
for c13,(c15,src) in sorted(sigdiff.items()):
    print('%08X -> %08X  n13=%d n15=%d  %s  src=%s'%(c13,c15,n13[c13],n15[c15],N(c13),src[:2]))
print('--- unpaired 2013 (non 16B listed)')
cls=collections.Counter()
for c in unp13:
    cls[(n13[c],len(h13[sg13[c]]),len(h15.get(sg13[c],[])))]+=1
print(sorted(cls.items(),key=lambda x:-x[1])[:30])
cls=collections.Counter()
for c in unp15:
    cls[(n15[c],len(h13.get(sg15[c],[])),len(h15[sg15[c]]))]+=1
print(sorted(cls.items(),key=lambda x:-x[1])[:30])
pickle.dump(dict(unp13=unp13,unp15=unp15),open('unp2.pkl','wb'))
