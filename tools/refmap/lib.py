import sys, os, re, struct, subprocess, bisect, pickle, hashlib
# Repository root, taken from this file's location (tools/refmap/lib.py).
REPO=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# Work directory. Every script reads and writes its intermediate .pkl/.tsv/.out
# files relative to the current directory, so run from a directory outside the
# repository (see README.md).
S=os.getcwd()
# Saved stdout of tools/binary_diff.py (its 'CHANGED ...' lines).
BDIFF=os.environ.get('BINARY_DIFF_OUT') or os.path.join(S,'binary_diff_out.txt')
# The symbol-transplant table to measure. Set TRANSPLANT_TSV to test another version.
TP_TSV=os.environ.get('TRANSPLANT_TSV') or REPO+'/2015-10 11.6096/docs/symbol_transplant_11.6096.tsv'
sys.path.insert(0, REPO+'/tools')
from relnorm import load
BASE=0x400000
P13=REPO+'/2013-09 11.4186/acclient.exe'
P15=REPO+'/2015-10 11.6096/acclient.exe'
PREF={0x66,0x67,0xF2,0xF3,0x2E,0x36,0x3E,0x26,0x64,0x65,0xF0}

def markers(path):
    out=[]
    rx=re.compile(rb'^//----- \(([0-9A-Fa-f]{8})\) -')
    with open(path,'rb') as f:
        for line in f:
            m=rx.match(line)
            if m: out.append(int(m.group(1),16))
    return out

class Build:
    def __init__(self, path, tag):
        self.tag=tag
        self.img, self.secs, self.r2f, relset = load(path)
        self.relset=relset
        self.relocs=sorted(relset)   # RVAs
        va,vs,ro,rs=self.secs['.text']
        self.tlo=BASE+va; self.thi=BASE+va+vs
        # reloc-zeroed image (file-offset indexed), only valid for .text/.rdata/.data (rva==fo)
        z=bytearray(self.img)
        for r in self.relocs:
            f=self.r2f(r)
            if f is not None and f+4<=len(z): z[f:f+4]=b'\0\0\0\0'
        self.zimg=bytes(z)
    def sec_of(self, va):
        rva=va-BASE
        for nm,(sva,vs,ro,rs) in self.secs.items():
            if sva<=rva<sva+max(vs,rs): return nm
        return None
    def rd(self, va, n):
        """read n bytes at VA honoring section mapping; BSS reads as zero"""
        rva=va-BASE
        for nm,(sva,vs,ro,rs) in self.secs.items():
            if sva<=rva<sva+vs:
                off=rva-sva
                raw=self.img[ro+off:ro+min(off+n,rs)] if off<rs else b''
                return bytes(raw)+b'\0'*(n-len(raw))
        return None
    def u32(self, va): return struct.unpack('<I', self.rd(va,4))[0]
    def reloc_offs(self, va, n):
        lo=va-BASE
        i=bisect.bisect_left(self.relocs, lo-3); out=[]
        while i<len(self.relocs) and self.relocs[i]<lo+n:
            out.append(self.relocs[i]-lo); i+=1
        return out
    def rel32_masks(self, chunks, name):
        """chunks: list of (va,n). Batch objdump, each chunk phased at its start.
        returns dict (va,n)->sorted list of offsets o (start of rel32 dword) """
        PAD=b'\x90'*32
        buf=bytearray(); offs=[]
        for va,n in chunks:
            offs.append(len(buf)); buf+=self.zimg[va-BASE:va-BASE+n]; buf+=PAD
        tmp=os.path.join(S,'_od_%s_%s.bin'%(self.tag,name))
        open(tmp,'wb').write(buf)
        p=subprocess.Popen(['objdump','-D','-b','binary','-m','i386','-M','intel',tmp],stdout=subprocess.PIPE)
        res=[[] for _ in chunks]
        ci=0; nch=len(chunks)
        for line in p.stdout:
            if line[:1]!=b' ' : continue
            parts=line.split(b'\t')
            if len(parts)<3: continue
            try: addr=int(parts[0].strip()[:-1],16)
            except ValueError: continue
            bs=parts[1].split()
            nb=len(bs)
            if nb<5: continue
            k=0
            b0=int(bs[0],16)
            while k<nb and int(bs[k],16) in PREF: k+=1
            if k>=nb: continue
            op=int(bs[k],16)
            ro=None
            if op in (0xE8,0xE9) and nb==k+5: ro=k+1
            elif op==0x0F and k+1<nb and 0x80<=int(bs[k+1],16)<=0x8F and nb==k+6: ro=k+2
            if ro is None: continue
            # 16-bit operand prefix => rel16; skip
            if any(int(x,16)==0x66 for x in bs[:k]): continue
            while ci+1<nch and offs[ci+1]<=addr: ci+=1
            va,n=chunks[ci]
            o=addr-offs[ci]+ro
            if o+4<=n: res[ci].append(o)
        p.wait()
        os.remove(tmp)
        return {chunks[i]:res[i] for i in range(nch)}
    def norm(self, va, n, rel32):
        b=bytearray(self.zimg[va-BASE:va-BASE+n])
        for o in rel32: b[o:o+4]=b'\0\0\0\0'
        return bytes(b)

def load_pdb():
    return pickle.load(open(REPO+'/tools/pdb_symbols_11.4186.pkl','rb'))
