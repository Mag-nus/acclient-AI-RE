"""Parse client_cell_1.dat: landblocks (FFFF), landblock info (FFFE), env cells. Exact-consumption checks."""
import struct, collections, pickle, time, io
from datfile import Dat
from paths import CELL as CELL_DAT

class MemDat(Dat):
    def __init__(self, path):
        super().__init__(path)
        self.f.seek(0); self.mem = self.f.read()
    def read_chain(self, off, size):
        out = []; pay = self.block - 4; m = self.mem
        while size > 0:
            take = min(pay, size); out.append(m[off + 4:off + 4 + take]); size -= take
            if size > 0: off = struct.unpack_from('<I', m, off)[0]
        return b''.join(out)

def main():
    t = time.time()
    d = MemDat(CELL_DAT); e = d.walk()
    print('loaded', len(e), '%.0fs' % (time.time() - t))
    LB = {}; sizes = collections.Counter(); hasobj = collections.Counter()
    STABS = {}
    INFO = {}; left_i = collections.Counter(); bad_i = []
    CELL = {}; left_c = collections.Counter(); bad_c = []
    for did, (off, sz, fl, _, _) in e.items():
        lo = did & 0xFFFF
        if lo == 0xFFFF:
            b = d.read_chain(off, sz); sizes[sz] += 1
            i, ho = struct.unpack_from('<II', b, 0); assert i == did
            hasobj[ho] += 1
            LB[did >> 16] = (struct.unpack_from('<81H', b, 8), b[170:251], ho)
        elif lo == 0xFFFE:
            b = d.read_chain(off, sz)
            try:
                o = 0; i, ncells, nobj = struct.unpack_from('<III', b, o); o = 12; assert i == did
                objs = [struct.unpack_from('<I', b, o + 32 * k)[0] for k in range(nobj)]
                o += 32 * nobj
                nb, mask = struct.unpack_from('<HH', b, o); o += 4; blds = []; stabs = set()
                for _ in range(nb):
                    model = struct.unpack_from('<I', b, o)[0]; o += 32; leaves, nport = struct.unpack_from('<II', b, o); o += 8
                    for _ in range(nport):
                        other, ns = struct.unpack_from('<H', b, o + 2)[0], struct.unpack_from('<H', b, o + 6)[0]
                        stabs.add(other); stabs.update(struct.unpack_from('<%dH' % ns, b, o + 8)); o += 8 + 2 * ns; o = (o + 3) & ~3
                    blds.append((model, leaves, nport))
                INFO[did >> 16] = dict(ncells=ncells, objs=objs, blds=blds, mask=mask); STABS[did >> 16] = stabs
                left_i[(mask & 1, sz - o if not mask & 1 else -1)] += 1
            except Exception as ex: bad_i.append((hex(did), repr(ex)[:50]))
        elif 0x100 <= lo < 0xFFFE:
            b = d.read_chain(off, sz)
            try:
                i, flags, i2 = struct.unpack_from('<III', b, 0); assert i == did and i2 == did, (hex(i), hex(i2))
                nsurf, nport, nstab = struct.unpack_from('<BBH', b, 12); o = 16
                surfs = struct.unpack_from('<%dH' % nsurf, b, o); o += 2 * nsurf
                env, cs = struct.unpack_from('<HH', b, o); o += 4 + 28 + 8 * nport + 2 * nstab
                statics = []
                if flags & 2:
                    n = struct.unpack_from('<I', b, o)[0]; o += 4
                    statics = [struct.unpack_from('<I', b, o + 32 * k)[0] for k in range(n)]; o += 32 * n
                if flags & 8: o += 4
                left_c[sz - o] += 1
                CELL[did] = (flags, surfs, env, cs, tuple(statics), nport, nstab)
            except Exception as ex: bad_c.append((hex(did), repr(ex)[:50]))
    print('landblocks', len(LB), 'record sizes', dict(sizes), 'hasObjects', dict(hasobj))
    print('info', len(INFO), 'bad', len(bad_i), bad_i[:3], '| (has restriction table, bytes left):', dict(left_i))
    print('cells', len(CELL), 'bad', len(bad_c), bad_c[:3], '| bytes left:', dict(left_c), '| flags', collections.Counter(v[0] for v in CELL.values()).most_common(8))
    pickle.dump((LB, INFO, CELL), open('cells.pkl', 'wb'), protocol=4); pickle.dump(STABS, open('stabs.pkl', 'wb'))
    print('info: objects total', sum(len(v['objs']) for v in INFO.values()), 'buildings', sum(len(v['blds']) for v in INFO.values()), 'ncells total', sum(v['ncells'] for v in INFO.values()),
          '| landblocks with hasObjects but no info:', sum(1 for k, v in LB.items() if v[2] and k not in INFO), '| info without flag:', sum(1 for k in INFO if not LB[k][2]))
    print('cells: static objects total', sum(len(v[4]) for v in CELL.values()), '| surfaces refs', sum(len(v[1]) for v in CELL.values()), '| distinct environments', len({v[2] for v in CELL.values()}), '%.0fs' % (time.time() - t))
if __name__ == '__main__':
    main()
