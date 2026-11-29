import pickle, collections, bisect, hashlib, struct, sys
from lib import *
b13=Build(P13,'13'); b15=Build(P15,'15')
d=pickle.load(open('step5.pkl','rb'))
H=lambda *a: hashlib.sha1(b'|'.join(a)).digest()
class Side:
    def __init__(self,b,chs,sg):
        self.b=b
        self.st=sorted(k[0] for k in chs); self.n={k[0]:k[1] for k in chs}
        self.sig0={k[0]:sg[k][0] for k in chs}; self.m={k[0]:sg[k][1] for k in chs}
        pe=struct.unpack_from('<I',b.img,0x3C)[0]; dd=pe+24+96
        r,sz=struct.unpack_from('<II',b.img,dd+12*8); self.iat=(BASE+r,BASE+r+sz)
    def cont(self,va):
        i=bisect.bisect_right(self.st,va)-1; return self.st[i],va-self.st[i]
    def dtok(self,t):
        b=self.b; sec=b.sec_of(t)
        if sec in ('.rdata','.data','.data1'):
            va,vs,ro,rs=b.secs[sec]; off=t-BASE-va
            if self.iat[0]<=t<self.iat[1]:
                rva=b.u32(t)
                if rva&0x80000000: return H(b'I',struct.pack('<I',rva))[:6]
                fo=b.r2f(rva); z=b.img.find(b'\0',fo+2); return H(b'I',bytes(b.img[fo+2:z]))[:6]
            if off>=rs: return b'BSS!'
            fo=ro+off; raw=bytes(b.img[fo:fo+96])
            z=raw.find(b'\0')
            if z>=2 and all(32<=c<127 or c in(9,10,13) for c in raw[:z]): return H(b'S',raw[:z])[:6]
            if z<0 and all(32<=c<127 or c in(9,10,13) for c in raw): return H(b'S',raw)[:6]
            if len(raw)>=8 and raw[1]==0 and raw[3]==0 and 32<=raw[0]<127 and 32<=raw[2]<127:
                w=raw.decode('utf-16le',errors='ignore').split('\0')[0]; return H(b'W',w.encode())[:6]
            zr=bytes(b.zimg[fo:fo+16]) if sec!='.data1' else raw[:16]
            return H(b'D',zr)[:6]
        return b'OTH!'
    def refine(self,sig):
        out={}
        b=self.b
        for c in self.st:
            n=self.n[c]; parts=[sig[c]]
            for o in b.reloc_offs(c,n):
                if o<0 or o+4>n: continue
                t=b.u32(c+o)
                if b.sec_of(t)=='.text': parts.append(b'c')
                else: parts.append(self.dtok(t))
            out[c]=H(*parts)
        return out
S13=Side(b13,d['c13'],d['s13']); S15=Side(b15,d['c15'],d['s15'])
def stats(a,b,label):
    ha=collections.Counter(a.values()); hb=collections.Counter(b.values())
    u=sum(1 for h,c in ha.items() if c==1 and hb.get(h,0)==1)
    o13=sum(c for h,c in ha.items() if h not in hb); o15=sum(c for h,c in hb.items() if h not in ha)
    imb=sum(1 for h,c in ha.items() if h in hb and hb[h]!=c)
    print(label,'classes',len(ha),len(hb),'unique 1:1',u,'only13',o13,'only15',o15,'imbalanced classes',imb)
r13=S13.sig0; r15=S15.sig0
stats(r13,r15,'sig0')
levels13=[r13]; levels15=[r15]
for lvl in range(1,2):
    r13=S13.refine(r13); r15=S15.refine(r15)
    stats(r13,r15,'sig%d'%lvl)
    levels13.append(r13); levels15.append(r15)
print('IAT',[hex(x) for x in S13.iat],[hex(x) for x in S15.iat])
pickle.dump(dict(levels13=levels13,levels15=levels15),open('wl.pkl','wb'))
