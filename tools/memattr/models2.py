"""Per-model in-memory size and D3DX mesh size, from DAT records, using the allocation rules read from the binary.
Outputs gmem.pkl: GfxObj id -> dict(heap, allocs, mesh_v, mesh_t, mesh_bytes); env.pkl: (env id, struct key) -> same."""
import struct, collections, pickle, sys, time
from datfile import Dat
from paths import PORTAL
from models import R, LEAF, PORT, ONE_POS, ONE_NEG, BOTH

def polys(r, n=None):
    """Returns (N, heap bytes, allocations, triangles, front keys, back keys). n given: fixed count (cell structs)."""
    if n is None: n = r.cu32()
    heap = 48 * n + 4; allocs = 1; tris = 0; front = set(); back = set()
    for _ in range(n):
        r.o += 2
        npts = r.u8(); stip = r.u8(); sides = r.u32(); r.o += 4
        vids = struct.unpack_from('<%dH' % npts, r.b, r.o); r.o += 2 * npts
        pos = neg = None
        if not stip & 4: pos = r.b[r.o:r.o + npts]; r.o += npts
        if sides == 2 and not stip & 8: neg = r.b[r.o:r.o + npts]; r.o += npts
        heap += 10 * npts + (npts if pos is not None else 0) + (npts if neg is not None else 0)
        allocs += 1 + (pos is not None) + (neg is not None)
        tris += (npts - 2) * (2 if sides in (1, 2) else 1)
        for k in range(npts): front.add((vids[k], pos[k] if pos is not None else 0))
        if sides == 1:
            for k in range(npts): back.add((vids[k], pos[k] if pos is not None else 0))
        elif sides == 2:
            for k in range(npts): back.add((vids[k], neg[k] if neg is not None else 0))
    return n, heap, allocs, tris, front, back

def bsp(r, kind, st, depth=0):
    t = r.u32()
    if t == LEAF:
        st['leaf'] += 1; r.o += 4
        if kind == 'P':
            r.o += 4 + 16; n = r.u32(); r.o += 2 * n; st['leafpolys'] += n
        return
    if t == PORT:
        st['port'] += 1; r.o += 16; bsp(r, kind, st, depth + 1); bsp(r, kind, st, depth + 1)
        if kind == 'D':
            r.o += 16; n = r.u32(); m = r.u32(); r.o += 2 * n + 4 * m; st['portpolys'] += n + m
        return
    st['node'] += 1; r.o += 16
    if t in ONE_POS or t in ONE_NEG: bsp(r, kind, st, depth + 1)
    elif t in BOTH: bsp(r, kind, st, depth + 1); bsp(r, kind, st, depth + 1)
    if kind == 'C': return
    r.o += 16
    if kind == 'P': return
    n = r.u32(); r.o += 2 * n
    if depth == 0: st['rootpolys'] = n

def vertices(r):
    vtype = r.u32(); nv = r.u32(); assert vtype == 1
    heap = 32 * (nv + 1); allocs = 1
    for _ in range(nv):
        r.o += 2; k = r.u16(); r.o += 24 + 8 * k
        if k: heap += 8 * k + 4; allocs += 1
    return nv, heap, allocs

def mesh_bytes(v, t, s): return 44 * v + 6 * t + 4 * t + 20 * s

def gfxobj(b):
    r = R(b); did = r.u32(); flags = r.u32(); S = r.cu32(); r.o += 4 * S
    nv, heap, allocs = vertices(r)
    heap += 184 + 4 * S; allocs += 2
    tris = 0; front = back = ()
    if flags & 1:
        n, h, a, _, _, _ = polys(r); heap += h; allocs += a
        st = collections.Counter(); bsp(r, 'P', st)
        heap += 4 + 56 * st['node'] + 64 * st['leaf'] + 4 * st['leafpolys']; allocs += st['node'] + 2 * st['leaf']
    r.o += 12
    if flags & 2:
        n, h, a, tris, front, back = polys(r); heap += h; allocs += a
        st = collections.Counter(); bsp(r, 'D', st)
        heap += 4 + 56 * (1 + st['port']) + 4 * (st.get('rootpolys', 0) + st['portpolys']); allocs += 2 + 2 * st['port']
    if flags & 8: r.o += 4
    assert r.o == len(b)
    mv = len(front) + len(back)
    heap += 36 + S; allocs += 1
    return dict(heap=heap, allocs=allocs, mesh_v=mv, mesh_t=tris, mesh=mesh_bytes(mv, tris, S) if tris else 0, disk=len(b))

def environment(b):
    r = R(b); did = r.u32(); out = {}
    for _ in range(r.u32()):
        key = r.u32()
        npoly, nphys, nport = r.u32(), r.u32(), r.u32()
        nv, heap, allocs = vertices(r)
        n, h, a, tris, front, back = polys(r, npoly); heap += h; allocs += a
        r.o += 2 * nport; r.o = (r.o + 3) & ~3; heap += 4 * nport
        st = collections.Counter(); bsp(r, 'C', st); heap += 4 + 40 * st['node'] + 8 * st['leaf']
        n2, h, a, _, _, _ = polys(r, nphys); heap += h; allocs += a
        st2 = collections.Counter(); bsp(r, 'P', st2); heap += 4 + 56 * st2['node'] + 64 * st2['leaf'] + 4 * st2['leafpolys']
        if r.u32():
            st3 = collections.Counter(); bsp(r, 'D', st3); heap += 4 + 56 * (st3['node'] + st3['port']) + 12 * st3['leaf']
        r.o = (r.o + 3) & ~3
        out[key] = dict(heap=heap + 88, nv=nv, mesh_v=len(front) + len(back), mesh_t=tris)
    return out, len(b) - r.o

if __name__ == '__main__':
    sys.setrecursionlimit(20000)
    d = Dat(PORTAL); e = d.walk()
    GM = {}
    for did in (k for k in e if k >> 24 == 1): GM[did] = gfxobj(d.get(did))
    tot = collections.Counter()
    for g in GM.values():
        for k in ('heap', 'allocs', 'mesh', 'disk', 'mesh_v', 'mesh_t'): tot[k] += g[k]
    print('GfxObj: %d models | disk %.1f MB | heap %.1f MB in %d allocations | one mesh copy %.1f MB (%d verts, %d tris)' % (len(GM), tot['disk'] / 2**20, tot['heap'] / 2**20, tot['allocs'], tot['mesh'] / 2**20, tot['mesh_v'], tot['mesh_t']))
    pickle.dump(GM, open('gmem.pkl', 'wb'))
    ENV = {}; left = collections.Counter(); bad = 0
    for did in (k for k in e if k >> 24 == 0x0D):
        try: cells, l = environment(d.get(did))
        except Exception as ex: bad += 1; continue
        left[l] += 1
        for k, v in cells.items(): ENV[(did & 0xFFFF, k)] = v
    print('Environment: %d files, failed %d, bytes left %s | cell structs %d | heap %.1f MB' % (sum(left.values()), bad, dict(left), len(ENV), sum(v['heap'] for v in ENV.values()) / 2**20))
    pickle.dump(ENV, open('env.pkl', 'wb'))
