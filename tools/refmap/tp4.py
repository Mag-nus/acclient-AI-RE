import pickle, collections, bisect, struct, re, random, hashlib
from lib import *
b13=Build(P13,'13'); b15=Build(P15,'15')
d=pickle.load(open('step5.pkl','rb')); t=pickle.load(open('tp.pkl','rb'))
out=t['out']; rev=t['rev']
s13=d['s13']; s15=d['s15']
st13=sorted(k[0] for k in s13); st15=sorted(k[0] for k in s15)
sg13={k[0]:v[0] for k,v in s13.items()}; sg15={k[0]:v[0] for k,v in s15.items()}
n13={k[0]:k[1] for k in s13}; n15={k[0]:k[1] for k in s15}
m13={k[0]:v[1] for k,v in s13.items()}; m15={k[0]:v[1] for k,v in s15.items()}
def cont(st,va):
    i=bisect.bisect_right(st,va)-1; return st[i],va-st[i]
def initd(b,t):
    s=b.sec_of(t)
    if s not in('.rdata','.data','.data1'): return None
    va,vs,ro,rs=b.secs[s]
    return s if (t-BASE-va)<rs else 'BSS'
def strat(b,t):
    fo=b.r2f(t-BASE); raw=bytes(b.img[fo:fo+96]); z=raw.find(b'\0')
    if z>=2 and all(32<=c<127 or c in(9,10,13) for c in raw[:z]): return raw[:z]
    return None
def local_check(va15,va13):
    """independent one-step check. returns (verdict, evidence)"""
    if va13 not in sg13: return 'bad-va13',None
    if sg13[va13]!=sg15[va15]: return 'body-differs',None
    n=n13[va13]; ev=0; bssonly=True
    for o in b13.reloc_offs(va13,n):
        if o<0 or o+4>n: continue
        a=b13.u32(va13+o); c=b15.u32(va15+o)
        sa=b13.sec_of(a); sc=b15.sec_of(c)
        if sa!=sc: return 'ref-differs',('sec',hex(va13+o))
        if sa=='.text':
            ca,oa=cont(st13,a); cc,oc=cont(st15,c)
            if oa!=oc or sg13[ca]!=sg15[cc]:
                # allowed if target is one of the changed functions? treat as differs
                return 'ref-differs',('code',hex(va13+o),hex(a),hex(c))
            ev+=1; bssonly=False
        else:
            if 0x792000<=a<0x792618 or 0x793000<=c<0x793618:
                def imp(b,t):
                    rva=b.u32(t)
                    if rva&0x80000000: return rva
                    fo=b.r2f(rva); z=b.img.find(b'\0',fo+2); return bytes(b.img[fo+2:z])
                if not(0x792000<=a<0x792618 and 0x793000<=c<0x793618) or imp(b13,a)!=imp(b15,c): return 'ref-differs',('iat',hex(a),hex(c))
                ev+=1; continue
            ia=initd(b13,a); ic=initd(b15,c)
            if ia!=ic: return 'ref-differs',('init',hex(va13+o))
            if ia=='BSS' or ia is None: continue
            xa=strat(b13,a); xc=strat(b15,c)
            if xa is not None or xc is not None:
                if xa!=xc: return 'ref-differs',('str',xa,xc)
                ev+=1; bssonly=False
            else:
                fa=b13.r2f(a-BASE); fc=b15.r2f(c-BASE)
                if b13.zimg[fa:fa+4]!=b15.zimg[fc:fc+4] and sa!='.data1': return 'ref-differs',('data4',hex(a),hex(c))
                bssonly=False
    for o in m13[va13]:
        a=(va13+o+4+struct.unpack('<i',b13.rd(va13+o,4))[0])&0xffffffff
        c=(va15+o+4+struct.unpack('<i',b15.rd(va15+o,4))[0])&0xffffffff
        if b13.tlo<=a<b13.thi and b15.tlo<=c<b15.thi:
            ca,oa=cont(st13,a); cc,oc=cont(st15,c)
            if oa!=oc or sg13[ca]!=sg15[cc]: return 'ref-differs',('call',hex(a),hex(c))
            ev+=1
    return 'consistent',ev
random.seed(20261128)
bycls=collections.defaultdict(list)
for x in out: bycls[x[3]].append(x)
for cls in ('exact','verified','predicted'):
    pool=bycls[cls]; samp=random.sample(pool,60)
    c=collections.Counter(); c2=collections.Counter(); dis=[]
    for (va15,va13,name,conf,mine,res) in samp:
        v,ev=local_check(va15,va13)
        maperr = (res not in ('ok',))
        c[v]+=1; c2['map-error' if maperr else 'map-ok']+=1
        isE=name.startswith('$E')
        c2[('E' if isE else 'named')+('-err' if maperr else '-ok')]+=1
        if (v!='consistent')!=maperr: dis.append((hex(va15),hex(va13),name[:30],v,ev,res))
    print(cls,'sample 60: local-check',dict(c),'| by map',dict(c2))
    print('    disagreements between local check and map:',dis[:8])
# whole-table local check for calibration
tot=collections.defaultdict(collections.Counter)
for (va15,va13,name,conf,mine,res) in out:
    if conf=='unmapped': continue
    v,ev=local_check(va15,va13)
    tot[conf+('/$E' if name.startswith('$E') else '/named')][(v,'map-ok' if res=='ok' else 'map-err')]+=1
for k in sorted(tot): print(k,dict(tot[k]))
