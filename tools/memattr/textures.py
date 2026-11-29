"""Parse every texture image (0x06), SurfaceTexture (0x05) and Surface (0x08) record. Writes tex.pkl and stsf.pkl."""
import struct, collections, pickle
from datfile import Dat
from paths import PORTAL

if __name__ == '__main__':
    d = Dat(PORTAL); e = d.walk()
    tex = {}; bad = 0
    for did, (off, sz, fl, date, it) in e.items():
        if did >> 24 not in (6, 7): continue
        i, u, w, h, f, ln = struct.unpack_from('<6I', d.read_chain(off, min(sz, 24)), 0)
        if i != did or sz - 24 - ln not in (0, 4): bad += 1; continue
        pal = struct.unpack_from('<I', d.read_chain(off, sz), sz - 4)[0] if sz - 24 - ln == 4 else 0
        tex[did] = (w, h, f, ln, pal, u)                       # width, height, format, data bytes, default palette, category
    print('texture images parsed', len(tex), 'bad', bad)
    names = {20: 'R8G8B8', 21: 'A8R8G8B8', 23: 'R5G6B5', 26: 'A4R4G4B4', 28: 'A8', 41: 'P8', 101: 'INDEX16', 243: 'LSCAPE_RGB', 244: 'LSCAPE_ALPHA', 500: 'JPEG',
             827611204: 'DXT1', 861165636: 'DXT3', 894720068: 'DXT5'}
    for f in sorted({v[2] for v in tex.values()}):
        rows = [v for v in tex.values() if v[2] == f]
        print('  %-12s %6d images %7.1f Mpx %7.1f MB on disk' % (names.get(f, f), len(rows), sum(v[0] * v[1] for v in rows) / 1e6, sum(v[3] for v in rows) / 2**20))
    pickle.dump(tex, open('tex.pkl', 'wb'))
    st = {}; sf = {}; bad = 0
    for did, (off, sz, fl, date, it) in e.items():
        if did >> 24 == 5:
            b = d.read_chain(off, sz); i, u, ub, n = struct.unpack_from('<IIBI', b, 0)
            if i != did or 13 + 4 * n != sz: bad += 1; continue
            st[did] = (u, ub, struct.unpack_from('<%dI' % n, b, 13))
        elif did >> 24 == 8:
            b = d.read_chain(off, sz); ty = struct.unpack_from('<I', b, 0)[0]
            if sz != (24 if ty & 6 else 20): bad += 1; continue
            sf[did] = (ty,) + (struct.unpack_from('<II', b, 4) + (None,) if ty & 6 else (0, 0, struct.unpack_from('<I', b, 4)[0]))
    print('SurfaceTexture', len(st), 'Surface', len(sf), 'bad', bad, '| SurfaceTextures by image count', dict(collections.Counter(len(v[2]) for v in st.values())),
          '| listed images absent from this DAT', sum(1 for v in st.values() for x in v[2] if x not in tex))
    pickle.dump((st, sf), open('stsf.pkl', 'wb'))
