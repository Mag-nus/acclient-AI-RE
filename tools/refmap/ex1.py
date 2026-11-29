import pickle, collections, bisect, struct
from lib import *
b13=Build(P13,'13'); b15=Build(P15,'15')
p=pickle.load(open('prop4.pkl','rb')); vr=pickle.load(open('valranges.pkl','rb'))
def refs(b,lo,hi):
    out=[]
    for r in b.relocs:
        f=b.r2f(r)
        if f is None or f+4>len(b.img): continue
        t=struct.unpack_from('<I',b.img,f)[0]
        if lo<=t<hi: out.append((r+BASE,t))
    return out
def hexd(b,va,n):
    x=b.rd(va,n); return ' '.join(x[i:i+4].hex() for i in range(0,n,4))
print('(i) 2015 0x7E5780..:',hexd(b15,0x7E5778,48)); print('    2013 0x7E46A8..:',hexd(b13,0x7E46A8,44))
print('   refs into 2015 [7E577C,7E57A0):',[(hex(a),hex(t)) for a,t in refs(b15,0x7E577C,0x7E57A0)])
print('   refs into 2013 [7E46AC,7E46C8):',[(hex(a),hex(t)) for a,t in refs(b13,0x7E46AC,0x7E46C8)])
print('(iii) 2015 .data 0x81C590:',hexd(b15,0x81C590,64)); print('     2013 .data 0x81B590:',hexd(b13,0x81B590,48))
print('   refs into 2015 [81C598,81C5C0):',[(hex(a),hex(t)) for a,t in refs(b15,0x81C598,0x81C5C0)])
print('   refs into 2013 [81B598,81B5B0):',[(hex(a),hex(t)) for a,t in refs(b13,0x81B598,0x81B5B0)])
# (iv) 10-entry id table
for s4,n,sh,old,new in vr:
    if old.hex().startswith('1501004316010013170100431801004319010043'):
        print('(iv) table 2013 %08X (%d bytes) -> 2015 %08X'%(s4,n,s4+sh)); print('    13:',hexd(b13,s4-8,n+16)); print('    15:',hexd(b15,s4+sh-8,n+16))
        print('   refs 2013:',[(hex(a),hex(t)) for a,t in refs(b13,s4-8,s4+n)])
    if old.hex()=='0000d03f': print('ElementalMod at 2013 %08X -> 2015 %08X'%(s4,s4+sh), hexd(b13,s4-4,8), hexd(b15,s4+sh-4,8), struct.unpack('<d',b13.rd(s4-4,8)), struct.unpack('<d',b15.rd(s4+sh-4,8)))
# (ii) moved blocks
def cmpblock(a13,a15,L):
    A=b13.rd(a13,L); B=b15.rd(a15,L)
    ro13=set(o for o in b13.reloc_offs(a13,L) if 0<=o<=L-4); ro15=set(o for o in b15.reloc_offs(a15,L) if 0<=o<=L-4)
    M=p['Mdata']; pairs=p['pairs']
    diff=0; relmis=len(ro13^ro15); ptr_ok=ptr_bad=ptr_unk=0; k=0
    while k<L:
        if k in ro13 and k in ro15:
            t13,t15=struct.unpack_from('<I',A,k)[0],struct.unpack_from('<I',B,k)[0]
            if b13.sec_of(t13)=='.text':
                if pairs.get(t13)==t15: ptr_ok+=1
                elif t13 in pairs: ptr_bad+=1
                else: ptr_unk+=1
            else:
                if M.get(t13)==t15: ptr_ok+=1
                elif t13 in M: ptr_bad+=1
                else:
                    # content compare 32 bytes
                    ptr_unk+=1
            k+=4
        else:
            if A[k]!=B[k]: diff+=1
            k+=1
    return dict(bytediff=diff,relmis=relmis,ptr_ok=ptr_ok,ptr_bad=ptr_bad,ptr_unk=ptr_unk)
print('(ii) moved 11224 block:',cmpblock(0x7ED0EC,0x7EE1C4,11224))
print('    table 40B: 13',hexd(b13,0x7CEC80,40)); print('              15',hexd(b15,0x7CFC8C,44)); print('              15@7E6228',hexd(b15,0x7E6228-8,24),' 13@7CEC6C',hexd(b13,0x7CEC6C,24))
