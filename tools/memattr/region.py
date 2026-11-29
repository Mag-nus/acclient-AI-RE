"""Parse the Region (0x13) record and Scene (0x12) records; exact-consumption checks."""
import struct, pickle, collections
from datfile import Dat
from paths import PORTAL

class R:
    def __init__(s, b): s.b = b; s.o = 0
    def u32(s): v = struct.unpack_from('<I', s.b, s.o)[0]; s.o += 4; return v
    def f(s): v = struct.unpack_from('<f', s.b, s.o)[0]; s.o += 4; return v
    def align(s): s.o = (s.o + 3) & ~3
    def pstr(s):
        n = struct.unpack_from('<H', s.b, s.o)[0]; v = s.b[s.o + 2:s.o + 2 + n].decode('latin1'); s.o += 2 + n; s.align(); return v

def region(b):
    r = R(b); out = dict(id=r.u32(), number=r.u32(), version=r.u32(), name=r.pstr())
    r.o += 32; out['heights'] = struct.unpack_from('<256f', b, r.o); r.o += 1024
    r.o += 8 + 4 + 4 + 4; out['yearspec'] = r.pstr()
    out['times'] = [(r.f(), r.u32(), r.pstr()) for _ in range(r.u32())]
    out['days'] = [r.pstr() for _ in range(r.u32())]
    out['seasons'] = [(r.u32(), r.pstr()) for _ in range(r.u32())]
    mask = out['parts'] = r.u32()
    if mask & 0x10:
        r.o += 16; r.align(); groups = []
        for _ in range(r.u32()):
            chance = r.f(); name = r.pstr(); objs = []
            for _ in range(r.u32()):
                v = struct.unpack_from('<6f3I', b, r.o); r.o += 36; r.align(); objs.append(v)
            times = []
            for _ in range(r.u32()):
                r.o += 44; r.align(); rep = []
                for _ in range(r.u32()):
                    rep.append(struct.unpack_from('<II4f', b, r.o)); r.o += 24; r.align()
                times.append(rep)
            groups.append((chance, name, objs, times))
        out['sky'] = groups
    if mask & 0x01:
        stb = []
        for _ in range(r.u32()):
            sid = r.u32(); n = r.u32(); r.o += 20 * n; stb.append((sid, n))
        out['sound'] = stb
    if mask & 0x02:
        out['scene_types'] = []
        for _ in range(r.u32()):
            stb = r.u32(); out['scene_types'].append((stb, [r.u32() for _ in range(r.u32())]))
    tt = []
    for _ in range(r.u32()):
        name = r.pstr(); color = r.u32(); tt.append((name, color, [r.u32() for _ in range(r.u32())]))
    out['terrain_types'] = tt
    out['landsurf_type'] = r.u32(); out['base_tex_size'] = r.u32()
    out['corner_maps'] = [(r.u32(), r.u32()) for _ in range(r.u32())]
    out['side_maps'] = [(r.u32(), r.u32()) for _ in range(r.u32())]
    out['road_maps'] = [(r.u32(), r.u32()) for _ in range(r.u32())]
    out['terrain_tex'] = [(r.u32(), struct.unpack_from('<10I', b, (r.o, setattr(r, 'o', r.o + 40))[0])) for _ in range(r.u32())]
    if mask & 0x200: out['misc'] = struct.unpack_from('<6I', b, r.o); r.o += 24
    out['left'] = len(b) - r.o
    return out

if __name__ == '__main__':
    d = Dat(PORTAL); e = d.walk()
    rid = [k for k in e if k >> 24 == 0x13][0]
    reg = region(d.get(rid))
    print('region %#x' % rid, reg['name'], 'version', reg['version'], 'parts %#x' % reg['parts'], '| bytes left after parse:', reg['left'])
    print(' scene types', len(reg['scene_types']), 'scenes listed', sum(len(s[1]) for s in reg['scene_types']), '| terrain types', len(reg['terrain_types']))
    print(' landsurf type', reg['landsurf_type'], 'base tex size', reg['base_tex_size'], 'corner maps', len(reg['corner_maps']), 'side maps', len(reg['side_maps']), 'road maps', len(reg['road_maps']), 'terrain tex', len(reg['terrain_tex']))
    for i, (name, color, st) in enumerate(reg['terrain_types']): print('   terrain %2d %-22s scene types %s' % (i, name, st[:12]))
    for tt, tx in reg['terrain_tex']: print('   terrain tex: type %2d tex %#x tiling %d detail %#x' % (tt, tx[0], tx[1], tx[9]))
    print(' corner', [(hex(a), hex(c)) for a, c in reg['corner_maps']], ' side', [(hex(a), hex(c)) for a, c in reg['side_maps']], ' road', [(hex(a), hex(c)) for a, c in reg['road_maps']])
    SC = {}; bad = 0
    for k in e:
        if k >> 24 != 0x12: continue
        b = d.get(k); i, n = struct.unpack_from('<II', b, 0)
        if i != k or len(b) != 8 + 76 * n: bad += 1; continue
        SC[k] = [struct.unpack_from('<I7f8f3I', b, 8 + 76 * j) for j in range(n)]
    print('scenes parsed', len(SC), 'bad', bad, 'objects', sum(len(v) for v in SC.values()), 'distinct object ids', len({o[0] for v in SC.values() for o in v}),
          'id kinds', collections.Counter(o[0] >> 24 for v in SC.values() for o in v), 'weenie objs', sum(1 for v in SC.values() for o in v if o[18]))
    pickle.dump((reg, SC), open('region.pkl', 'wb'))
