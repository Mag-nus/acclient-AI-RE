import pickle, collections, bisect, struct, sys, hashlib
from lib import *
b13=Build(P13,'13'); b15=Build(P15,'15')
d=pickle.load(open('step5.pkl','rb'))
wl=pickle.load(open('wl.pkl','rb'))
s13=d['s13']; s15=d['s15']
st13=sorted(k[0] for k in s13); st15=sorted(k[0] for k in s15)
n13={k[0]:k[1] for k in s13}; n15={k[0]:k[1] for k in s15}
sg13={k[0]:v[0] for k,v in s13.items()}; sg15={k[0]:v[0] for k,v in s15.items()}
m13={k[0]:v[1] for k,v in s13.items()}
def cont(st,va):
    i=bisect.bisect_right(st,va)-1; return st[i],va-st[i]
pairs={}; rev={}; queue=[]; conflicts=[]; sigdiff={}
Mdata={}; Rdata={}; Msrc={}
def initdata(b,t):
    s=b.sec_of(t)
    if s not in ('.rdata','.data','.data1'): return False
    va,vs,ro,rs=b.secs[s]
    return (t-BASE-va)<rs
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
def seeds(l13,l15,tag):
    w13=collections.defaultdict(list); w15=collections.defaultdict(list)
    for k,v in l13.items(): w13[v].append(k)
    for k,v in l15.items(): w15[v].append(k)
    for h,a in w13.items():
        c=w15.get(h,[])
        if len(a)==1 and len(c)==1: pair(a[0],c[0],(tag,))
seeds(sg13,sg15,'seed0'); seeds(wl['levels13'][1],wl['levels15'][1],'seed1')
print('seeds',len(pairs)); drain()
print('after code propagation: pairs',len(pairs),'Mdata',len(Mdata),'conflicts',len(conflicts),'sigdiff',len(sigdiff))
# data tokens for guarded links
def dtok(b,t):
    s=b.sec_of(t)
    if not initdata(b,t): return b'BSS' if s else b'NONE'
    fo=b.r2f(t-BASE); raw=bytes(b.img[fo:fo+64])
    z=raw.find(b'\0')
    if z>=1 and all(32<=c<127 or c in(9,10,13) for c in raw[:z]): return b'S'+raw[:z]
    return b'D'+bytes(b.zimg[fo:fo+8]) if s!='.data1' else b'D'+raw[:8]
valdiff={}; reldiff={}; guarded=[]; walked={}; segC=[]; segN=[]
def walk(a13,a15,L,consistent):
    ro13=set(o for o in b13.reloc_offs(a13,L) if 0<=o and o+4<=L)
    ro15=set(o for o in b15.reloc_offs(a15,L) if 0<=o and o+4<=L)
    A=b13.rd(a13,L); B=b15.rd(a15,L)
    k=0
    while k<L:
        r13=k in ro13; r15=k in ro15
        if r13 and r15:
            t13,t15=struct.unpack_from('<I',A,k)[0],struct.unpack_from('<I',B,k)[0]
            if consistent: link(t13,t15,('data',a13+k))
            else:
                sa=b13.sec_of(t13); sb=b15.sec_of(t15)
                ok=False
                if sa==sb=='.text':
                    c13,o13=cont(st13,t13); c15,o15=cont(st15,t15)
                    ok=(o13==o15 and sg13[c13]==sg15[c15])
                elif sa==sb and sa is not None:
                    ok=dtok(b13,t13)==dtok(b15,t15)
                if ok: link(t13,t15,('dataN',a13+k))
                else: guarded.append((a13+k,a15+k,t13,t15)); return k
            k+=4
        elif r13!=r15:
            if not consistent: return k
            reldiff[a13+k]=(a15+k,r13); k+=4
        else:
            if A[k]!=B[k]:
                if not consistent and False: return k
                valdiff[a13+k]=(a15+k,A[k],B[k])
            k+=1
    return L
def data_pass():
    global segC,segN
    segC=[];segN=[]
    anch=sorted(t for t in Mdata if initdata(b13,t))
    r15=sorted(Rdata)
    for i,a in enumerate(anch):
        b=Mdata[a]
        sec=b13.sec_of(a); va,vs,ro,rs=b13.secs[sec]; end13=BASE+va+min(vs,rs)
        nxt=anch[i+1] if i+1<len(anch) and anch[i+1]<end13 else end13
        L=nxt-a
        sec5=b15.sec_of(b); va5,vs5,ro5,rs5=b15.secs[sec5]; end15=BASE+va5+min(vs5,rs5)
        j=bisect.bisect_right(r15,b); nb=r15[j] if j<len(r15) and r15[j]<end15 else end15
        L15=nb-b
        cons=(L==L15) and (nxt==end13 and nb==end15 or (nxt in Mdata and Mdata[nxt]==nb))
        if cons:
            segC.append((a,b,L))
            if walked.get((a,b))!=('C',L): walk(a,b,L,True); walked[(a,b)]=('C',L)
        else:
            Lw=min(L,L15)
            if walked.get((a,b))!=('N',Lw):
                w=walk(a,b,Lw,False); walked[(a,b)]=('N',Lw)
            segN.append((a,b,L,L15))
for it in range(30):
    before=(len(pairs),len(Mdata))
    data_pass(); drain()
    conflicts[:]=list(dict.fromkeys(conflicts))
    after=(len(pairs),len(Mdata))
    print('data pass',it,after,'conflicts',len(conflicts),'segC',len(segC),sum(s[2] for s in segC),'segN',len(segN),sum(s[2] for s in segN),sum(s[3] for s in segN)); sys.stdout.flush()
    if after==before: break
print('conflict kinds',collections.Counter(c[0] for c in conflicts))
print('sigdiff pairs',len(sigdiff),'valdiff bytes',len(valdiff),'reldiff',len(reldiff),'guarded stops',len(guarded))
unp13=[c for c in st13 if c not in pairs]; unp15=[c for c in st15 if c not in rev]
print('unpaired chunks 2013',len(unp13),sum(n13[c] for c in unp13),'2015',len(unp15),sum(n15[c] for c in unp15))
pickle.dump(dict(pairs=pairs,rev=rev,conflicts=conflicts,sigdiff=sigdiff,Mdata=Mdata,Rdata=Rdata,Msrc=Msrc,valdiff=valdiff,reldiff=reldiff,guarded=guarded,segC=segC,segN=segN,unp13=unp13,unp15=unp15),open('prop3.pkl','wb'))
