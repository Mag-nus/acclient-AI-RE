"""Static accounting of client memory for a scene, from DAT contents and allocation rules read from the binary.
All figures are requested bytes (no heap overhead) unless stated. 'sys' = system memory; 'dev' = Direct3D device copies."""
import pickle, collections, math, os
import objcost as oc
from terrain import grid_codes, LB, side_cells
D = os.getcwd()                     # tables written by the parsing steps
_, INFO, CELL = pickle.load(open(D + '/cells.pkl', 'rb'))
REG, SCENES = pickle.load(open(D + '/region.pkl', 'rb'))
GM = pickle.load(open(D + '/gmem.pkl', 'rb')); ENV = pickle.load(open(D + '/env.pkl', 'rb'))
STABS = pickle.load(open(D + '/stabs.pkl', 'rb')); SCN = pickle.load(open(D + '/scenery.pkl', 'rb'))
CELLS_BY_LB = collections.defaultdict(list)
for _c in CELL: CELLS_BY_LB[_c >> 16].append(_c)

LAND_SH = {'VeryHigh': 0, 'High': 0, 'Medium': 1, 'Low': 2, 'VeryLow': 4}
ENV_E = {'VeryHigh': 0, 'High': 0, 'Medium': 1, 'Low': 2, 'VeryLow': 3}
OBJ = 136 + 304
def TEXO(n): return 176 + 328 * n
DXT = {827611204: 8, 861165636: 16, 894720068: 16}
AG = 4.0 / 3                                   # device copies of non-DXT textures: autogen mip chain (if the card has it)
BASE = REG['base_tex_size']

def dims(W, H, s):
    w, h = W >> s, H >> s
    if s:
        if w < 8: w = min(8, W)
        if h < 8: h = min(8, H)
    return max(w, 1), max(h, 1)

def direct(im, s, rgb_bpp=4):
    """(sys, dev) bytes of a non-palettised texture."""
    W, H, fmt = oc.TEX[im][:3]
    if fmt in (243, 244): return OBJ + W * H * (3 if fmt == 243 else 1), 0
    if fmt == 500: return 0, 0
    w, h = dims(W, H, s)
    if fmt in DXT:
        n = min(4, 1 + int(math.log2(max(w, h)))); b = sum(max(1, -(-(w >> i) // 4)) * max(1, -(-(h >> i) // 4)) * DXT[fmt] for i in range(n))
        return OBJ + TEXO(n) + b, TEXO(n) + b
    b = w * h * {20: rgb_bpp, 23: rgb_bpp, 28: 1}.get(fmt, 4)
    return OBJ + TEXO(1) + b, TEXO(1) + b * AG

def combined(im, e):
    W, H = oc.TEX[im][:2]; w, h = dims(W, H, e)
    return OBJ + TEXO(1) + 4 * w * h, TEXO(1) + 4 * w * h * AG

def shared_bytes(pairs, e, s_direct=None):
    """pairs: set of (0x05 id, palette or 0). Returns (sys, dev, count)."""
    if s_direct is None: s_direct = e
    sysb = dev = 0
    sysb += (72 + 8192) * len({pal for _, pal in pairs if pal})          # the DAT palettes themselves
    for t5, pal in pairs:
        im = oc.image(t5)
        if not im: continue
        a, b = combined(im, e) if pal else direct(im, s_direct)
        sysb += a; dev += b
    return sysb, dev

def gfx_closure(gids):
    """Models actually loaded for a set of part models: each part loads every level of its degrade table."""
    out = set()
    for g in gids:
        out.add(g)
        gg = oc.G.get(g)
        if gg and gg['degrade']:
            for lvl in oc.DG.get(gg['degrade'], ()):
                if lvl[0]: out.add(lvl[0])
    return out

def gfx_textures(gids):
    out = set()
    for g in gids:
        gg = oc.G.get(g)
        if not gg: continue
        for sid in gg['surfs']:
            sf = oc.SF.get(sid)
            if sf and sf[1]:
                im = oc.image(sf[1])
                if im: out.add((sf[1], oc.TEX[im][4] if oc.TEX[im][2] in oc.INDEXED else 0))
    return out

def parts_of(mid):
    if mid >> 24 == 1: return [mid]
    s = oc.S.get(mid)
    return list(s[1]) if s else []

def instance_bytes(mid, parts, K=1, in_world=True):
    """One placed object, per the allocation sites: CPhysicsObj, shadow array, CPartArray, parts, private setup, cell side."""
    P = len(parts)
    b = 376 + 100 + 120 + 4 * P; allocs = 4
    for g in parts:
        gg = oc.G.get(g); d = len(oc.DG.get(gg['degrade'], ())) if gg and gg['degrade'] else 0
        b += 232 + 4 * max(1, d); allocs += 2
    if mid >> 24 == 1: b += 284; allocs += 4
    if in_world: b += K * (4 + 20 * P)
    return b, allocs

# ---------------------------------------------------------------- terrain
def terrain(lb, r, land):
    sh = LAND_SH[land]; near, far = grid_codes(lb, r)
    e1 = max(8, (BASE >> sh)); e4 = max(8, (BASE >> sh) // 4)
    per = 176 + OBJ + TEXO(1)
    merged = len(near) * (per + 4 * e1 * e1) + len(far) * (per + 4 * e4 * e4)
    dev = len(near) * (TEXO(1) + 4 * e1 * e1 * AG) + len(far) * (TEXO(1) + 4 * e4 * e4 * AG)
    types = {c[i] >> 2 for c in near | far for i in (1, 2, 3, 4)}
    roads = any(c[i] & 3 for c in near | far for i in (1, 2, 3, 4))
    src = 0
    for t in types:
        im = oc.image(dict(REG['terrain_tex'])[t][0]); W, H = oc.TEX[im][:2]
        src += OBJ + TEXO(1) + 4 * W * H + 4 * W * H                       # shadow at full size + locked source surface
    maps = REG['corner_maps'] + REG['side_maps'] + (REG['road_maps'] if roads else [])
    for _, t5 in maps:
        im = oc.image(t5); src += OBJ + oc.TEX[im][0] * oc.TEX[im][1]
    fixed = 4 * BASE * BASE + (OBJ + 4 * e1 * e1) + (OBJ + 4 * e4 * e4)    # tex_data, and one temp buffer per merged size
    grid = 0; lbi = 0; x0, y0 = lb >> 8, lb & 0xFF
    for x in range(max(0, x0 - r), min(254, x0 + r) + 1):
        for y in range(max(0, y0 - r), min(254, y0 + r) + 1):
            grid += {8: 32439, 4: 8759, 2: 2751, 1: 1205}[side_cells(max(abs(x - x0), abs(y - y0)))]
            inf = INFO.get((x << 8) | y)
            if inf: lbi += 96 + (68 * len(inf['objs']) + 8 if inf['objs'] else 0) + sum(84 + 40 * b[2] for b in inf['blds'])
    return dict(merged=merged, merged_dev=dev, sources=src, fixed=fixed, grid=grid + lbi, n_near=len(near), n_far=len(far))

# ---------------------------------------------------------------- static world near the player
def is_dungeon(lb):
    inf = INFO.get(lb)
    return bool(inf and inf['ncells'] and not inf['objs'] and not inf['blds'])

_static = {}
def static(lb):
    """Outdoors: the 3x3 blocks' objects, buildings, scenery and the cells visible through building portals.
    Dungeon landblock: a typical visible set (median visible-list length of its cells)."""
    if lb in _static: return _static[lb]
    inst = 0; allocs = 0; n = collections.Counter(); parts = set(); tex = set(); cells = []
    if is_dungeon(lb):
        ids = CELLS_BY_LB.get(lb, [])
        vis = sorted(1 + CELL[c][6] for c in ids)
        take = vis[len(vis) // 2] if vis else 0
        cells = sorted(ids)[:take]                       # a stand-in set of the typical size
    else:
        x0, y0 = lb >> 8, lb & 0xFF
        for x in range(max(0, x0 - 1), min(254, x0 + 1) + 1):
            for y in range(max(0, y0 - 1), min(254, y0 + 1) + 1):
                b = (x << 8) | y; inf = INFO.get(b)
                if inf:
                    for o in inf['objs']:
                        p = parts_of(o); bb, a = instance_bytes(o, p); inst += bb; allocs += a; parts.update(p); n['landblock objects'] += 1
                    for m, leaves, nport in inf['blds']:
                        p = parts_of(m); inst += 416 + 4 * leaves + 4 * nport + 120 + 4 * len(p) + 236 * len(p); allocs += 5; parts.update(p); n['buildings'] += 1
                    cells += [(b << 16) | s for s in STABS.get(b, ()) if ((b << 16) | s) in CELL]
                for o, k in SCN.get(b, {}).items():
                    p = parts_of(o); bb, a = instance_bytes(o, p); inst += k * bb; allocs += k * a; parts.update(p); n['scenery (upper bound)'] += k
    cellb = 0
    for c in cells:
        fl, surfs, env, cs, statics, nport, nstab = CELL[c]
        es = ENV.get((env, cs), dict(nv=0, mesh_v=0, mesh_t=0))
        cellb += 328 + 4 * len(surfs) + 24 * nport + 4 + 4 * nstab + (68 * len(statics) + 8 if statics else 0) + 12 * es['nv']
        cellb += 2 * (44 * es['mesh_v'] + 10 * es['mesh_t'] + 20 * len(surfs))           # own managed mesh: system + device copy
        for s in surfs:
            sf = oc.SF.get(0x08000000 | s)
            if sf and sf[1]:
                im = oc.image(sf[1])
                if im: tex.add((sf[1], oc.TEX[im][4] if oc.TEX[im][2] in oc.INDEXED else 0))
        for o in statics:
            p = parts_of(o); bb, a = instance_bytes(o, p); inst += bb; allocs += a; parts.update(p); n['cell objects'] += 1
    envs = {(CELL[c][2], CELL[c][3]) for c in cells}
    envb = sum(ENV[k]['heap'] for k in envs if k in ENV)
    n['cells'] = len(cells)
    _static[lb] = dict(inst=inst, allocs=allocs, parts=parts, tex=tex, cells=cellb, env=envb, n=n)
    return _static[lb]

# ---------------------------------------------------------------- dynamic objects
_sig = {}
def dyn_object(setup, od, e, in_world):
    """Bytes for one server object: (instance sys, custom-texture sys, custom-texture dev, palette, parts list, shared set, counts)."""
    key = (setup, repr(od), e, in_world)
    if key in _sig: return _sig[key]
    pal, subs, texch, modch = od
    parts = parts_of(setup)
    for ix, m in modch:
        if ix < len(parts): parts[ix] = m
    custom, shared, nparts, ncopied = oc.instance(setup, od)
    inst, allocs = instance_bytes(setup, parts, K=2, in_world=in_world)
    inst += 336                                                   # ACCWeenieObject
    inst += ncopied * (144 + 4)                                   # copied CSurface objects and their pointer arrays
    cs = cd = 0
    for w, h in custom:
        ww, hh = dims(w, h, e)
        cs += OBJ + TEXO(1) + 4 * ww * hh; cd += TEXO(1) + 4 * ww * hh * AG
    palb = (72 + 8192) if subs else 0
    _sig[key] = (inst, cs, cd, palb, tuple(parts), frozenset(shared), len(custom), allocs + 3 * len(custom) + ncopied)
    return _sig[key]

def models_bytes(parts):
    g = gfx_closure(parts)
    heap = sum(GM[x]['heap'] for x in g if x in GM); mesh = sum(GM[x]['mesh'] for x in g if x in GM); allocs = sum(GM[x]['allocs'] for x in g if x in GM)
    return heap, mesh, allocs, len(g), g

def temp_buffer_bound():
    """Upper bound on ImgTex::GetTempBuffer: one 4*W*H buffer per distinct size of palettised image, for each of two formats."""
    sizes = {(v[0], v[1]) for v in oc.TEX.values() if v[2] in oc.INDEXED}
    return 2 * sum(4 * w * h for w, h in sizes), len(sizes)
