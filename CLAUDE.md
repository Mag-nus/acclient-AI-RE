# Working context

Notes for whoever — human or model — picks this up next. The user-facing
overview is in `README.md`; this file is the operational side: what is
established, what to distrust, and what is still open.

---

## Ground rules that were established during the work

These came out of real mistakes. Follow them.

**The binary is the authority.** Above the decompilations, above the PDB names,
above any community reference. Two decompilations of the 2015 client exist and
they disagree; one has BinDiff-ported names that are demonstrably wrong in
several places (`PlayerModule::DisplayDateOfBirth` is actually the new
HearPKDeaths getter; `CM_Magic::DispatchUI_PurgeBadEnchantments` is a string
dispatcher). Verify with `objdump` before asserting.

**Do not assert a type you cannot evidence.** `_UNKNOWN` is left undefined in
`2013-09 11.4186/acclient-src/include/defs.h` on purpose — typedef'ing it to `int` would assert a
size that is not known and propagate the guess. When a type is needed, recover it
from the binary: spacing between adjacent symbols gives array extents, the bytes
give scalar values.

**Count code uses, not text matches.** Three declarations survived an earlier
audit only because they appear inside string literals (`"Not an int64."`). Strip
comments and string/char literals before counting.

**A rigorous negative is a result.** "The D3D layer is clean, here is the
complete enumeration that shows it" is worth as much as a finding, and was asked
for explicitly. Do not pad reports with speculation.

**Say what was not checked.** Coverage limits are stated in the documents on
purpose; keep doing that.

---

## The binaries

**Not in the repository.** The `.exe`s and the PDB are excluded via
`.gitignore`; the user provides them locally at
`2013-09 11.4186/acclient.exe`, `2013-09 11.4186/acclient.pdb` and
`2015-10 11.6096/acclient.exe`. Verify against the hashes below before trusting
any byte-level work, and do not assume they are present in a fresh checkout.

| | 11.4186 | 11.6096 |
|---|---|---|
| Size | 4,837,376 | 4,841,472 |
| MD5 | `2e30cd620b26f9787b4e6a6257a9e581` | `116d9a66a70b6af449dc3a28d82f2f6d` |
| SHA-256 (2015) | — | `bca95bbebed4b9ed1ff09d0da83144e2fc4208f63ad7ada5cb47c3ca207ccba9` |
| Linked | 2013-09-06 | 2015-06-12 |
| PDB | **yes**, 29.6 MB | **none** |
| Build root | `d:\ac1_sep13\` | `d:\ac1_acxp\` |
| ImageBase | `0x00400000`, **no ASLR** (`DllCharacteristics` = 0) | same |
| LARGE_ADDRESS_AWARE | **set** — 4 GB on 64-bit Windows, not 2 GB | set |

`file offset == RVA` for `.text`, `.rdata` and `.data` **only**. `.data1`,
`.rsrc` and `.reloc` are shifted by −0xCF000 because `.data` has a large BSS
tail. An early draft got this wrong.

---

## Binary diffing — use the tool, not intuition

`tools/binary_diff.py`. Its header documents four methods that gave wrong
answers (80.7%, 2.7%, 40.2%, 0.84% "changed") before the correct one (0.41%).
The failure mode in every case was guessing which bytes are operands.

**Correct method:** parse `.reloc` for `IMAGE_REL_BASED_HIGHLOW` entries — that
is authoritative about which dwords are addresses — and take instruction
boundaries from `objdump`, not a byte walker, to mask `call`/`jmp`/`jcc` rel32.

Answer: **46 functions changed; over 99.5% identical**, all 46
enumerated in `2015-10 11.6096/docs/13-client-differences-2013-vs-2015.md` §5.

> **The committed tool did not reproduce that until 2026-07-28.** It printed 484
> changed. Two bugs: `find_in` declared CHANGED whenever the longest unmasked
> run was under 5 bytes (killing 6-byte `jmp [IAT]` thunks), and relocations were
> masked only *inside* objdump-decoded instructions, so they leaked through
> wherever objdump desynced on embedded data. Both are fixed; the tool now prints
> exactly the 46, matching an independent re-derivation function-for-function.
> Three rules that fell out and are worth keeping: mask reloc dwords straight
> from `.reloc` over the whole function range and never gate that on a
> disassembler; run `objdump` **per function** (a slice starting at the entry is
> correctly phased — a whole-`.text` sweep desyncs and mis-masks everything after
> the first embedded data, which produced a wrong 228); and for a body not found
> verbatim, accept a match anywhere in a window around the mapped address before
> calling it changed.
>
> **Denominator caveat.** The 46 is exact. The *population* is not: "11,127"
> reproduces under no counting rule — measured 20,271 distinct `(VA,len)` procs
> ≥32 B, 21,287 with names, 10,183 distinct bodies after COMDAT folding, 12,798
> distinct names. Quote "46 changed, >99.5% identical" and nothing more precise.

Durable assets: `tools/relnorm.py`, `tools/binary_diff.py`,
`tools/pdb_symbols_11.4186.pkl` (39,948 function symbols with address, length
and owning `.obj`). Everything else from the original session lived in a
`/tmp` scratchpad and is gone.

---

## Known-good anchor addresses

Useful for re-orienting quickly.

| Symbol | 11.4186 | 11.6096 |
|---|---|---|
| `CObjectMaint::DeleteObject(uint)` | `0x005084D0` | `0x00508FA0` |
| `CObjectMaint::DestroyObjects` | `0x00508C30` | `0x00509700` |
| `ACCWeenieObject::ObjectBeingDeleted` | `0x0058E4D0` | `0x0058F300` |
| `Palette::makeModifiedPalette` (A / B) | `0x0053E280` / `0x0053E3C0` | `0x0053EFE0` / `0x0053F120` |
| `Palette::releasePalette` | `0x0053DFB0` | `0x0053ED10` |
| `DBObj::DBObj` (sets refcount = 1 at +0x24) | `0x004151C0` | `0x00415460` |
| `APIManager::Init` (ACPlugin loader) | `0x0055A2C0` | `0x0055AF00` |
| `Device::Init` | `0x0043B820` | `0x0043BA60` |
| `D3DPolyRender::Startup` | `0x0059E9F0` | `0x0059FB00` |
| Code cave (`DwExceptionFilter`, dead) | `0x006B5820`, 1292 B | `0x006B6760` |

`ACCWeenieObject` vtables: the one at `object+0` is `0x007E3EA0` (2013) /
`0x007E4F70` (2015) and its **slot 1 is `ObjectBeingDeleted`**. The table at
`object+0xC` is the `NoticeRegistrar` sub-object; calling its slot 1 invokes
`RegisterNoticeHandler` and will not do what you want. An early draft had these
labels inverted.

---

## Open threads

**Untested at runtime.** Nothing here has been executed. Two patches are
designed but unverified:

- The 15-byte palette fix (two `inc` sites plus the second `delete` in
  `releasePalette`). The earlier puzzle — why the published six-byte version
  runs stably across 15 clients when `releasePalette` double-frees — is
  resolved in `12-memory-leak-2015.md` §0b. On the hot teardown path
  `CPartArray::Destroy` calls `DestroyPals` before `DestroyParts`, so
  `releasePalette` only takes the count 2→1 and the final release goes through
  `DBObj::Release`, which frees once. The double-free is reachable only on cold
  paths (`DoObjDescChangesFromDefault`, `~ClientCharGenState`); the third site
  closes it. Separately, `PalShift::MakeNewSurface` never releases its factory
  reference, so that path leaks with or without either patch — documented in
  doc 12, unfixed.
- The borderless-fullscreen patch at `0x0043B9C7` / `0x0043BC07`. The window is
  centred and `GetSystemMetrics` adjustments may still apply under `WS_POPUP`,
  so sizing needs checking.

**Decoded (2026-07-28).** The jump tables in
`ClientCommunicationSystem::HandleFailureEvent` (`0x00571990`) and
`UIQueueManager::ProcessNetBlobData` (`0x0055B000`) are now fully decoded, so the
`WeenieError` and S2C-opcode comparisons against ACProtocol are **exhaustive**.
Results are in `2013-09 11.4186/acclient-src/reference/`:
`failure_events_11.4186.tsv` (344 rows) and `s2c_dispatch_11.4186.tsv` (168 rows).

Neither function has *one* table — MSVC compiled each sparse switch into a
binary-search chain of range tables plus discrete `je` cases:

| | ranges | discrete `je` | total cases | default target |
|---|---|---|---|---|
| `HandleFailureEvent` | 6 (3 byte-indexed) | 5 | **344** (339 from tables) | `0x0057544A` |
| `ProcessNetBlobData` | 7 (all byte-indexed) | 6 | **168** (162 from tables) | `0x0055CA5C` |

Correcting two figures this file previously carried: the 339 was the
table-only count and missed the 5 discrete cases; and `ProcessNetBlobData`
dispatches **168** message IDs, not 164.

What the comparison shows:

- **Every one of the 344 failure codes and all 168 opcodes maps to a named
  ACProtocol entry — zero undocumented.**
- Failure codes: 233 are `WeenieError`, 111 are `WeenieErrorWithString`. The
  client handles **all 113** `WeenieErrorWithString` values and 233 of 369
  `WeenieError`; the 136 unhandled are server-internal codes (`NoMem`,
  `BadParam`, `SegV`, …), 55 of them below `0x100`. Client span is
  `0x17`–`0x593`; ACProtocol's `0x594 ContractError` sits one past the last
  table entry.
- Opcodes: 99 `GameEvent` + 69 `S2CMessage`. **Only one `GameEvent` is never
  dispatched — `0x1C8 Allegiance_AllegianceUpdateDone`.**
- `0x46A` and `0x528` appear in *both* error enums under different names
  (`TradeAiDoesntWant`/`DoesntKnowWhatToDoWithThat`,
  `FellowshipIsLocked`/`YouCannotOpenLockedFellowship`) — an ACProtocol
  ambiguity, not a client one.

Corroboration: for the 339 codes carrying both a name and a literal message,
**94% share a word between the ACProtocol name and the client's own message
string** (`YouAreTooTiredToDoThat` ↔ "You are too tired to do that!"), which is
independent agreement between the community reference and the binary. Decoding
was validated against six handlers documented elsewhere in these reports
(`0xEA60`→`DispatchUI_Environs`, `0x2EB`, `0x147`, `0x312`, `0x2C7`, `0x13`);
all six resolve correctly.

Three failure cases (`0x24`, `0x48`, `0x49`) display runtime-initialised
`.data` string objects rather than literals, and two (`0x4DE`, `0x4DF`) build
their text from the event payload — so those five have no fixed message.

**Done as a table, deliberately not as a source tree (2026-07-28).** 11.6096 has
no PDB, so its decompilation is entirely `sub_XXXXXX` with no module information.
The name-and-module transplant now exists as
`2015-10 11.6096/docs/symbol_transplant_11.6096.tsv` — one row per 11.6096
function, 36,087 rows:

| | |
|---|---|
| named from the 11.4186 PDB | **34,562** (95.8%) |
| unmapped (no 11.4186 counterpart) | 1,525 |
| ambiguous, COMDAT-folded | 76 (`alt_names` lists the rival names) |

Confidence is recorded per row, not assumed:

- `exact` (9,520) — the relocation-normalised body occurs exactly once in
  11.6096 `.text`; unambiguous, and these fix the address map
- `verified` (23,783) — placed by that map, then the normalised bodies compared
  equal at the predicted address
- `predicted` (1,259) — placed by the map onto a real 11.6096 function entry but
  the bodies do not compare equal: mostly tiny relocation-dense CRT thunks where
  masking is imprecise, plus the 46 genuinely changed functions

So **33,303 of the 34,562 names are byte-confirmed**, not inferred from position
alone. Two guards worth keeping if this is ever regenerated: every placement had
to land on a real function entry in the 11.6096 decompilation (that list comes
from Hex-Rays, so it is an independent check), and 226 `exact` matches that
landed somewhere that is *not* a function entry were dropped rather than snapped
to the nearest one. All 11 known 11.6096 anchors above resolve to the correct
name and owning `.obj`.

A full 11.6096 source tree was generated from this and then **discarded on
request** — the table is wanted, the mirrored tree is not. Do not regenerate the
tree; if it is ever needed, the mapping table plus the 2013
`split_acclient.py` is all that is required.

**Partially done.** 25 named globals in `acclient_data.h` are typed `_UNKNOWN`;
about a third were recovered by reading bytes and measuring symbol spacing. The
rest are unresolved.

**Untapped, and the biggest remaining asset.** The PDB carries ~1.83 MB of C11
line records and **730 distinct `.cpp` source paths** (not 1,460 — that figure
was a doubled count), giving VA → real `file:line`. `pdb_symbols_11.4186.pkl`
does not capture it — only `mods`/`procs`/`pubs`/`sections`. Extracting it would
beat the current `.obj` granularity: true source filenames, and visibility into
what was inlined from which header.

---

## Memory footprint — the accounting (2026-07-28)

Done statically, for the 15-client use case. What it is *not*: the static image
is only 5.4 MB (`SizeOfImage` 5,685,248, of which 845,780 is `.data` BSS); the
single 100 MB `VirtualAlloc` is `MEM_RESERVE` only *and* gated on a debug flag
cleared at startup, so it costs nothing; the largest fixed allocation anywhere is
`BTree::CreateTree` at 173,604 B. So essentially all of 550–650 MB is dynamic.

**The structural finding: nothing responds to system-memory pressure.** The only
reclaim path is `SceneTool::PurgeOldGraphicsResources`, at most every 5 s and
only if `RenderDeviceD3D::IsAvailableVideoMemoryLow` — which returns false
whenever total VRAM ≥ 12 MB, available ≥ 24 MB, *and* available ≥ ¼ of total. On
a modern card that is permanently false and the purge never fires at all. Even
when it does, `m_bIsThrashable` defaults to 0 so most resources are ineligible,
and `PurgeResource` only sets `m_bIsLost = 1` — the object stays in
`s_Resources` and only the D3D-side payload is released. A steady 550–650 MB is
therefore expected behaviour, not a leak: what the client loads, it keeps.

Levers, ranked: the **palette leak** (~19.8 MB/hr/client — across 15 clients
~297 MB/hr aggregate, the largest recoverable amount, and the 15-byte fix is
already designed); then **draw distance**, where `mid_width = 2·mid_radius + 1`
and preset radii are 3/5/8/11/15, so resident blocks go 961 at r=15 versus 289 at
r=8 — the block structures are cheap (`CLandBlock` 304 B, `CLandBlockInfo` 96 B,
~285 KB even at max) but they pin the distinct textures and meshes that nothing
ever evicts. Freelist caps are not a lever (see User context).

**Measurement point:** the client already tracks `g_nTotalTextureRemoteBytes` and
`g_nTotalSurfaceRemoteBytes`, and `ProfilerUI::Render` is the sole
`GlobalMemoryStatus` caller and prints a "Memory Counters" block.

**Limit:** the dominant consumer is DAT-loaded texture/mesh payload, which cannot
be sized without the DAT files. The ceiling and the knobs are established; a
precise attribution of the 550–650 MB is not.

---

## Single-instance enforcement is live — relevant to multi-boxing

`Client::Init` dispatches `Client::IsAlreadyRunning` through vtable slot `+0x80`;
it does `CreateSemaphoreA(NULL, 0, 1, "Empyrean Client")` and checks
`GetLastError() == 183`. On a hit `Init` branches to `xor al,al; ret 0xc` — the
same failure return every other failed init step uses. **The retail client
refuses to start a second instance.** Running ~15 therefore depends on patching
this out. Verified in both builds:

| Build | VA | file offset | bytes | patch |
|---|---|---|---|---|
| 11.4186 | `0x00411E4A` | `0x011E4A` | `75 6C` | → `90 90` |
| 11.6096 | `0x004121AA` | `0x0121AA` | `75 6C` | → `90 90` |

Alternatively patch `IsAlreadyRunning` itself (`0x00411F40` / `0x004122A0`) to
`32 C0 C3` (`xor al,al; ret`), which also avoids creating the named semaphore —
marginally cleaner with 15 processes. Static analysis only; untested at runtime.

---

## Verification status

All fifteen analysis documents were re-verified against the binaries in
2026-07-27/28. They held up: every reproducible formula and load-bearing
conclusion checked out. The recurring defect was citation drift (line numbers off
by a few) plus stale cross-document summaries, all since corrected. Substantive
fixes made at the time are listed in the git history around that date.

Two leaks reported externally were then checked (`11-…md` §4b): **leak 6
confirmed** (inventory icon pool trimmed only while its panel is visible), **leak
5 retracted** — the `PurgeResource` stub, the vtable census and the flag-and-skip
loop are all real, but neither named class reaches that path, so it is recorded
as a worked negative. Do not patch those vtables on the strength of the original
report.

**Two lessons from that pass, both of which produced wrong answers before being
caught.** Verify a *mechanism end to end*, not just its components — leak 5's
parts were all real and the conclusion was still false. And plain per-line `grep`
gives false negatives on this repo's prose, because phrases wrap across lines;
normalise newlines first. Both errors were caught only by re-checking.

---

## User context

The user runs **roughly 15 clients concurrently** and cares about memory
footprint (observed 550–650 MB each) more than visuals or frame rate. That
framing matters for prioritisation: the palette leak (~19 MB/hr/client) and draw
distance are the levers that matter; Direct3D 11 migration is not, and was
assessed and advised against for their purposes.

**Correcting an earlier version of this note: DAT freelist caps are *not* a
lever.** They were listed here alongside the other two. Measured: 67
registrations, Σideal 1,336 / Σmax 3,988 objects, and these are *freelists* —
dead object shells held for reuse, payloads already released, on the order of
hundreds of KB against 550–650 MB. Tuning them buys nothing. See the footprint
accounting above.

They push back on unsupported claims and asked explicitly for type assumptions to
be removed rather than papered over. Match that standard.

---

## Environment notes

`python3` and `objdump` are available. **No `capstone`, no `pip`.** Disassemble
with:

```
objdump -D -b binary -m i386 -M intel --adjust-vma=0xVA slice.bin
```

Beware `objdump` output formatting when pattern-matching: `call   0x5de034` has
multiple spaces, so `t.startswith('call 0x')` silently fails. This produced a
false "this function makes no calls" conclusion once. Normalise whitespace first.

Paths contain spaces — quote them.
