"""Scenery objects per landblock, following the community port of get_land_scenes.
Applied: scene choice, per-object frequency test, displacement, inside-the-block test.
Not applied: road, building and slope rejections. So counts are an upper bound."""
import pickle, collections, struct
M = 0xFFFFFFFF; K = 2.3283064e-10
def f32(x): return struct.unpack('<f', struct.pack('<f', x))[0]

def block_scenery(lb, T, REG, SC):
    bx = (lb >> 8) * 8; by = (lb & 0xFF) * 8; out = []
    tt = REG['terrain_types']; stypes = REG['scene_types']
    for i in range(81):
        t = T[i]; ttype = (t >> 2) & 0x1F; stype = t >> 11
        lst = tt[ttype][2]
        if stype >= len(lst): continue
        scenes = stypes[lst[stype]][1]
        if not scenes: continue
        cx, cy = divmod(i, 9); gx = cx + bx; gy = cy + by
        cm = (gy * (712977289 * gx + 1813693831) - 1109124029 * gx + 2139937281) & M
        idx = int(len(scenes) * (cm * K))
        if idx >= len(scenes): idx = 0
        objs = SC.get(scenes[idx])
        if not objs: continue
        xm = -1109124029 * gx; ym = 1813693831 * gy; cm2 = 1360117743 * gx * gy + 1888038839
        for j, o in enumerate(objs):
            if o[18]: continue                                  # WeenieObj: not client scenery
            noise = ((xm + ym - cm2 * (23399 + j)) & M) * K
            if not noise < o[8]: continue                       # Freq
            # displacement (o[1..3] base origin, o[9] DisplaceX, o[10] DisplaceY)
            base = (1813693831 * gy - 1109124029 * gx)
            x = o[1] if o[9] <= 0 else f32(((base - (j + 45773) * cm2) & M) * K * o[9] + o[1])
            y = o[2] if o[10] <= 0 else f32(((base - (j + 72719) * cm2) & M) * K * o[10] + o[2])
            q = ((1813693831 * gy - gx * (1870387557 * gy + 1109124029) - 402451965) & M) * K
            if q >= 0.75: x, y = y, -x
            elif q >= 0.5: x, y = -x, -y
            elif q >= 0.25: x, y = -y, x
            lx = cx * 24.0 + x; ly = cy * 24.0 + y
            if lx < 0 or ly < 0 or lx >= 192.0 or ly >= 192.0: continue
            out.append(o[0])
    return out

if __name__ == '__main__':
    LB, INFO, CELL = pickle.load(open('cells.pkl', 'rb')); REG, SC = pickle.load(open('region.pkl', 'rb'))
    SCN = {lb: collections.Counter(block_scenery(lb, v[0], REG, SC)) for lb, v in LB.items()}
    pickle.dump(SCN, open('scenery.pkl', 'wb'))
    n = sorted(sum(c.values()) for c in SCN.values()); tot = sum(n)
    print('scenery objects, whole world (upper bound):', tot, '| per landblock: p10 %d p50 %d p90 %d p99 %d max %d' % (n[len(n) // 10], n[len(n) // 2], n[int(len(n) * .9)], n[int(len(n) * .99)], n[-1]))
    def grid(lb, r):
        x0, y0 = lb >> 8, lb & 0xFF
        return [(x << 8) | y for x in range(max(0, x0 - r), min(254, x0 + r) + 1) for y in range(max(0, y0 - r), min(254, y0 + r) + 1)]
    for name, lb in (('Holtburg A9B4', 0xA9B4), ('C6A9', 0xC6A9), ('7D64', 0x7D64), ('8080', 0x8080), ('F75C', 0xF75C)):
        row = []
        for r in (1, 3, 5, 8, 11, 15, 25):
            c = collections.Counter()
            for b in grid(lb, r): c.update(SCN[b])
            row.append('r=%d: %d (%d models)' % (r, sum(c.values()), len(c)))
        print('%-14s %s' % (name, '  '.join(row)))
