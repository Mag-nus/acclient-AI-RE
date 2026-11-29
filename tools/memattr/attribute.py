"""Evaluate the accounting model at time-sampled moments of the captured play sessions (one sample per STEP seconds)."""
import sys, json, collections, pickle, argparse
import model as m
STEP = 120.0
SETTINGS = [('Medium', 'Medium', 8), ('Low', 'Medium', 8), ('VeryLow', 'Medium', 8), ('High', 'Medium', 8), ('Medium', 'Low', 8), ('Medium', 'VeryLow', 8),
            ('Medium', 'High', 8), ('Medium', 'Medium', 3), ('Medium', 'Medium', 5), ('Medium', 'Medium', 25), ('High', 'High', 8), ('Low', 'Low', 5), ('VeryLow', 'VeryLow', 3)]
ENVS = sorted({m.ENV_E[s[1]] for s in SETTINGS})
_terr = {}
def terr(lb, r, land):
    k = (lb, r, land)
    if k not in _terr: _terr[k] = m.terrain(lb, r, land)
    return _terr[k]
def near3(a, b): return abs((a >> 8) - (b >> 8)) <= 1 and abs((a & 0xFF) - (b & 0xFF)) <= 1

def snapshot(objs, sigs, pl, plb, weight, fileno):
    dung = m.is_dungeon(plb)
    live = {}
    for g, o in objs.items():
        if o[1] and (o[1] == plb if dung else near3(o[1], plb)): live[g] = 'player' if o[4] & 8 else ('creature' if o[3] == 0x10 else 'world item')
    if pl in objs: live[pl] = 'player'
    for _ in range(3):
        for g, o in objs.items():
            if g in live or o[1]: continue
            owner = o[2] or o[6] or o[5]
            if owner in live or owner == pl: live[g] = 'held' if (o[2] or o[6]) else 'contained'
    per = {}; parts = set(); shared = set(); kinds = collections.Counter()
    for ee in ENVS:
        inst = cs = cd = pal = 0; ncustom = 0
        for g, kind in live.items():
            su, od = sigs[objs[g][0]]
            if not su: continue
            a = m.dyn_object(su, od, ee, kind != 'contained')
            inst += a[0]; cs += a[1]; pal += a[3]; ncustom += a[6]
            if kind != 'contained': cd += a[2]
            if ee == 1: kinds[kind] += a[1]
            if ee == ENVS[0]: parts.update(a[4]); shared |= a[5]
        per[ee] = (inst + pal, cs, cd, ncustom)
    st = m.static(plb)
    heap, mesh, mallocs, nmod, closure = m.models_bytes(parts | st['parts'])
    tex = shared | st['tex'] | m.gfx_textures(closure)
    sh = {ee: m.shared_bytes(tex, ee) for ee in ENVS}
    res = {}
    for land, env, rad in SETTINGS:
        ee = m.ENV_E[env]
        if dung:
            t0 = terr(0xA9B4, 8, land); t = dict(merged=0, merged_dev=0, sources=t0['sources'], fixed=t0['fixed'], grid=0, n_near=0, n_far=0)
        else: t = terr(plb, rad, land)
        comp = dict(terrain=t['merged'], terrain_src=t['sources'] + t['fixed'], grid=t['grid'], static=st['inst'] + st['cells'] + st['env'], models=heap + mesh,
                    shared_tex=sh[ee][0], dyn_inst=per[ee][0], custom_tex=per[ee][1])
        dev = dict(terrain=t['merged_dev'], shared_tex=sh[ee][1], custom_tex=per[ee][2], mesh=mesh)
        res[(land, env, rad)] = (comp, dev)
    return dict(lb=plb, dung=dung, w=weight, file=fileno, n=dict(collections.Counter(live.values())), kinds=kinds, nmod=nmod, ntex=len(tex), ncustom=per[1][3], near=t['n_near'], far=t['n_far'], res=res)


def run(events):
    rows = []; nfiles = 0
    for fileno, line in enumerate(open(events)):
        r = json.loads(line)
        if not r['ev'] or not r['player'] or 't_first' not in r['n']: continue
        sigs = [json.loads(s) for s in r['sigs']]
        pl = r['player']; objs = {}; plb = None; nxt = None; nfiles += 1
        for e in r['ev'] + [(r['n']['t_last'], 'END', 0)]:
            t = e[0]
            if nxt is None: nxt = t + STEP
            if t >= nxt:
                k = int((t - nxt) // STEP) + 1
                if plb is not None and plb in m.LB: rows.append(snapshot(objs, sigs, pl, plb, k, fileno))
                nxt += k * STEP
            k = e[1]; g = e[2]
            if k in 'CU':
                objs[g] = [e[3], e[4], e[5], e[6], e[7], e[10], e[11]]      # appearance, landblock, parent, item type, flags, container, wielder
                if g == pl and e[4]: plb = e[4]
            elif k == 'M':
                if g in objs: objs[g][1] = e[3]
                if g == pl: plb = e[3]
            elif k == 'D': objs.pop(g, None)
            elif k == 'A':
                if g in objs:
                    sigs.append([sigs[objs[g][0]][0], sigs[e[3]][1]]); objs[g][0] = len(sigs) - 1
    return rows, nfiles

MB = 2**20
def wq(pairs, p):
    pairs = sorted(pairs); tot = sum(w for _, w in pairs); acc = 0
    for v, w in pairs:
        acc += w
        if acc >= p * tot: return v
    return pairs[-1][0]
def mean(pairs): return sum(a * b for a, b in pairs) / sum(b for a, b in pairs)

def report(rows, nfiles):
    out = [r for r in rows if not r['dung']]; dun = [r for r in rows if r['dung']]
    W = lambda sel: sum(r['w'] for r in sel)
    print('sessions %d, %.0f hours sampled every %d s: outdoors %.0f%%, dungeon landblocks %.0f%%' % (nfiles, W(rows) * STEP / 3600, STEP, 100 * W(out) / W(rows), 100 * W(dun) / W(rows)))
    key = SETTINGS[0]
    for name, sel in (('OUTDOORS', out), ('DUNGEON', dun)):
        print('=====', name)
        for k in ('player', 'creature', 'world item', 'held', 'contained'):
            v = [(r['n'].get(k, 0), r['w']) for r in sel]; print('   objects held, %-11s p50 %4d  p90 %4d' % (k, wq(v, .5), wq(v, .9)))
        for lab, f in (('recoloured surfaces', 'ncustom'), ('models', 'nmod'), ('shared textures', 'ntex'), ('terrain textures, near', 'near'), ('terrain textures, far', 'far')):
            v = [(r[f], r['w']) for r in sel]; print('   %-24s p50 %5d  p90 %5d' % (lab, wq(v, .5), wq(v, .9)))
        tk = collections.Counter()
        for r in sel:
            for k, v in r['kinds'].items(): tk[k] += v * r['w']
        print('   recoloured texture bytes by owner:', {k: '%.0f%%' % (100 * v / max(1, sum(tk.values()))) for k, v in tk.most_common()})
        print('   default settings (landscape Medium, environment Medium, radius 8), system memory MB:   p10 / p50 / p90 / mean')
        for c in sel[0]['res'][key][0]:
            v = [(r['res'][key][0][c] / MB, r['w']) for r in sel]; print('      %-14s %7.1f %7.1f %7.1f %7.1f' % (c, wq(v, .1), wq(v, .5), wq(v, .9), mean(v)))
        tot = [(sum(r['res'][key][0].values()) / MB, r['w']) for r in sel]; dev = [(sum(r['res'][key][1].values()) / MB, r['w']) for r in sel]
        print('      %-14s %7.1f %7.1f %7.1f %7.1f' % ('TOTAL', wq(tot, .1), wq(tot, .5), wq(tot, .9), mean(tot)))
        print('      %-14s %7.1f %7.1f %7.1f %7.1f' % ('device copies', wq(dev, .1), wq(dev, .5), wq(dev, .9), mean(dev)))
        print('   by setting (landscape, environment, radius): system p50 / p90 | device copies p50 / p90')
        for key2 in sel[0]['res']:
            tot = [(sum(r['res'][key2][0].values()) / MB, r['w']) for r in sel]; dev = [(sum(r['res'][key2][1].values()) / MB, r['w']) for r in sel]
            print('      %-8s %-8s r=%2d : %6.1f %6.1f | %6.1f %6.1f' % (key2 + (wq(tot, .5), wq(tot, .9), wq(dev, .5), wq(dev, .9))))

def places():
    for name, lb in (('Holtburg (A9B4)', 0xA9B4), ('C6A9', 0xC6A9), ('7D64', 0x7D64), ('F75C', 0xF75C), ('open land (8080)', 0x8080)):
        print('==', name)
        for land in ('High', 'Medium', 'Low', 'VeryLow'):
            row = []
            for r in (3, 8, 25):
                t = m.terrain(lb, r, land); row.append('r=%d: %d near + %d far = %.1f MB' % (r, t['n_near'], t['n_far'], t['merged'] / MB))
            print('   terrain, landscape %-8s %s' % (land, ' | '.join(row)))
        t = m.terrain(lb, 8, 'Medium'); print('   terrain sources %.1f MB, fixed buffers %.1f MB, grid and landblock info %.1f MB' % (t['sources'] / MB, t['fixed'] / MB, t['grid'] / MB))
        s = m.static(lb); heap, mesh, allocs, ng, g = m.models_bytes(s['parts']); tex = s['tex'] | m.gfx_textures(g)
        print('   static content: %s' % dict(s['n']))
        print('   static content: instances %.2f MB, cells %.2f MB, cell structures %.2f MB, %d models %.1f MB + mesh %.1f MB per copy (%d allocations)' % (s['inst'] / MB, s['cells'] / MB, s['env'] / MB, ng, heap / MB, mesh / MB, allocs))
        for env in ('High', 'Medium', 'Low'):
            a, b = m.shared_bytes(tex, m.ENV_E[env]); a0, _ = m.shared_bytes(tex, m.ENV_E[env], 0)
            print('   static shared textures, environment %-6s: %d textures, %.1f MB (%.1f MB if the non-palettised ones load unshifted)' % (env, len(tex), a / MB, a0 / MB))
    b, n = m.temp_buffer_bound(); print('temp-buffer upper bound: %.1f MB over %d distinct palettised image sizes' % (b / MB, n))

if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('events', nargs='?', help='output of capture_objects.py'); ap.add_argument('--places', action='store_true', help='print the per-location table only')
    a = ap.parse_args()
    if a.places or not a.events: places()
    if a.events:
        rows, nfiles = run(a.events); pickle.dump(rows, open('attribution_rows.pkl', 'wb')); report(rows, nfiles)
