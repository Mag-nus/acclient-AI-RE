import pickle, collections, bisect, struct, re, random
from lib import *
b13=Build(P13,'13'); b15=Build(P15,'15')
d=pickle.load(open('step5.pkl','rb')); p=pickle.load(open('prop4.pkl','rb'))
pairs=dict(p['pairs']); 
extra={0x412AF0:0x412E50,0x4A02F0:0x4A05B0,0x5636A0:0x564440,0x56B420:0x56C160,0x56C920:0x56D670,0x596400:0x597300,0x5964A0:0x5973A0,0x596620:0x597520,0x5CDA00:0x5CE970,0x5CE0E0:0x5CF060,0x5CE976:0x5CF906,
       0x4646B0:0x4647E0,0x48C7F0:0x48CAD0,0x4F2A00:0x4F3660,0x58E4C0:0x58F2F0,0x58F090:0x58FEC0,0x58F0B0:0x58FEE0,0x5D2090:0x5D3090}
sg13={k[0]:v[0] for k,v in d['s13'].items()}; sg15={k[0]:v[0] for k,v in d['s15'].items()}
n13={k[0]:k[1] for k in d['s13']}; n15={k[0]:k[1] for k in d['s15']}
for a,b in extra.items():
    assert a not in pairs and b not in p['rev'], (hex(a),hex(b))
    pairs[a]=b
rev={v:k for k,v in pairs.items()}
print('map size',len(pairs),'2015 chunks',len(sg15),'unmapped 2015 chunks',[hex(c) for c in sg15 if c not in rev])
pdb=load_pdb(); nm=collections.defaultdict(set)
for va,ln,name,mi in pdb['procs']: nm[va].add(name)
inv=collections.defaultdict(set)
for k,v in pdb['pubs'].items(): inv[v].add(k)
def norm(s): return re.sub(r'[^a-z0-9$]','',s.lower().replace('`','').replace("'",''))
rows=[l.rstrip('\r\n').split('\t') for l in open(TP_TSV,encoding='utf-8',errors='replace')][1:]
print('rows',len(rows),collections.Counter(r[4] for r in rows))
E15_0=d['E15_0']
print('rows whose va15 is a HR15 entry:',sum(1 for r in rows if int(r[0],16) in E15_0),' rows that are chunk starts in my map:',sum(1 for r in rows if int(r[0],16) in sg15))
out=[]
stat=collections.defaultdict(collections.Counter)
for r in rows:
    va15=int(r[0],16); va13=int(r[1],16) if r[1] else None; name=r[2]; conf=r[4] or 'unmapped'
    mine=rev.get(va15)
    isE=name.startswith('$E')
    cls=conf+('/$E' if isE else '/named') if conf!='unmapped' else 'unmapped'
    if conf=='unmapped':
        if mine is None: res='truly-new'
        else:
            names=nm.get(mine,set())
            res='has-2013-counterpart-named' if names else 'has-2013-counterpart-unsymbolled'
    else:
        if mine is None: res='ERR-no-counterpart(new fn)'
        elif mine==va13: res='ok'
        else:
            same_sig = sg13.get(va13)==sg13.get(mine) if va13 in sg13 else None
            tn=norm(name); mnames={norm(x) for x in nm.get(mine,set())}
            if tn in mnames and not isE: res='va-wrong-but-name-alias'
            elif same_sig: res='ERR-wrong-instance(same body)'
            elif same_sig is None: res='ERR-va13-not-a-chunk-start'
            else: res='ERR-wrong-function(different body)'
    stat[cls][res]+=1
    out.append((va15,va13,name,conf,mine,res))
for cls in sorted(stat):
    tot=sum(stat[cls].values()); print(cls,tot,dict(stat[cls]))
pickle.dump(dict(out=out,rev=rev,pairs=pairs),open('tp.pkl','wb'))
