#!/usr/bin/env python3
"""Reassemble server-to-client game messages from AC captures and write, per capture file, the object events:
create (with appearance and setup), delete, appearance change, landblock moves. Read-only on the captures."""
import sys, os, struct, json, collections
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pcap_header_flags import KNOWN, SERVER_PORTS

def frames(b):
    """Yield (link type, offset, captured length, time in seconds)."""
    magic = b[:4]
    if magic in (b'\xd4\xc3\xb2\xa1', b'\xa1\xb2\xc3\xd4'):
        e = '<' if magic == b'\xd4\xc3\xb2\xa1' else '>'
        link = struct.unpack_from(e + 'I', b, 20)[0]; off, n = 24, len(b)
        while off + 16 <= n:
            ts, us, cap = struct.unpack_from(e + 'III', b, off); off += 16
            if cap > 262144 or off + cap > n: return
            yield link, off, cap, ts + us / 1e6
            off += cap
    elif magic == b'\x0a\x0d\x0d\x0a':
        e = '<' if b[8:12] == b'\x4d\x3c\x2b\x1a' else '>'
        links, off, n = [], 0, len(b)
        while off + 12 <= n:
            btype, blen = struct.unpack_from(e + 'II', b, off)
            if blen < 12 or off + blen > n: return
            if btype == 1: links.append(struct.unpack_from(e + 'H', b, off + 8)[0])
            elif btype == 6:
                iface, th, tl, cap = struct.unpack_from(e + 'IIII', b, off + 8)
                yield (links[iface] if iface < len(links) else 1), off + 28, cap, ((th << 32) | tl) / 1e6
            off += blen
    else:
        raise ValueError('not pcap or pcapng')

OPT = ((0x100, 8), (0x200, 16), (0x800, 32), (0x1000, -1), (0x2000, -1), (0x4000, 4), (0x20000, 8), (0x40000, 32),
       (0x80000, 8), (0x100000, 8), (0x200000, 8), (0x400000, 8), (0x1000000, 8), (0x2000000, 4), (0x4000000, 8), (0x8000000, 6))

def s2c_messages(b, stats):
    """Yield (time index, message bytes) for every reassembled S2C blob."""
    part = {}
    hdr = struct.Struct('<IIIHHHH').unpack_from; fh = struct.Struct('<QHHHH').unpack_from
    n = 0
    for link, o, cap, ts in frames(b):
        if link == 1:
            if cap < 14 or b[o + 12:o + 14] != b'\x08\x00': continue
            ip = o + 14
        elif link in (101, 0, 113): ip = o + {101: 0, 0: 4, 113: 16}[link]
        else: continue
        if ip + 20 > o + cap or b[ip] >> 4 != 4 or b[ip + 9] != 17: continue
        udp = ip + (b[ip] & 15) * 4
        if udp + 28 > o + cap: continue
        sport, dport = struct.unpack_from('>HH', b, udp)
        if not (sport in SERVER_PORTS and dport not in SERVER_PORTS): continue
        seq, flags, _, _, _, size, _ = hdr(b, udp + 8)
        if flags & ~KNOWN: continue
        n += 1; stats['t_last'] = ts
        if 't_first' not in stats: stats['t_first'] = ts
        if not flags & 4: continue
        p = udp + 28; end = min(p + size, o + cap)
        ok = True
        for mask, ln in OPT:
            if flags & mask:
                if ln < 0:
                    if p + 4 > end: ok = False; break
                    ln = 4 + 4 * struct.unpack_from('<I', b, p)[0]
                p += ln
        if not ok or p > end or flags & 0x10000: stats['bad optional'] += 1; continue
        while p + 16 <= end:
            blob, cnt, fsz, idx, q = fh(b, p)
            if fsz < 16 or p + fsz > end: stats['bad fragment'] += 1; p = end + 1; break
            data = b[p + 16:p + fsz]; p += fsz
            if cnt == 1: yield round(ts, 1), data
            else:
                d = part.setdefault(blob, {}); d[idx] = data
                if len(d) == cnt:
                    del part[blob]; yield round(ts, 1), b''.join(d[i] for i in range(cnt))
        if p != end: stats['packet not consumed exactly'] += 1
        else: stats['packets ok'] += 1
    stats['unfinished blobs'] += len(part); stats['s2c packets'] = n

def packed(b, o, known=0):
    v = struct.unpack_from('<H', b, o)[0]; o += 2
    if v & 0x8000:
        v = ((v & 0x7FFF) << 16) | struct.unpack_from('<H', b, o)[0]; o += 2
    return v | known, o

def objdesc(b, o):
    if b[o] != 0x11: raise ValueError('objdesc marker %#x' % b[o])
    npal, ntex, nmod = b[o + 1], b[o + 2], b[o + 3]; o += 4
    pal = 0; subs = []; tex = []; mod = []
    if npal:
        pal, o = packed(b, o, 0x04000000)
        for _ in range(npal):
            s, o = packed(b, o, 0x04000000); subs.append((s, b[o], b[o + 1])); o += 2
    for _ in range(ntex):
        part = b[o]; o += 1; old, o = packed(b, o, 0x05000000); new, o = packed(b, o, 0x05000000); tex.append((part, old, new))
    for _ in range(nmod):
        part = b[o]; o += 1; m, o = packed(b, o, 0x01000000); mod.append((part, m))
    return (pal, subs, tex, mod), (o + 3) & ~3

def physdesc(b, o):
    bits, state = struct.unpack_from('<II', b, o); o += 8
    if bits & 0x10000:
        ln = struct.unpack_from('<I', b, o)[0]; o += 4 + ln
        if ln: o += 4
    elif bits & 0x20000: o += 4
    cell = 0; pos = None
    if bits & 0x8000:
        cell = struct.unpack_from('<I', b, o)[0]; pos = struct.unpack_from('<3f', b, o + 4); o += 32
    for m in (0x2, 0x800, 0x1000):
        if bits & m: o += 4
    setup = 0
    if bits & 0x1: setup = struct.unpack_from('<I', b, o)[0]; o += 4
    parent = 0
    if bits & 0x20: parent = struct.unpack_from('<I', b, o)[0]; o += 8
    nchild = 0
    if bits & 0x40: nchild = struct.unpack_from('<I', b, o)[0]; o += 4 + 8 * nchild
    scale = 1.0
    if bits & 0x80: scale = struct.unpack_from('<f', b, o)[0]; o += 4
    for m, ln in ((0x100, 4), (0x200, 4), (0x40000, 4), (0x4, 12), (0x8, 12), (0x10, 12), (0x2000, 4), (0x4000, 4)):
        if bits & m: o += ln
    o += 18
    return dict(bits=bits, state=state, cell=cell, pos=pos, setup=setup, parent=parent, nchild=nchild, scale=scale), (o + 3) & ~3

def weenie(b, o):
    hdr = struct.unpack_from('<I', b, o)[0]; o += 4
    ln = struct.unpack_from('<H', b, o)[0]; o = (o + 2 + ln + 3) & ~3
    wcid, o = packed(b, o); icon, o = packed(b, o, 0x06000000)
    itype, flags = struct.unpack_from('<II', b, o); o = (o + 8 + 3) & ~3
    if flags & 0x04000000: o += 4
    if hdr & 0x1:
        ln = struct.unpack_from('<H', b, o)[0]; o = (o + 2 + ln + 3) & ~3
    for m, n in ((0x2, 1), (0x4, 1), (0x100, 2), (0x8, 4), (0x10, 4), (0x20, 4), (0x80000, 4), (0x80, 4), (0x200, 1), (0x400, 2), (0x800, 2), (0x1000, 2), (0x2000, 2)):
        if hdr & m: o += n
    cont = wield = 0
    if hdr & 0x4000: cont = struct.unpack_from('<I', b, o)[0]; o += 4
    if hdr & 0x8000: wield = struct.unpack_from('<I', b, o)[0]; o += 4
    return dict(wcid=wcid, icon=icon, itype=itype, oflags=flags, whdr=hdr, cont=cont, wield=wield)

def scan(path):
    """Per file: appearance table, create/delete events, landblock moves, player track."""
    out = dict(path=path, err=None, player=0, sigs=[], ev=[], n=collections.Counter(), ops=collections.Counter())
    sig_ix = {}; lb = {}
    try:
        b = open(path, 'rb').read()
        st = out['n']; ev = out['ev']
        for t, m in s2c_messages(b, st):
            if len(m) < 8: continue
            op = struct.unpack_from('<I', m, 0)[0]; out['ops'][op] += 1
            try:
                if op == 0xF745 or op == 0xF7DB or op == 0xF625:
                    guid = struct.unpack_from('<I', m, 4)[0]
                    od, o = objdesc(m, 8)
                    if op == 0xF625:
                        key = json.dumps([0, od]); kind = 'A'; cell = parent = 0; wd = {}; pd = None
                    else:
                        pd, o = physdesc(m, o)
                        try: wd = weenie(m, o)
                        except Exception: wd = {}; st['weenie parse failed'] += 1
                        if pd['setup'] and pd['setup'] >> 24 != 2: st['odd setup id'] += 1
                        key = json.dumps([pd['setup'], od]); kind = 'C' if op == 0xF745 else 'U'
                        cell = pd['cell']; parent = pd['parent']
                    ix = sig_ix.get(key)
                    if ix is None:
                        ix = sig_ix[key] = len(out['sigs']); out['sigs'].append(key)
                    if kind == 'A': ev.append((t, 'A', guid, ix))
                    else:
                        ev.append((t, kind, guid, ix, cell >> 16, parent, wd.get('itype', -1), wd.get('oflags', 0), wd.get('wcid', 0), round(pd['scale'], 3), wd.get('cont', 0), wd.get('wield', 0), cell & 0xFFFF))
                        if cell: lb[guid] = cell >> 16
                elif op == 0xF747:
                    ev.append((t, 'D', struct.unpack_from('<I', m, 4)[0]))
                elif op == 0xF746:
                    if not out['player']: out['player'] = struct.unpack_from('<I', m, 4)[0]
                elif op == 0xF748:
                    guid, fl, cell = struct.unpack_from('<III', m, 4)
                    if lb.get(guid) != cell >> 16:
                        lb[guid] = cell >> 16; ev.append((t, 'M', guid, cell >> 16))
            except Exception as ex:
                st['parse failed %#x' % op] += 1
    except Exception as ex:
        out['err'] = repr(ex)
    out['n'] = dict(out['n']); out['ops'] = {'%#x' % k: v for k, v in out['ops'].most_common(10)}
    return out

if __name__ == '__main__':
    import argparse
    from paths import CAPTURES
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('out'); ap.add_argument('--every', type=int, default=5, help='take every Nth capture file, sorted by path')
    ap.add_argument('--procs', type=int, default=4)
    a = ap.parse_args()
    paths = sorted(os.path.join(dp, f) for dp, _, fs in os.walk(CAPTURES) for f in fs if f.lower().endswith(('.pcap', '.pcapng')))[::a.every]
    tot = collections.Counter(); n = 0
    with Pool(a.procs) as pool, open(a.out, 'w') as fo:
        for r in pool.imap_unordered(scan, paths, chunksize=2):
            r['path'] = os.path.relpath(r['path'], CAPTURES); fo.write(json.dumps(r) + '\n'); n += 1
            for k, v in r['n'].items():
                if not k.startswith('t_'): tot[k] += v
    print('capture files', n, dict(tot))
