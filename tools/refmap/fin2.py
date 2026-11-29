import pickle, collections, bisect, struct, re
from lib import *
b13=Build(P13,'13'); b15=Build(P15,'15')
d=pickle.load(open('step5.pkl','rb')); t=pickle.load(open('tp.pkl','rb'))
pairs=t['pairs']; rev=t['rev']
n13={k[0]:k[1] for k in d['s13']}; n15={k[0]:k[1] for k in d['s15']}
sg13={k[0]:v[0] for k,v in d['s13'].items()}; sg15={k[0]:v[0] for k,v in d['s15'].items()}
pdb=load_pdb(); nm=collections.defaultdict(set); plen={}
for va,ln,name,mi in pdb['procs']: nm[va].add(name); plen[va]=max(plen.get(va,0),ln)
pubs=collections.defaultdict(set)
for k,v in pdb['pubs'].items(): pubs[v].add(k)
tool={}
for l in open(BDIFF):
    if l.startswith('CHANGED'): q=l.split(None,3); tool[int(q[1],16)]=(int(q[2]),q[3].strip())
def code_len(b,va,n):
    x=b.rd(va,n); e=n
    while e>0 and x[e-1] in (0x90,0xCC): e-=1
    return e
tot13=tot15=0; rowsout=[]
for va13,(ln,name) in sorted(tool.items()):
    # padded extent: sum of consecutive chunks until next 16-aligned original entry
    def ext(start,n,sg_only):
        return n[start]
    a=va13; c=pairs[a]; p13=n13[a]; p15=n15[c]
    if va13==0x5CE970: p13=6+n13[0x5CE976]; p15=6+n15[0x5CF906]; c=0x5CF900
    tot13+=p13; tot15+=p15
    rowsout.append((va13,c,name,ln,p13,p15,p15-p13))
print('46 changed: padded 2013',tot13,'2015',tot15,'delta',tot15-tot13)
new=[(0x466D20,'UIElement helper: looks up property 0x19 then 0x1B and applies a value via vtable +0x9C/+0xF8/+0xD4; only caller gmSpewBoxUI::Update (0x4D6B12), passed the new RGBA {1,1,0,1} at 0x81C5A0'),
     (0x5B7F80,'AllegianceHierarchy::Add validity helper (node!=0, not same id, not already member, m_total<=40000); only caller Add at 0x5B8038'),
     (0x5D4740,'PlayerModule HearPKDeaths getter: (options2_>>25)&1'),
     (0x5D4750,'PlayerModule HearPKDeaths setter: sets/clears options2_ bit 25'),
     (0x6A56F0,'S2C 0x317 string dispatcher; only caller ProcessNetBlobData 0x55D28E'),
     (0x6A5790,'S2C 0x318 string dispatcher; only caller ProcessNetBlobData 0x55D2AA'),
     (0x6F2BF0,'$E string-ID initializer for "ID_CharacterInfo_Enlightenment_Tiers" -> global 0x840220 (body identical to 299 existing initializers modulo relocations)'),
     (0x6F2E30,'$E string-ID initializer for "ENLIGHTENMENT" -> global 0x840268 (same)')]
with open('new_functions_2015.tsv','w') as f:
    f.write('va_2015\tpadded_bytes\tcode_bytes\tdescription\n'); s=0
    for va,desc in new:
        f.write('0x%08X\t%d\t%d\t%s\n'%(va,n15[va],code_len(b15,va,n15[va]),desc)); s+=n15[va]
print('8 new functions padded total',s)
with open('changed_46_sizes.tsv','w') as f:
    f.write('va_2013\tva_2015\tname\tpdb_len\tpadded_2013\tpadded_2015\tdelta\n')
    for r in rowsout: f.write('0x%08X\t0x%08X\t%s\t%d\t%d\t%d\t%d\n'%r)
print('growth: changed %d + new %d - padding 304 = %d ; .text vsize delta %d'%(tot15-tot13,s,tot15-tot13+s-304,b15.secs['.text'][1]-b13.secs['.text'][1]))
print('grew:',sum(1 for r in rowsout if r[6]>0),'same padded size:',sum(1 for r in rowsout if r[6]==0),'shrank:',sum(1 for r in rowsout if r[6]<0))
# improvable TSV (rewrite with pubs)
out=t['out']
cnt=collections.Counter()
with open('transplant_improvable_rows.tsv','w') as f:
    f.write('va_11.6096\ttable_va_11.4186\ttable_name\tconfidence\tcorrect_va_11.4186\tcorrect_pdb_proc_names\tpublic_symbols\tproblem\n')
    for (va15,va13,name,conf,mine,res) in out:
        if conf=='unmapped':
            if mine is None: continue
            same=sg13[mine]==sg15.get(va15)
            pn=';'.join(sorted(nm.get(mine,[])))[:120]; pb=';'.join(sorted(pubs.get(mine,[])))[:120]
            if not pn and not pb: continue
            prob='unmapped: 2013 counterpart has PDB proc name' if pn else 'unmapped: 2013 counterpart has public symbol only'
            if not same: prob+=' (body changed between builds)'
            cnt[prob]+=1
        else:
            if res=='ok': continue
            pn=';'.join(sorted(nm.get(mine,[])))[:120] if mine else ''; pb=';'.join(sorted(pubs.get(mine,[])))[:120] if mine else ''
            prob=res if mine else 'row names a function that is new in 11.6096'
            cnt[conf+': '+prob]+=1
        f.write('0x%08X\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n'%(va15,('0x%08X'%va13) if va13 else '',name,conf,('0x%08X'%mine) if mine else '',pn,pb,prob))
for k,v in sorted(cnt.items()): print(v,k)
print('total',sum(cnt.values()))
