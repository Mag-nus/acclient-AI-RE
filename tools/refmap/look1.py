import pickle, collections
from lib import *
d=pickle.load(open('step1b.pkl','rb'))
pdb=load_pdb()
byva=collections.defaultdict(list)
for va,ln,nm,mi in pdb['procs']: byva[va].append((ln,nm,mi))
tool=set()
for l in open(BDIFF):
    if l.startswith('CHANGED'):
        tool.add(int(l.split()[1],16))
print('tool changed',len(tool))
only13=d['only13']; only15=d['only15']
c=collections.Counter()
rows=[]
for va,n in only13:
    p=byva.get(va,[])
    ln=max([x[0] for x in p],default=None)
    nm='|'.join(sorted(set(x[1] for x in p)))
    cat='nopdb' if not p else ('tool46' if va in tool else ('small' if ln<32 else 'big'))
    c[cat]+=1
    rows.append((va,n,ln,cat,nm))
print(c)
print('tool46 not in only13:',[hex(x) for x in sorted(tool-set(v for v,_ in only13))])
for r in rows:
    if r[3] in('big','nopdb'): print('%08X %5d %s %s %s'%(r[0],r[1],r[2],r[3],r[4][:90]))
sm=[r for r in rows if r[3]=='small']
print(collections.Counter((r[1],r[2],r[4][:12]) for r in sm).most_common(20))
print('imb:')
for a,cc in d['imb']:
    print(len(a),len(cc),a[0][1],[hex(x[0]) for x in a[:4]],[hex(x[0]) for x in cc[:4]], '|'.join(sorted(set(x[1] for x in byva.get(a[0][0],[])))) [:60])
