import pickle, collections, bisect, struct, re
from lib import *
from xdis import dis
b13=Build(P13,'13'); b15=Build(P15,'15')
p=pickle.load(open('prop4.pkl','rb')); vr=pickle.load(open('valranges.pkl','rb'))
L13=struct.pack('<10I',0x7FFF,0x4000,0x2FD0,0x2000,0xFD0,0xCB2,0xA00,0x800,0x600,0x400)
L15=struct.pack('<10I',0x80000,0x80000,0x80000,0x40000,0x20000,0x10000,0x7FFF,0x4000,0x2000,0xFD0)
def findall(b,pat):
    out=[];pos=0
    while True:
        j=b.img.find(pat,pos)
        if j<0: break
        out.append(j); pos=j+1
    return out
f13=findall(b13,L13); f15=findall(b15,L15)
print('ladder instances (raw 40-byte pattern, file offsets): 2013',len(f13),'2015',len(f15),' 2013 pattern in 2015:',len(findall(b15,L13)),' 2015 pattern in 2013:',len(findall(b13,L15)))
print(' sections 2013',collections.Counter(b13.sec_of(x+BASE) for x in f13),'2015',collections.Counter(b15.sec_of(x+BASE) for x in f15))
def allrefs(b):
    m=collections.defaultdict(list)
    for r in b.relocs:
        f=b.r2f(r)
        if f is None or f+4>len(b.img): continue
        m[struct.unpack_from('<I',b.img,f)[0]].append(r+BASE)
    return m
R13=allrefs(b13); R15=allrefs(b15)
def refsinto(R,lo,hi): return [(t,x) for t in range(lo,hi) for x in R.get(t,[])]
r13=[(t,x) for o in f13 for (t,x) in refsinto(R13,o+BASE,o+BASE+40)]
r15=[(t,x) for o in f15 for (t,x) in refsinto(R15,o+BASE,o+BASE+40)]
print('relocated references into any ladder instance: 2013',len(r13),'2015',len(r15))
for t,x in r13[:20]: print('   2013 ref at %08X -> %08X (instance+%d) sec %s'%(x,t,min((t-(o+BASE)) for o in f13 if o+BASE<=t<o+BASE+40),b13.sec_of(x)))
for t,x in r15[:20]: print('   2015 ref at %08X -> %08X sec %s'%(x,t,b15.sec_of(x)))
# static LOW/HIGH pairs in .data
P13_=struct.pack('<II',0x400,0x7FFF); P15_=struct.pack('<II',0xFD0,0x80000)
s13=[o+BASE for o in findall(b13,P13_) if b13.sec_of(o+BASE)=='.data']; s15=[o+BASE for o in findall(b15,P15_) if b15.sec_of(o+BASE)=='.data']
print('static {LOWEST,HIGHEST} pairs in .data: 2013',len(s13),'2015',len(s15))
rr13=[(t,x) for a in s13 for (t,x) in refsinto(R13,a,a+8)]; rr15=[(t,x) for a in s15 for (t,x) in refsinto(R15,a,a+8)]
print(' refs into them: 2013',len(rr13),'2015',len(rr15))
c=collections.Counter()
for t,x in rr13:
    pre=bytes(b13.img[x-BASE-2:x-BASE]).hex(); c[(pre, 'LOW' if b13.u32(t)==0x400 and (t in s13) else 'HIGH' if (t-4) in s13 else '?')]+=1
print(' 2013 ref opcode-prefix/kind',c)
# show a few non-trivial
shown=0
for t,x in rr13:
    pre=bytes(b13.img[x-BASE-1:x-BASE])
    if pre!=b'\xa1' and shown<6:
        print(dis('13',x-8,24)); shown+=1
# third copies following static pairs? what follows each pair
print(' dword after pair (2013):',collections.Counter(hex(b13.u32(a+8)) for a in s13).most_common(5))
print(' dword after pair (2015):',collections.Counter(hex(b15.u32(a+8)) for a in s15).most_common(5))
