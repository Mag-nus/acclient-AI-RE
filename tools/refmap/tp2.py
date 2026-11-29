import pickle, collections, bisect, struct, re, random
from lib import *
d=pickle.load(open('step5.pkl','rb')); t=pickle.load(open('tp.pkl','rb'))
out=t['out']; rev=t['rev']; pairs=t['pairs']
sg13={k[0]:v[0] for k,v in d['s13'].items()}; sg15={k[0]:v[0] for k,v in d['s15'].items()}
n13={k[0]:k[1] for k in d['s13']}; n15={k[0]:k[1] for k in d['s15']}
E15_0=d['E15_0']; E13_0=d['E13_0']
pdb=load_pdb(); nm=collections.defaultdict(set); plen={}
for va,ln,name,mi in pdb['procs']: nm[va].add(name); plen[va]=max(plen.get(va,0),ln)
pubs=collections.defaultdict(set)
for k,v in pdb['pubs'].items(): pubs[v].add(k)
def norm(s): return re.sub(r'[^a-z0-9$]','',s.lower().replace('`','').replace("'",''))
rows=[l.rstrip('\r\n').split('\t') for l in open(TP_TSV,encoding='utf-8',errors='replace')][1:]
print('rows not chunk starts:',[r[:5] for r in rows if int(r[0],16) not in sg15])
# unmapped breakdown
c=collections.Counter(); cnt13=collections.Counter(sg13.values()); cnt15=collections.Counter(sg15.values())
improv=[]
for (va15,va13,name,conf,mine,res),r in zip(out,rows):
    if conf!='unmapped': continue
    if mine is None: c['no 2013 counterpart (new or not a chunk)']+=1; continue
    same=sg13[mine]==sg15.get(va15)
    named=bool(nm.get(mine)); pub=bool(pubs.get(mine))
    uniq=cnt13[sg13[mine]]==1
    key=('body-identical' if same else 'CHANGED-body')+(' / PDB proc name' if named else (' / public symbol only' if pub else ' / no symbol'))+(' / unique body' if (same and uniq) else '')
    c[key]+=1
    if named: improv.append((va15,mine,sorted(nm[mine])[0],'unmapped->named',same))
for k,v in sorted(c.items()): print('   unmapped:',v,k)
# rows wrong -> improvable
fix=[]
for (va15,va13,name,conf,mine,res) in out:
    if conf in('verified','predicted','exact') and res!='ok':
        fix.append((va15,va13,name,conf,mine,';'.join(sorted(nm.get(mine,[])))[:80] if mine else 'NEW-IN-2015',res))
print('rows to fix',len(fix),collections.Counter((f[3],f[6]) for f in fix))
with open('transplant_improvable_rows.tsv','w') as f:
    f.write('va_11.6096\ttable_va_11.4186\ttable_name\tconfidence\tcorrect_va_11.4186\tcorrect_pdb_names\tproblem\n')
    for x in fix: f.write('0x%08X\t%s\t%s\t%s\t%s\t%s\t%s\n'%(x[0],('0x%08X'%x[1]) if x[1] else '',x[2],x[3],('0x%08X'%x[4]) if x[4] else '',x[5],x[6]))
    for va15,mine,n,why,same in improv: f.write('0x%08X\t\t\tunmapped\t0x%08X\t%s\t%s\n'%(va15,mine,';'.join(sorted(nm[mine]))[:80],'unmapped: has named 2013 counterpart'+('' if same else ' (body changed)')))
print('written',len(fix)+len(improv))
# specific rows
for a in (0x59A040,0x4986F0,0x5D1460,0x5B7F80,0x5B7FD0,0x54E460,0x56C570,0x56E3B0):
    rr=[x for x in out if x[0]==a]
    print(hex(a),[(hex(x[1]) if x[1] else None,x[2][:50],x[3],hex(x[4]) if x[4] else None,x[5]) for x in rr],'| my 2013 names:',sorted(nm.get(rev.get(a),[]))[:3], '| is HR15 entry:',a in E15_0)
# the 46: correct rows?
tool={}
for l in open(BDIFF):
    if l.startswith('CHANGED'): q=l.split(None,3); tool[int(q[1],16)]=q[3].strip()
byva15={x[0]:x for x in out}
okc=collections.Counter(); det=[]
procs=sorted(set((va,ln,n) for va,ln,n,mi in pdb['procs'])); 
for va13,name in sorted(tool.items()):
    # chunk start for va13 (Emote::UnPack split)
    v15=pairs.get(va13)
    row=byva15.get(v15)
    if row is None: st='no-row(2015 addr %s not an entry)'%(hex(v15) if v15 else None)
    elif row[3]=='unmapped': st='unmapped'
    elif row[1]==va13: st='correct('+row[3]+')'
    else: st='WRONG('+row[3]+' says %s %s)'%(hex(row[1]),row[2][:30])
    okc[st.split('(')[0]]+=1; det.append((hex(va13),hex(v15) if v15 else None,name[:40],st))
print('46 changed:',dict(okc)); 
for x in det:
    if not x[3].startswith('correct'): print('   ',x)
# 226 dropped: 2013 PDB procs whose 2015 counterpart is not a HR15 entry
drop=[(va,pairs[va]) for va in nm if va in pairs and pairs[va] not in E15_0]
ub=[x for x in drop if cnt13[sg13[x[0]]]==1 and cnt15[sg15[x[1]]]==1]
print('PDB proc VAs whose 2015 counterpart is not a Hex-Rays entry:',len(drop),'bytes(pdb len)',sum(plen[v] for v,_ in drop),' of which unique-body chunk:',len(ub),sum(plen[v] for v,_ in ub))
u=pickle.load(open('uniq.pkl','rb'))['res']
ex=[(va,n,r[0][0]) for (va,n),r in u.items() if r[0] is not None and len(r[0])==1 and r[0][0] not in E15_0]
print('PDB (va,len) procs (len>=8) with exactly one strict site in 2015 that is not a HR15 entry:',len(ex),'bytes',sum(n for _,n,_ in ex),' len>=32:',sum(1 for _,n,_ in ex if n>=32), ' distinct va',len({v for v,_,_ in ex}))
print('   e.g.',[(hex(v),sorted(nm[v])[0][:40]) for v,n,_ in sorted(ex,key=lambda x:-x[1])[:6]])
