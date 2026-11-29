import re, struct, collections
from lib import *
b13=Build(P13,'13'); b15=Build(P15,'15')
def secbytes(b,nm):
    va,vs,ro,rs=b.secs[nm]; return bytes(b.img[ro:ro+min(vs,rs)])
def ascii_strs(b,minlen,rule):
    out=collections.Counter()
    for nm in ('.rdata','.data'):
        data=secbytes(b,nm)
        if rule=='printable':
            for m in re.finditer(rb'[\x20-\x7e]{%d,}'%minlen,data): out[m.group()]+=1
        elif rule=='nulterm':
            for m in re.finditer(rb'[\x20-\x7e]{%d,}(?=\x00)'%minlen,data): out[m.group()]+=1
        elif rule=='wordlike':
            for m in re.finditer(rb'[\x20-\x7e]{%d,}'%minlen,data):
                s=m.group()
                if re.search(rb'[A-Za-z]{3,}',s): out[s]+=1
    return out
def wide_strs(b,minlen):
    out=collections.Counter()
    for nm in ('.rdata','.data'):
        data=secbytes(b,nm)
        for m in re.finditer(rb'(?:[\x20-\x7e]\x00){%d,}'%minlen,data): out[m.group().decode('utf-16le')]+=1
    return out
for rule in ('printable','nulterm','wordlike'):
    for ml in (4,5,6,8):
        a=ascii_strs(b13,ml,rule); c=ascii_strs(b15,ml,rule)
        add=sorted(set(c)-set(a)); rem=sorted(set(a)-set(c))
        print(rule,'min',ml,'distinct 2013',len(a),'2015',len(c),'added',len(add),'removed',len(rem))
a=ascii_strs(b13,4,'printable'); c=ascii_strs(b15,4,'printable')
print('ADDED (printable>=4):'); [print('   ',repr(x)) for x in sorted(set(c)-set(a))]
print('REMOVED:'); [print('   ',repr(x)) for x in sorted(set(a)-set(c))]
# multiplicity changes
mc=[(x,a[x],c[x]) for x in set(a)&set(c) if a[x]!=c[x]]
print('count changes for shared strings:',mc[:20])
for ml in (3,4,5):
    wa=wide_strs(b13,ml); wc=wide_strs(b15,ml)
    print('wide min',ml,'distinct',len(wa),len(wc),'added',sorted(set(wc)-set(wa)),'removed',sorted(set(wa)-set(wc)))
