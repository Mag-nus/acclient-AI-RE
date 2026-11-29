"""Distinct merged terrain textures for a landblock grid, following CLandBlockStruct::GetCellRotation."""
import pickle, collections, os
D = os.getcwd()                     # tables written by the parsing steps
LB = pickle.load(open(D + '/cells.pkl', 'rb'))[0]

def side_cells(d): return 8 if d <= 1 else 4 if d == 2 else 2 if d <= 4 else 1

_cache = {}
def block_codes(lb, C):
    k = (lb, C)
    if k not in _cache:
        T = LB[lb][0]; s = 8 // C; size = 1 if C == 8 else 4; out = set()
        for ix in range(C):
            for iy in range(C):
                a = T[s * (9 * ix + iy)]; b = T[s * (9 * (ix + 1) + iy)]; c = T[s * (9 * (ix + 1) + iy + 1)]; d = T[s * (9 * ix + iy + 1)]
                out.add((size, a & 0x7F, b & 0x7F, c & 0x7F, d & 0x7F))
        _cache[k] = out
    return _cache[k]

def grid_codes(lb, r):
    """(near codes, far codes) for the (2r+1)^2 grid centred on lb."""
    x0, y0 = lb >> 8, lb & 0xFF; near = set(); far = set()
    for x in range(max(0, x0 - r), min(254, x0 + r) + 1):
        for y in range(max(0, y0 - r), min(254, y0 + r) + 1):
            C = side_cells(max(abs(x - x0), abs(y - y0)))
            (near if C == 8 else far).update(block_codes((x << 8) | y, C))
    return near, far
