# Asheron's Call client — reverse-engineering notes

Static analysis of two retail `acclient.exe` builds: **11.4186** (September 2013)
and **11.6096** (2015, the final retail client, commonly called *End of Retail*).

Retail Asheron's Call shut down in January 2017 and the servers are long gone.
This is defect analysis and documentation of software that is no longer operated
by anyone, done against binaries the owner of this repository possesses.

---

## What is here

```
acclient/
├── 2013-09 11.4186/          the September 2013 client — the primary subject
│   ├── acclient.exe          not included — user-provided; 4,837,376 bytes, MD5 2e30cd620b26f9787b4e6a6257a9e581
│   ├── acclient.pdb          not included — user-provided; original Turbine debug symbols
│   ├── acclient.c            Hex-Rays decompilation
│   ├── acclient.h            IDA type library
│   ├── acclient 6.95.16808.c alternate decompilation, useful for cross-checking
│   ├── docs/                 subsystem reports
│   └── acclient-src/         the decompilation split into browsable files
├── 2015-10 11.6096/          the 2015 client
│   ├── acclient.exe          not included — user-provided; 4,841,472 bytes, MD5 116d9a66a70b6af449dc3a28d82f2f6d
│   ├── acclient.c            name-stripped decompilation (sub_XXXXXX == real VA)
│   ├── acclient 6.6.14.605 Diffed.c   names ported by BinDiff (imperfect)
│   └── docs/                 reports specific to this build
├── tools/                    the binary-diff tooling and the 2013 → 2015 map scripts
└── CLAUDE.md                 working context for picking this up again
```

**The `acclient.exe` binaries and `acclient.pdb` are not included in this
repository.** They are excluded via `.gitignore` and must be user-provided. To
reproduce or extend the analysis, supply your own copies at the paths shown
above; the sizes and MD5s let you verify you have the exact builds these
documents describe. The decompilations, docs and tools are all still usable for
reading without them.

**There is no PDB for the 2015 build.** Every 11.6096 address in these documents
was derived by matching function bytes against the 11.4186 binary, which does
have symbols.

---

## Reports

Start with **[`2013-09 11.4186/docs/00-architecture.md`](2013-09%2011.4186/docs/00-architecture.md)**,
which ties the subsystem reports together.

| Document | Subject |
|---|---|
| `docs/01-physics.md` … `09-audio.md` | physics, networking, object model, combat and magic, UI, rendering, DAT resources, client core, audio |
| `docs/10-crypto-obfuscation.md` | every encryption, hash, PRNG, checksum and encoding, with reproducible formulas |
| `docs/11-memory-leak-investigation.md` | the memory-leak defect report |
| `docs/16-memory-attribution.md` | what the game world costs in memory, sized from the DAT files and captures |
| `../2015-10 11.6096/docs/12-memory-leak-2015.md` | the same defects in the 2015 build, with patch addresses |
| `../2015-10 11.6096/docs/13-client-differences-2013-vs-2015.md` | what changed between the builds |
| `../2015-10 11.6096/docs/14-command-line-arguments.md` | all 16 command-line arguments |
| `../2015-10 11.6096/docs/15-graphics-and-media-stack.md` | Direct3D 9, DirectSound, DirectInput, D3DX, Intel JPEG |
| `VERIFICATION-2026-11-28.md` | the second, independent verification pass: every correction, with what was and was not re-checked |

### Headline findings

- **The two builds are over 99.5% identical.** Once relocations are accounted
  for, only **46 functions of 32 bytes or more changed**, and all 46 are
  enumerated. Below that size, 117 pairs of per-object initializers also changed
  (network data-rate constants), exactly eight functions are new, and two
  physics functions changed only a data reference (they read a different timer),
  which a relocation-masked diff cannot see.
  Cryptography, the DAT format, rendering, the UI framework and object
  maintenance have **zero** changed functions.
- **Four memory leaks**, ranked with per-event costs. The dominant one —
  `Palette::makeModifiedPalette` over-referencing every manufactured palette by
  one, stranding 8,264 bytes per object appearance applied — was reported
  publicly by someone else. It is independently verified here.
  - **The obvious six-byte fix is unsafe.** The leak currently masks a double
    free in `releasePalette`. Remove the leak and that double free runs on
    ordinary object teardown, because the references held by a part's copied
    surfaces are released last, through `releasePalette`.
  - The safe patch is fifteen bytes at three sites.
- **The client never gives system RAM back under memory pressure.** Textures
  keep a system-memory copy between device resets, recoloured surfaces
  never share a texture, and DAT freelists retain fully loaded objects (as a
  working cache). `CLAUDE.md` lists the exact preference names and values.
- **The game world is about 150 MB of a typical client at default settings**,
  sized from the DAT files and retail captures (doc 16). Merged terrain textures
  and per-object recoloured textures are nearly all of it. Landscape and
  environment texture detail are the levers; draw distance barely matters,
  because objects exist only in the nine landblocks around the player.
- **Running many clients works by default, with one patch.** The single-instance
  check must be patched out; after that, every DAT is opened read-only and
  shareable. Background clients are already throttled to about 10 fps.
- **The 2015 changes are one content patch**: an Enlightenment progression stat,
  PK-damage and Overpower ratings, a "Hear PK Deaths" chat filter, two new
  network opcodes, six emote types and four motion commands — plus a set of
  raised capacity limits.
- **Command IDs at ordinal `0x10F` and above shifted by +3** between the builds.
  This breaks tools built against pre-2015 references. The client decodes
  motion commands from the wire through the same tables, so it also changes
  what wire ordinals mean. Two data constants also changed silently: the
  PvP elemental modifier doubled from 0.25 to 0.5, and the network data-rate
  limits were raised. (Corrected 2026-11-28: the shift was previously described
  as the only constant that changed meaning.)

---

## The source tree

`2013-09 11.4186/acclient-src/` is `acclient.c` reorganised **along Turbine's
original library structure**, reconstructed from the PDB's module records — so
`CObjectMaint::DeleteObject` lives in
`acclient-src/src/PORTAL/cobject/CObjMaint.c` because that is literally where it
was compiled from. Every function keeps its original `acclient.c` line number, so
citations resolve in either copy. There is a Visual Studio browsing solution.

It does **not** compile, and cannot be made to. See its README.

---

## This work was done with AI

**These documents were produced by Claude (Anthropic) working interactively with
the repository owner**, over a single long session: reading the binaries and
decompilations, writing and running analysis scripts, and drafting the reports.
Some breadth work was delegated to parallel sub-agents whose findings were then
verified.

That has consequences you should know about before relying on any of it.

**What was done to make it trustworthy.** Findings are cited to `file:line` or to
a virtual address so they can be re-checked. Claims about the 2015 build are
grounded in the binary rather than in decompiler output, because the two
decompilations available for it disagree and one has machine-ported names that
are demonstrably wrong in places. Several conclusions were reached by two
independent methods. Where a sub-agent's finding conflicted with the binary, the
binary was followed.

**What went wrong along the way, and was corrected.** The reports themselves
record this, and the pattern is worth knowing: two fabricated identifiers, two
false universal negatives, an inverted vtable label, a wrong section-mapping
claim, three type declarations that existed only inside string literals, and a
binary-diff figure that moved from 40.2% to 0.41% across five successive
methods. Each was caught by re-checking against the binary. Assume there are
more that were not caught.

**A second, independent pass (2026-11-28) found more.** About 1,650 claims were
re-checked against the binaries, and roughly 85–90% stood as written. The
substantive errors include:

- an argument that the six-byte palette patch was safe on the hot path;
- a recommended single-instance patch that would leave every extra client stuck
  on a message box;
- an externally reported leak recorded as confirmed that is not a leak;
- the claim that DAT freelists hold empty shells;
- several counts done as text matches.

All are corrected in place and marked "(Corrected 2026-11-28)". The record is in
`VERIFICATION-2026-11-28.md`.

**A third pass the same day, by a different model, reviewed the second.** Its
major conclusions held, including the palette analysis, which the third pass
tried and failed to break. But eleven of the second pass's own statements were
wrong, among them a DAT "hang" that cannot happen and a sound-probability "bug"
that is not one. In nine of the eleven, every component had been read correctly
and the consequence was drawn without checking the last link. Sampling 232
claims that no pass had flagged found one error. Third-pass changes are marked
"third pass" and recorded in Part 2 of the same file. Treat that as the pattern:
each pass finds what the previous one got wrong, and none has been the last.

**How to treat it.** The addresses, byte patterns and disassembly excerpts are
mechanically derived and are the strongest material here. Prose interpretation —
why something was done, what a subsystem is *for* — is weaker and occasionally
speculative; where it is, the text says so. **Verify anything before you patch
against it.** The scripts in `tools/` exist so you can.

---

## Third-party references used

- `github.com/ACClientLib/ACProtocol` — community protocol definitions. Used to
  cross-check opcodes and to name recovered property IDs; **19 of 19** property
  IDs and **9 of 9** opcodes matched. Its client-side enums (`Command`,
  `EmoteType`, `EmoteCategory`, `GameEvent`) describe the 2013 client and
  disagree with 2015 in documented ways — see
  `2013-09 11.4186/acclient-src/reference/README.md`.
- `github.com/eriknihlen/ac-eor-palette-leak-fix` — the palette leak report,
  verified here and extended.

---

## Tooling

`tools/binary_diff.py` implements the relocation-exact comparison, with the four
methods that gave wrong answers documented in its header so nobody repeats them.
It masks every relocated operand, so it cannot see a function whose only change
is *which* global it references; two such functions exist (see doc 13).
`tools/relnorm.py` parses the PE relocation table.
`tools/pdb_symbols_11.4186.pkl` is the parsed 11.4186 PDB — 39,948 function
symbols with addresses, lengths and owning `.obj`.
`tools/refmap/` holds the scripts that built the whole-image 2013 → 2015
function map used to correct the symbol-transplant table. They are working
scripts, kept so the map can be regenerated; `tools/refmap/README.md` gives the
run order.
`tools/pcap_header_flags.py` counts packet-header flags by direction over a
folder of packet captures, for checking claims about what goes on the wire.
`tools/memattr/` parses the DAT files and replays the captures to produce the
memory accounting in doc 16.

Requires `python3` and `objdump`. No third-party packages.
