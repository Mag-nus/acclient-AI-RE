"""Parse GfxObj (0x01), Setup (0x02) and GfxObjDegradeInfo (0x11) records; check exact consumption."""
import struct, collections, pickle, sys, time
from datfile import Dat
from paths import PORTAL

class R:
    def __init__(s, b): s.b = b; s.o = 0
    def u8(s): v = s.b[s.o]; s.o += 1; return v
    def u16(s): v = struct.unpack_from('<H', s.b, s.o)[0]; s.o += 2; return v
    def u32(s): v = struct.unpack_from('<I', s.b, s.o)[0]; s.o += 4; return v
    def cu32(s):
        b0 = s.u8()
        if not b0 & 0x80: return b0
        b1 = s.u8()
        if not b0 & 0x40: return ((b0 & 0x7F) << 8) | b1
        return ((((b0 & 0x3F) << 8) | b1) << 16) | s.u16()

LEAF, PORT = 0x4C454146, 0x504F5254
ONE_POS = (0x42506E6E, 0x4250496E); ONE_NEG = (0x4270494E, 0x42706E4E); BOTH = (0x4250494E, 0x42506E4E)

def bsp(r, kind, st):
    """kind: 'P' physics, 'D' drawing. st counts nodes, leaves, in-poly references."""
    t = r.u32()
    if t == LEAF:
        st['leaf'] += 1; r.o += 4
        if kind == 'P':
            r.o += 4 + 16; n = r.u32(); r.o += 2 * n; st['inpoly'] += n
        return
    if t == PORT:
        st['port'] += 1; r.o += 16; bsp(r, kind, st); bsp(r, kind, st)
        if kind == 'D':
            r.o += 16; n = r.u32(); m = r.u32(); r.o += 2 * n + 4 * m; st['inpoly'] += n; st['inportal'] += m
        return
    st['node'] += 1; r.o += 16
    if t in ONE_POS or t in ONE_NEG: bsp(r, kind, st)
    elif t in BOTH: bsp(r, kind, st); bsp(r, kind, st)
    else: st['tag %s' % struct.pack('>I', t).decode('latin1')] += 1     # no children (e.g. BPOL, BpIn)
    r.o += 16
    if kind == 'P': return
    n = r.u32(); r.o += 2 * n; st['inpoly'] += n

def polys(r):
    n = r.cu32(); pts = 0; uvidx = 0
    for _ in range(n):
        r.o += 2                                   # key
        npts = r.u8(); stip = r.u8(); sides = r.u32(); r.o += 4 + 2 * npts
        if not stip & 4: r.o += npts; uvidx += npts
        if sides == 2 and not stip & 8: r.o += npts; uvidx += npts
        pts += npts
    return n, pts, uvidx

def gfxobj(b):
    r = R(b); did = r.u32(); flags = r.u32()
    surfs = [r.u32() for _ in range(r.cu32())]
    vtype = r.u32(); nv = r.u32(); assert vtype == 1, vtype
    nuv = 0
    for _ in range(nv):
        r.o += 2; k = r.u16(); r.o += 24 + 8 * k; nuv += k
    g = dict(id=did, flags=flags, surfs=surfs, nv=nv, nuv=nuv, pp=(0, 0, 0), dp=(0, 0, 0), degrade=0)
    if flags & 1:
        g['pp'] = polys(r); st = collections.Counter(); bsp(r, 'P', st); g['pbsp'] = dict(st)
    r.o += 12
    if flags & 2:
        g['dp'] = polys(r); st = collections.Counter(); bsp(r, 'D', st); g['dbsp'] = dict(st)
    if flags & 8: g['degrade'] = r.u32()
    g['left'] = len(b) - r.o
    return g

if __name__ == '__main__':
    sys.setrecursionlimit(20000)
    d = Dat(PORTAL); e = d.walk()
    t = time.time(); G = {}; bad = []; left = collections.Counter()
    for did in sorted(k for k in e if k >> 24 == 1):
        b = d.get(did)
        try: g = gfxobj(b)
        except Exception as ex: bad.append((hex(did), repr(ex)[:60])); continue
        g['size'] = len(b); left[g['left']] += 1; G[did] = g
    print('GfxObj parsed', len(G), 'failed', len(bad), bad[:3], '| bytes left over after parse:', dict(left), '%.0fs' % (time.time() - t))
    print(' flags', collections.Counter(g['flags'] for g in G.values()).most_common())
    S = {}; badS = 0
    for did in (k for k in e if k >> 24 == 2):
        b = d.get(did); i, fl, n = struct.unpack_from('<III', b, 0)
        if i != did or 12 + 4 * n > len(b): badS += 1; continue
        S[did] = (fl, struct.unpack_from('<%dI' % n, b, 12), len(b))
    print('Setup parsed', len(S), 'bad', badS, '| parts per setup', collections.Counter(min(len(v[1]), 40) for v in S.values()).most_common(8))
    DG = {}; badD = 0
    for did in (k for k in e if k >> 24 == 0x11):
        b = d.get(did); i, n = struct.unpack_from('<II', b, 0)
        if i != did or len(b) != 8 + 20 * n: badD += 1; continue
        DG[did] = [struct.unpack_from('<IIfff', b, 8 + 20 * k) for k in range(n)]
    print('DegradeInfo parsed', len(DG), 'bad', badD, '| levels', collections.Counter(len(v) for v in DG.values()).most_common(6))
    pickle.dump((G, S, DG), open('models.pkl', 'wb'))
    tot = collections.Counter()
    for g in G.values():
        tot['verts'] += g['nv']; tot['uvs'] += g['nuv']; tot['draw polys'] += g['dp'][0]; tot['draw pts'] += g['dp'][1]
        tot['phys polys'] += g['pp'][0]; tot['surfs'] += len(g['surfs'])
        for k, v in g.get('pbsp', {}).items(): tot['pbsp ' + k] += v
        for k, v in g.get('dbsp', {}).items(): tot['dbsp ' + k] += v
    print(dict(tot))
    print('missing refs: surfaces not in dat', sum(1 for g in G.values() for s in g['surfs'] if s not in e), '| setup parts not in dat', sum(1 for v in S.values() for p in v[1] if p not in e),
          '| degrade tables missing', sum(1 for g in G.values() if g['degrade'] and g['degrade'] not in e))
