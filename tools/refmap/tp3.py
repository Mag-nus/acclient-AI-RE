import pickle, collections, bisect, struct, re, random, hashlib
from lib import *
b13=Build(P13,'13'); b15=Build(P15,'15')
d=pickle.load(open('step5.pkl','rb')); t=pickle.load(open('tp.pkl','rb'))
out=t['out']; rev=t['rev']; pairs=t['pairs']
sg13={k[0]:v[0] for k,v in d['s13'].items()}; sg15={k[0]:v[0] for k,v in d['s15'].items()}
n13={k[0]:k[1] for k in d['s13']}; n15={k[0]:k[1] for k in d['s15']}
E15_0=d['E15_0']
pdb=load_pdb(); nm=collections.defaultdict(set); byname=collections.defaultdict(set)
def norm(s): return re.sub(r'[^a-z0-9$]','',s.lower().replace('`','').replace("'",''))
for va,ln,name,mi in pdb['procs']: nm[va].add(name); byname[norm(name)].add(va)
rows=[l.rstrip('\r\n').split('\t') for l in open(TP_TSV,encoding='utf-8',errors='replace')][1:]
u=pickle.load(open('uniq.pkl','rb')); res=u['res']; masks=u['masks']
for which,lab in ((0,'strict'),(1,'lenient')):
    ex=[(va,n,r[which][0]) for (va,n),r in res.items() if n>=32 and r[which] is not None and len(r[which])==1 and r[which][0] not in E15_0]
    print(lab,'unique-site procs >=32B landing on a non-entry:',len(ex),'bytes',sum(n for _,n,_ in ex),'| landing on an entry:',sum(1 for (va,n),r in res.items() if n>=32 and r[which] is not None and len(r[which])==1 and r[which][0] in E15_0))
# do any of those have a row anyway (i.e. inside another row's function)?
# ambiguous rows
amb=[r for r in rows if len(r)>6 and r[6].strip()]
print('rows with alt_names:',len(amb),collections.Counter(r[4] for r in amb),'candidates col hist',collections.Counter(r[5] for r in rows).most_common(6))
st=collections.Counter(); ex_=[]
for r in amb:
    va15=int(r[0],16); va13=int(r[1],16); alts=[x for x in re.split(r'\s*[;|]\s*',r[6]) if x]
    for a in alts:
        vas=byname.get(norm(a),set())
        if va13 in vas: st['alt name is at the SAME 2013 VA (true COMDAT alias)']+=1
        elif not vas: st['alt name not found in PDB procs']+=1; ex_.append((r[0],r[2][:40],a[:40]))
        else:
            same=any(sg13.get(v)==sg13.get(va13) and n13.get(v)==n13.get(va13) for v in vas)
            st['alt at different VA, identical normalised body' if same else 'alt at different VA, different body']+=1
            if not same and len(ex_)<6: ex_.append((r[0],r[1],r[2][:40],a[:40],[hex(v) for v in sorted(vas)][:3]))
    mine=rev.get(va15)
    st['ROW correct per my map' if mine==va13 else 'ROW wrong per my map']+=1
print(dict(st)); print(ex_[:8])
print(amb[0]); print(amb[1])
