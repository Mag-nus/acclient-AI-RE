# for a 2013 chunk, find best matching location in 2015 by anchor runs; report mismatch count
import sys,pickle
from lib import *
b13=Build(P13,'13'); b15=Build(P15,'15')
def runs(b,va,n,m):
    mask=set()
    for o in b.reloc_offs(va,n):
        for k in range(4):
            if 0<=o+k<n: mask.add(o+k)
    for o in m:
        for k in range(4): mask.add(o+k)
    out=[];s=None
    for i in range(n+1):
        keep=i<n and i not in mask
        if keep:
            if s is None: s=i
        else:
            if s is not None: out.append((s,i-s)); s=None
    return mask,out
def find(bA,bB,va,n,topk=3):
    m=bA.rel32_masks([(va,n)],'f%d'%os.getpid())[(va,n)]
    mask,rs=runs(bA,va,n,m)
    rs.sort(key=lambda x:-x[1])
    cands={}
    hay=bB.zimg; lo=bB.tlo-BASE; hi=bB.thi-BASE
    for s,l in rs[:6]:
        if l<4: break
        anc=bA.zimg[va-BASE+s:va-BASE+s+l]
        pos=lo;cnt=0
        while cnt<200:
            j=hay.find(anc,pos,hi)
            if j<0: break
            cnt+=1
            c=j-s
            if c not in cands:
                A=bA.zimg[va-BASE:va-BASE+n]; B=hay[c:c+n]
                mm=sum(1 for i in range(n) if i not in mask and A[i]!=B[i])
                relA=bA.reloc_offs(va,n); relB=bB.reloc_offs(c+BASE,n)
                cands[c]=(mm, relA==relB)
            pos=j+1
    return sorted((v[0],not v[1],c+BASE) for c,v in cands.items())[:topk]
if __name__=='__main__':
    d=pickle.load(open('rows13.pkl','rb'))
    for va,n,cat,o in d:
        if cat in ('big','nopdb') or (cat=='small' and not (n==16 and o[1]==11)):
            r=find(b13,b15,va,n)
            print('%08X %4d %-6s %-55s'%(va,n,cat,(o[2] if o else '')[:55]),[(a,bb,hex(c)) for a,bb,c in r])
