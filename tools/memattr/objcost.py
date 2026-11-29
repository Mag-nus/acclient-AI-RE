"""Texture use of an object instance, from DAT tables. Sizes are in pixels at full size; bytes are applied later."""
import pickle, os
D = os.getcwd()                     # tables written by the parsing steps
TEX = pickle.load(open(D + '/tex.pkl', 'rb'))                 # 0x06 -> (w, h, fmt, len, default palette, unk)
ST, SF = pickle.load(open(D + '/stsf.pkl', 'rb'))             # 0x05 -> (unk, unkbyte, ids) ; 0x08 -> (type, tex05, pal, color)
G, S, DG = pickle.load(open(D + '/models.pkl', 'rb'))
INDEXED = (41, 101)

def image(tex05):
    """The 0x06 image the client uses for a SurfaceTexture when no high-res DAT is loaded: the last listed id present."""
    v = ST.get(tex05)
    if not v: return None
    for i in reversed(v[2]):
        if i in TEX: return i
    return None

def part_palette(gid):
    g = G.get(gid)
    if not g: return 0
    for s in g['surfs']:
        sf = SF.get(s)
        if sf and sf[1]:
            im = image(sf[1])
            if im and TEX[im][4]: return TEX[im][4]
    return 0

def instance(setup, od):
    """Returns (custom, shared, nparts, nsurf_copied):
    custom: list of (w, h) for each surface that gets its own combined texture;
    shared: set of (0x05 id, palette id) pairs for textures shared through the caches."""
    pal, subs, texch, modch = od
    if setup >> 24 == 1: parts = [setup]
    else:
        s = S.get(setup)
        parts = list(s[1]) if s else []
    for ix, m in modch:
        if ix < len(parts): parts[ix] = m
    tmap = {}
    for ix, old, new in texch: tmap.setdefault(ix, {})[old] = new
    custom = []; shared = set(); ncopied = 0
    for ix, gid in enumerate(parts):
        g = G.get(gid)
        if not g: continue
        recolour = bool(subs) and pal and part_palette(gid) == pal
        tm = tmap.get(ix)
        if recolour or tm: ncopied += len(g['surfs'])
        for sid in g['surfs']:
            sf = SF.get(sid)
            if not sf or not sf[1]: continue
            t5 = sf[1]
            if tm and t5 in tm: t5 = tm[t5]
            im = image(t5)
            if not im: continue
            w, h, fmt, _, dpal, _ = TEX[im]
            if fmt in INDEXED and recolour: custom.append((w, h))
            else: shared.add((t5, dpal if fmt in INDEXED else 0))
    return custom, shared, len(parts), ncopied
