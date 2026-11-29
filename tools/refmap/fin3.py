import pickle, collections, bisect, struct, re
from lib import *
b13=Build(P13,'13'); b15=Build(P15,'15')
p=pickle.load(open('prop4.pkl','rb')); t=pickle.load(open('tp.pkl','rb')); d=pickle.load(open('step5.pkl','rb'))
vd=p['valdiff']
L13=struct.pack('<10I',0x7FFF,0x4000,0x2FD0,0x2000,0xFD0,0xCB2,0xA00,0x800,0x600,0x400)
def findall(b,pat):
    out=[];pos=0
    while True:
        j=b.img.find(pat,pos)
        if j<0: break
        out.append(j+BASE); pos=j+1
    return out
lad=findall(b13,L13); sp=[a for a in findall(b13,struct.pack('<II',0x400,0x7FFF)) if b13.sec_of(a)=='.data']
pe=struct.unpack_from('<I',b13.img,0x3C)[0]; dd=pe+24+96
dirs=[struct.unpack_from('<II',b13.img,dd+8*i) for i in range(16)]
names=['export','import','resource','exception','security','reloc','debug','arch','gp','tls','loadcfg','boundimp','iat','delayimp','clr','res']
print({names[i]:(hex(BASE+r),s) for i,(r,s) in enumerate(dirs) if r})
imp=(BASE+dirs[1][0],BASE+dirs[1][0]+dirs[1][1]); iat=(BASE+dirs[12][0],BASE+dirs[12][0]+dirs[12][1]); dbg=(BASE+dirs[6][0],BASE+dirs[6][0]+dirs[6][1])
cls=collections.Counter(); rest=[]
def incl(a,ranges,ln):
    i=bisect.bisect_right(ranges,a)-1
    return i>=0 and ranges[i]<=a<ranges[i]+ln
lad.sort(); sp.sort()
for a in sorted(vd):
    if incl(a,lad,40): cls['data-rate ladder tables (169 x 40 B, .rdata, unreferenced)']+=1
    elif incl(a,sp,8): cls['static LOWEST/HIGHEST_DATA_RATE pairs (52 x 8 B, .data)']+=1
    elif 0x7C73E8<=a<0x7C73E8+1632 or 0x7C7D38<=a<0x7C7D38+1632 or 0x804450<=a<0x804450+1632: cls['command-ID tables (3 copies)']+=1
    elif 0x7E34CC<=a<0x7E34CC+120: cls['ACCmdInterp emote command-ID table (30 entries)']+=1
    elif iat[0]<=a<iat[1]: cls['IAT (import RVAs)']+=1
    elif imp[0]<=a<imp[1]+0x2000 and b13.sec_of(a)=='.rdata' and a>=imp[0]: cls['import directory / lookup tables / hint-name RVAs']+=1
    elif dbg[0]<=a<dbg[1]: cls['debug directory']+=1
    else: rest.append(a)
for k,v in cls.items(): print('%5d bytes  %s'%(v,k))
# group rest
rr=[]
for a in rest:
    if rr and a-rr[-1][1]<=8: rr[-1][1]=a+1; rr[-1][2]+=1
    else: rr.append([a,a+1,1])
print('remaining ranges',len(rr),'bytes',len(rest))
for s,e,n in rr:
    s4=s&~3; ln=min(((e+3)&~3)-s4,48); a15=vd[s][0]-(s-s4)
    def pr(x): return ''.join(chr(c) if 32<=c<127 else '.' for c in x)
    print('  2013 %08X -> 2015 %08X  %3d bytes differ | %s -> %s | %s -> %s'%(s4,a15,n,b13.rd(s4,ln).hex()[:48],b15.rd(a15,ln).hex()[:48],pr(b13.rd(s4,ln)),pr(b15.rd(a15,ln))))
# the 7 manually paired equal chunks: reference consistency
pairs=t['pairs']; M=p['Mdata']
n13={k[0]:k[1] for k in d['s13']}; m13={k[0]:v[1] for k,v in d['s13'].items()}
st13=sorted(n13); st15=sorted(k[0] for k in d['s15'])
def cont(st,va):
    i=bisect.bisect_right(st,va)-1; return st[i],va-st[i]
for c13 in (0x4646B0,0x48C7F0,0x4F2A00,0x58E4C0,0x58F090,0x58F0B0,0x5D2090):
    c15=pairs[c13]; bad=[]; n=n13[c13]
    for o in b13.reloc_offs(c13,n):
        if o<0 or o+4>n: continue
        a=b13.u32(c13+o); c=b15.u32(c15+o)
        if b13.sec_of(a)=='.text':
            ca,oa=cont(st13,a); cc,oc=cont(st15,c)
            if pairs.get(ca)!=cc or oa!=oc: bad.append(('code',hex(a),hex(c)))
        elif M.get(a,c)!=c: bad.append(('data',hex(a),hex(c)))
    for o in m13[c13]:
        a=(c13+o+4+struct.unpack('<i',b13.rd(c13+o,4))[0])&0xffffffff; c=(c15+o+4+struct.unpack('<i',b15.rd(c15+o,4))[0])&0xffffffff
        if b13.tlo<=a<b13.thi:
            ca,oa=cont(st13,a); cc,oc=cont(st15,c)
            if pairs.get(ca)!=cc or oa!=oc: bad.append(('rel32',hex(a),hex(c)))
    print(hex(c13),'->',hex(c15),'inconsistent refs:',bad)
# anchors
out={x[0]:x for x in t['out']}
for a in (0x508FA0,0x509700,0x58F300,0x53EFE0,0x53F120,0x53ED10,0x415460,0x55AF00,0x43BA60,0x59FB00,0x6B6760):
    x=out.get(a); print(hex(a),x[2][:45] if x else None,x[3] if x else None,x[5] if x else None)
