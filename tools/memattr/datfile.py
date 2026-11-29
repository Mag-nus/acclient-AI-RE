"""Minimal reader for Asheron's Call DAT containers (read-only)."""
import os, struct, zlib

class Dat:
    def __init__(self, path):
        self.path = path
        self.f = open(path, 'rb')
        self.f.seek(0x140)
        h = self.f.read(0x50)
        (self.magic, self.block, self.size, self.dataset, self.subset, self.first_free, self.final_free,
         self.free_blocks, self.root, self.young, self.old, self.use_lru, self.master_map,
         self.eng_ver, self.game_ver) = struct.unpack_from('<15I', h, 0)
        self.id_guid = h[0x3C:0x4C]; self.id_minor = struct.unpack_from('<I', h, 0x4C)[0]
        assert self.magic == 0x5442, hex(self.magic)
        self.entries = None

    def read_chain(self, off, size):
        out = bytearray(); f = self.f; pay = self.block - 4
        while size > 0:
            f.seek(off)
            blk = f.read(self.block if size > pay else size + 4)
            nxt = struct.unpack_from('<I', blk, 0)[0]
            take = min(pay, size)
            out += blk[4:4 + take]; size -= take
            if size > 0:
                if nxt & 0x80000000 or nxt == 0: raise IOError('broken chain at %#x' % off)
                off = nxt
        return bytes(out)

    def walk(self):
        """dict DID -> (offset, size, flags, date, iteration)"""
        if self.entries is not None: return self.entries
        ent = {}; stack = [self.root]; self.nodes = 0
        while stack:
            n = self.read_chain(stack.pop(), 1716); self.nodes += 1
            nxt = struct.unpack_from('<62I', n, 0); cnt = struct.unpack_from('<I', n, 248)[0]
            for i in range(cnt):
                fl, gid, off, sz, date, it = struct.unpack_from('<6I', n, 252 + 24 * i)
                ent[gid] = (off, sz, fl, date, it)
            if nxt[0]:
                stack.extend(nxt[:cnt + 1])
        self.entries = ent
        return ent

    def get(self, did):
        off, sz, fl, _, _ = self.walk()[did]
        b = self.read_chain(off, sz)
        if fl & 1:
            n = struct.unpack_from('<I', b, 0)[0]
            b = zlib.decompress(b[4:]); assert len(b) == n
        return b
