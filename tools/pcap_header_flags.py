#!/usr/bin/env python3
"""Count ProtoHeader flag bits by direction over a tree of AC packet captures.

    python3 tools/pcap_header_flags.py <capture dir> [--procs N] [--watch 0x8000,0x400]

Reads .pcap and .pcapng files (link types Ethernet, raw IP, null, Linux cooked)
and never writes to the capture tree. For each UDP packet with a server port on
one side it reads the 20-byte ProtoHeader that follows the UDP header:

    u32 sequence, u32 flags, u32 checksum, u16 recipient, u16 time, u16 size, u16 iteration

DIRECTION  A port in 9000-9100 is taken as the server side. Client-to-server
           (C2S) has it as the destination, server-to-client (S2C) as the source.

NOT AC     The port rule also catches unrelated UDP traffic. A packet whose
           flags hold any bit outside KNOWN is counted as "not AC" and left out
           of every other figure.

For each --watch bit it reports how many packets carry it, the exact flag
values, the size field, and where the packets sit among that file's packets in
the same direction ("closing run" = nothing but watched packets after it).
"""
import argparse, collections, os, struct, sys
from multiprocessing import Pool

SERVER_PORTS = range(9000, 9101)
KNOWN = (0x1 | 0x2 | 0x4 | 0x100 | 0x200 | 0x400 | 0x800 | 0x1000 | 0x2000 | 0x4000 | 0x8000
         | 0x10000 | 0x20000 | 0x40000 | 0x80000 | 0x100000 | 0x200000 | 0x400000
         | 0x1000000 | 0x2000000 | 0x4000000 | 0x8000000)
WATCH = (0x8000, 0x400)


def frames(b):
    """Yield (link type, offset, captured length) for every packet in a capture."""
    magic = b[:4]
    if magic in (b'\xd4\xc3\xb2\xa1', b'\xa1\xb2\xc3\xd4'):
        e = '<' if magic == b'\xd4\xc3\xb2\xa1' else '>'
        link = struct.unpack_from(e + 'I', b, 20)[0]
        off, n = 24, len(b)
        while off + 16 <= n:
            cap = struct.unpack_from(e + 'I', b, off + 8)[0]
            off += 16
            if cap > 262144 or off + cap > n:
                return
            yield link, off, cap
            off += cap
    elif magic == b'\x0a\x0d\x0d\x0a':
        e = '<' if b[8:12] == b'\x4d\x3c\x2b\x1a' else '>'
        links, off, n = [], 0, len(b)
        while off + 12 <= n:
            btype, blen = struct.unpack_from(e + 'II', b, off)
            if blen < 12 or off + blen > n:
                return
            if btype == 1:      # interface description
                links.append(struct.unpack_from(e + 'H', b, off + 8)[0])
            elif btype == 6:    # enhanced packet
                iface, cap = struct.unpack_from(e + 'I8xI', b, off + 8)
                yield (links[iface] if iface < len(links) else 1), off + 28, cap
            off += blen
    else:
        raise ValueError('not pcap or pcapng')


def scan(path):
    out = dict(path=path, err=None, notac=0, skipped=0,
               n={'C2S': 0, 'S2C': 0}, bits={'C2S': collections.Counter(), 'S2C': collections.Counter()}, hits=[])
    try:
        b = open(path, 'rb').read()
        header = struct.Struct('<IIIHHHH').unpack_from
        for link, o, cap in frames(b):
            if link == 1:
                if cap < 14 or b[o + 12:o + 14] != b'\x08\x00':
                    out['skipped'] += 1
                    continue
                ip = o + 14
            elif link in (101, 0, 113):
                ip = o + {101: 0, 0: 4, 113: 16}[link]
            else:
                out['skipped'] += 1
                continue
            if ip + 20 > o + cap or b[ip] >> 4 != 4 or b[ip + 9] != 17:
                out['skipped'] += 1
                continue
            udp = ip + (b[ip] & 15) * 4
            if udp + 28 > o + cap:
                out['skipped'] += 1
                continue
            sport, dport = struct.unpack_from('>HH', b, udp)
            if dport in SERVER_PORTS and sport not in SERVER_PORTS:
                d, port = 'C2S', dport
            elif sport in SERVER_PORTS and dport not in SERVER_PORTS:
                d, port = 'S2C', sport
            else:
                out['skipped'] += 1
                continue
            seq, flags, _, _, _, size, _ = header(b, udp + 8)
            if flags & ~KNOWN:
                out['notac'] += 1
                continue
            out['n'][d] += 1
            f = flags
            while f:
                low = f & -f
                out['bits'][d][low] += 1
                f ^= low
            for w in WATCH:
                if flags & w:
                    out['hits'].append((w, d, out['n'][d], flags, seq, size, o + cap - udp - 8, port))
    except Exception as ex:         # unreadable or truncated file: report, keep going
        out['err'] = repr(ex)
    return out


def main():
    global WATCH
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('root')
    ap.add_argument('--procs', type=int, default=4)
    ap.add_argument('--watch', default=','.join(hex(w) for w in WATCH))
    a = ap.parse_args()
    WATCH = tuple(int(x, 0) for x in a.watch.split(','))
    paths = sorted(os.path.join(dp, f) for dp, _, fs in os.walk(a.root)
                   for f in fs if f.lower().endswith(('.pcap', '.pcapng')))
    tot = {'C2S': 0, 'S2C': 0}
    bits = {'C2S': collections.Counter(), 'S2C': collections.Counter()}
    notac = skipped = withac = 0
    errs, hits = [], collections.defaultdict(list)
    with Pool(a.procs, initializer=_set_watch, initargs=(WATCH,)) as pool:
        for r in pool.imap_unordered(scan, paths, chunksize=4):
            if r['err']:
                errs.append((r['path'], r['err']))
            notac += r['notac']
            skipped += r['skipped']
            withac += bool(r['n']['C2S'] + r['n']['S2C'])
            for d in tot:
                tot[d] += r['n'][d]
                bits[d].update(r['bits'][d])
            for h in r['hits']:
                hits[h[0], h[1]].append((r['path'], r['n'][h[1]]) + h[2:])
    print('capture files: %d (%d with AC packets, %d unreadable)' % (len(paths), withac, len(errs)))
    for p, e in errs[:10]:
        print('  unreadable: %s: %s' % (p, e))
    print('AC packets: C2S %d, S2C %d | not AC on a server port: %d | other frames: %d'
          % (tot['C2S'], tot['S2C'], notac, skipped))
    for d in ('C2S', 'S2C'):
        print('%s packets per flag bit: %s' % (d, ', '.join('%#x=%d' % kv for kv in sorted(bits[d].items()))))
    for w in WATCH:
        for d in ('C2S', 'S2C'):
            H = hits[w, d]
            print('\n%#x %s: %d packets in %d files' % (w, d, len(H), len({h[0] for h in H})))
            if not H:
                continue
            print('  flag values: %s' % collections.Counter('%#x' % h[3] for h in H).most_common(6))
            print('  sequence: %s' % collections.Counter(h[4] for h in H).most_common(3))
            print('  size field: %s | UDP payload bytes: %s' % (collections.Counter(h[5] for h in H).most_common(3),
                                                                collections.Counter(h[6] for h in H).most_common(3)))
            print('  server port: %s' % collections.Counter(h[7] for h in H).most_common(8))
            byfile = collections.defaultdict(list)
            for h in H:
                byfile[h[0]].append(h)
            closing = 0
            for hs in byfile.values():
                total, idx = hs[0][1], sorted(h[2] for h in hs)
                k = 0
                while k < len(idx) and idx[-1 - k] == total - k:
                    k += 1
                closing += k
            print('  in the closing run of their file: %d | earlier: %d' % (closing, len(H) - closing))
            print('  packets per file: %s' % collections.Counter(len(v) for v in byfile.values()).most_common(6))
            print('  files where two of them share a server port: %d'
                  % sum(len({h[7] for h in hs}) != len(hs) for hs in byfile.values()))


def _set_watch(w):
    global WATCH
    WATCH = w


if __name__ == '__main__':
    main()
