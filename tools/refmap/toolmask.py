import pickle, collections, re, subprocess, os, hashlib, bisect
from lib import *
b13=Build(P13,'13')
pdb=load_pdb()
funcs=sorted({(p[0],p[1]) for p in pdb['procs'] if p[1]>=32})
CTRL=re.compile(r'^(call|jmp|j[a-z]+|loop\w*)\b')
PAD=b'\x90'*32
buf=bytearray(); offs=[]
for va,n in funcs:
    offs.append(len(buf)); buf+=b13.img[va-BASE:va-BASE+n]; buf+=PAD      # raw bytes, like the tool (per-function slice)
tmp=os.path.join(S,'_tm.bin'); open(tmp,'wb').write(buf)
out=subprocess.run(['objdump','-D','-b','binary','-m','i386','-M','intel',tmp],capture_output=True,text=True).stdout
os.remove(tmp)
tool=[set() for _ in funcs]; extra=collections.Counter(); ex=[]
ci=0
for line in out.splitlines():
    p=line.split('\t')
    if len(p)<3: continue
    try: addr=int(p[0].strip().rstrip(':'),16)
    except ValueError: continue
    bs=p[1].split(); nb=len(bs); text=re.sub(r'\s+',' ',p[2].strip())
    if not(CTRL.match(text) and nb>=5): continue
    while ci+1<len(funcs) and offs[ci+1]<=addr: ci+=1
    va,n=funcs[ci]; off=addr-offs[ci]
    if off>=n: continue
    for k in range(nb-4,nb):
        if off+k<n: tool[ci].add(off+k)
    op=int(bs[0],16)
    is_rel=(op in(0xE8,0xE9) and nb==5) or (op==0x0F and nb==6)
    if not is_rel:
        # is the masked dword a relocation?
        r=(va-BASE+off+nb-4) in b13.relset
        extra['non-rel32 masked, dword relocated' if r else 'non-rel32 masked, dword NOT relocated (e.g. call [reg+disp32])']+=1
        if not r and len(ex)<5: ex.append((hex(va+off),' '.join(bs),text))
print(dict(extra)); print(ex)
# distinct bodies under tool rule
bod=set(); bod2=set()
for i,(va,n) in enumerate(funcs):
    b=bytearray(b13.zimg[va-BASE:va-BASE+n])
    for o in tool[i]: b[o]=0
    bod.add(bytes(b))
print('distinct normalised bodies >=32 under the committed tool masking rule:',len(bod),'of',len(funcs))
