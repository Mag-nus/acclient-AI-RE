import pickle, collections, bisect, hashlib, struct, sys
from lib import *
b13=Build(P13,'13'); b15=Build(P15,'15')
d=pickle.load(open('step5.pkl','rb'))
def mk(b,chs,sg):
    starts=sorted(k[0] for k in chs); n={k[0]:k[1] for k in chs}
    sig={k[0]:sg[k][0] for k in chs}
    return starts,n,sig
C13=mk(b13,d['c13'],d['s13']); C15=mk(b15,d['c15'],d['s15'])
wl=pickle.load(open('wl.pkl','rb'))
C13=(C13[0],C13[1],wl['levels13'][1]); C15=(C15[0],C15[1],wl['levels15'][1])
def secrange(b,nm):
    va,vs,ro,rs=b.secs[nm]; return BASE+va, vs, rs
def token(b,C,t):
    sec=b.sec_of(t)
    if sec=='.text':
        starts,n,sig=C
        i=bisect.bisect_right(starts,t)-1
        s=starts[i]
        return hashlib.sha1(b'C'+sig[s]+struct.pack('<I',t-s)).digest()[:4]
    if sec in ('.rdata','.data','.data1'):
        va,vs,ro,rs=b.secs[sec]
        off=t-BASE-va
        if off>=rs or (sec=='.data' and off>=rs): return b'BSS!'
        fo=ro+off
        raw=bytes(b.img[fo:fo+64])
        # ascii string?
        z=raw.find(b'\0')
        if z>=3 and all(32<=c<127 or c in(9,10,13) for c in raw[:z]): return hashlib.sha1(b'S'+raw[:z]).digest()[:4]
        if z<0 and all(32<=c<127 or c in(9,10,13) for c in raw): return hashlib.sha1(b'S'+raw).digest()[:4]
        # wide string?
        if len(raw)>=8 and raw[1]==0 and raw[3]==0 and 32<=raw[0]<127 and 32<=raw[2]<127:
            w=raw.decode('utf-16le',errors='ignore').split('\0')[0]
            return hashlib.sha1(b'W'+w.encode()).digest()[:4]
        # masked 16 bytes at target
        zr=bytes(b.zimg[fo:fo+16]) if sec!='.data1' else raw[:16]
        return hashlib.sha1(b'D'+zr).digest()[:4]
    return b'OTH!'
def tokenised(b,C,sec):
    va,vs,ro,rs=b.secs[sec]
    n=min(vs,rs)
    buf=bytearray(b.img[ro:ro+n])
    rel=[]
    lo=va; i=bisect.bisect_left(b.relocs,lo)
    while i<len(b.relocs) and b.relocs[i]<lo+n:
        o=b.relocs[i]-lo
        if o+4<=n:
            t=struct.unpack_from('<I',b.img,ro+o)[0]
            buf[o:o+4]=token(b,C,t); rel.append(o)
        i+=1
    return bytes(buf),rel,BASE+va
def blocks(A,B,k=16):
    def uniq(X):
        seen={}; 
        for i in range(0,len(X)-k+1):
            g=X[i:i+k]
            if g in seen: seen[g]=-1
            else: seen[g]=i
        return {g:i for g,i in seen.items() if i>=0}
    ua=uniq(A); ub=uniq(B)
    anchors=sorted((i,ub[g]) for g,i in ua.items() if g in ub)
    covA=bytearray(len(A)); covB=bytearray(len(B)); out=[]
    for i,j in anchors:
        if covA[i] or covB[j]: continue
        s=0
        while i-s-1>=0 and j-s-1>=0 and not covA[i-s-1] and not covB[j-s-1] and A[i-s-1]==B[j-s-1]: s+=1
        e=0
        while i+e<len(A) and j+e<len(B) and not covA[i+e] and not covB[j+e] and A[i+e]==B[j+e]: e+=1
        i0=i-s;j0=j-s;L=s+e
        for x in range(i0,i0+L): covA[x]=1
        for x in range(j0,j0+L): covB[x]=1
        out.append((i0,j0,L))
    return sorted(out),covA,covB
def resid(cov):
    out=[];s=None
    for i,c in enumerate(cov):
        if not c:
            if s is None: s=i
        elif s is not None: out.append((s,i-s)); s=None
    if s is not None: out.append((s,len(cov)-s))
    return out
res={}
for sec in ('.rdata','.data','.data1'):
    A,relA,baseA=tokenised(b13,C13,sec); B,relB,baseB=tokenised(b15,C15,sec)
    bl,covA,covB=blocks(A,B)
    rA=resid(covA); rB=resid(covB)
    print(sec,'len',len(A),len(B),'blocks',len(bl),'covered',sum(covA),sum(covB),'resid13',len(rA),sum(x[1] for x in rA),'resid15',len(rB),sum(x[1] for x in rB))
    res[sec]=dict(A=A,B=B,relA=relA,relB=relB,baseA=baseA,baseB=baseB,blocks=bl,rA=rA,rB=rB)
pickle.dump(res,open('data1b.pkl','wb'))
