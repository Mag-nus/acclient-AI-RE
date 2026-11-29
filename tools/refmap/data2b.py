import pickle, collections, bisect, struct, sys
from lib import *
res=pickle.load(open('data1b.pkl','rb'))
def show(x,n=24): return x[:n].hex()
for sec in ('.rdata','.data'):
    r=res[sec]; bl=r['blocks']; A=r['A']; B=r['B']
    byA=sorted(bl); byB=sorted(bl,key=lambda x:x[1])
    nextB={}
    for k,(i,j,L) in enumerate(byB):
        nextB[(i,j,L)]=byB[k+1][1] if k+1<len(byB) else len(B)
    gaps=[]
    # leading gaps
    if byA[0][0]>0 or byB[0][1]>0: gaps.append(((0,byA[0][0]),(0,byB[0][1]),None))
    for k,(i,j,L) in enumerate(byA):
        na=byA[k+1][0] if k+1<len(byA) else len(A)
        ga=(i+L, na-(i+L)); gb=(j+L, nextB[(i,j,L)]-(j+L))
        if ga[1] or gb[1]: gaps.append((ga,gb,(i,j,L)))
    print('=====',sec,'blocks',len(bl),'gaps',len(gaps),'sumA',sum(g[0][1] for g in gaps),'sumB',sum(g[1][1] for g in gaps))
    nonmono=[(hex(r['baseA']+byA[k][0]),hex(r['baseB']+byA[k][1]),byA[k][2]) for k in range(1,len(byA)) if byA[k][1]<byA[k-1][1]]
    print('non-monotone starts:',nonmono)
    r['gaps']=gaps
    for ga,gb,blk in gaps:
        a=A[ga[0]:ga[0]+ga[1]]; bb=B[gb[0]:gb[0]+gb[1]]
        print('%08X %5d | %08X %5d | %s | %s'%(r['baseA']+ga[0],ga[1],r['baseB']+gb[0],gb[1],show(a,20),show(bb,20)))
pickle.dump(res,open('data2b.pkl','wb'))
