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
That figure is for functions of **32 bytes or more**. The tool excludes smaller
ones, and **234 of those also changed**: 117 pairs of per-`.obj` initializers that
set `LOWEST_DATA_RATE` 0x400 → 0xFD0 and `HIGHEST_DATA_RATE` 0x7FFF → 0x80000
(e.g. 11.4186 `0x6C2C70` vs 11.6096 `0x6C3B40`). Data-only changes are invisible
to the code diff too, notably `CombatSystem::ElementalModPKModifier` 0.25 → 0.5.
At least six functions are new in 2015. See doc 13 (corrected 2026-11-28).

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
> (2026-11-28: one audit proposed that 11,127 is the number of distinct PDB
> functions ≥ 8 B whose body is unique in 11.6096. **On re-check that did not
> reproduce**: the counts were 11,252 with objdump masking and 11,146 with
> relnorm, and the nearest was 11,124 at ≥ 12 B. So 11,127 remains unexplained.
> The 10,183 re-measured as 10,181.)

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

- **The 15-byte palette fix** (two `inc` sites plus the second `delete` in
  `releasePalette`). **The six-byte version is unsafe.**
  - Every palettized surface holds its own palette reference, and
    `~CPhysicsPart` drops `shiftPal` (through `DBObj::Release`) *before*
    `RestoreSurfaces` releases the surfaces.
  - So with the increments removed, the last reference normally dies in
    `CSurface::Destroy` → `releasePalette`, and is freed twice. That happens on
    ordinary object teardown, on every `0xF625` ObjDescEvent, and in PalShift
    cleanup.
  - Why the six-byte version is *reported* stable across 15 clients is
    **unexplained** statically.
  - The 15-byte patch is re-verified safe: bytes, branch targets, stack balance
    and every reference holder.
  - The `PalShift` path is balanced once the increment is gone (its cleanup
    releases twice).
  - The global-palette double delete in `releasePalette` is dead code.
  - Full trace: `12-memory-leak-2015.md` §0b. (Corrected 2026-11-28. A same-day
    edit had called this "resolved" on a release-ordering argument that missed
    the per-surface references.)
- **The borderless-fullscreen patch** at `0x0043B9C7` / `0x0043BC07`. The site
  holds `f6 da 1b d2 81 e2 00 00 ca 80 81 c2 00 00 00 82` in both builds. The
  replacement bytes were never recorded.
  - Padding and centring are keyed on the `bWindowed` byte (`0x43B9FB`), not on
    the style, so under `WS_POPUP` the client area is offset by the frame.
  - **`Device::ChangePresentation`** (`0x43A333` / `0x43A573`) **re-applies the
    original style on every presentation change**: Alt+Enter, preference
    changes, `ForceDisplayResolution`. So a patch at this site alone is undone.
    It needs a matching change there.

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
  `WeenieError`.
  - Of the 136 unhandled, 55 are below `0x100`. Many are server-internal
    (`NoMem`, `BadParam`, `SegV`, …), but **many are ordinary gameplay codes**:
    Trade* `0x44C`–`0x45B`, `LevelTooLow`, `SkillTooLow`,
    `FellowshipDeclined`/`Timeout`, `CantCrouchInCombat`, `HouseAlreadyOwned`.
    (Corrected 2026-11-28: this previously called all 136 server-internal.)
  - Five codes (`0x23`, `0x36`, `0x3E`, `0x43`, `0x3F7`) are also acted on
    *before* the switch, at `0x5719BE`: they abort a repeating attack.

  Client span is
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

Three failure cases (`0x24`, `0x48`, `0x49`) display `.data` string objects
rather than literals. Those *do* have fixed text, set by static initialisers:
for example `_E143_7` at `0x7095A0` builds "You can't jump from this position"
into `0x870888`.

The codes with **no fixed message** are:
- `0x4DE` and `0x4DF`, built from the payload;
- `0x55A`, a bare `"%s\n"` of the payload;
- `0x55E`, the payload only;
- `0x4B8`–`0x4BA`, which only call `SendNotice_AbuseReportResponse` and show
  no text.

(Corrected 2026-11-28: this previously listed `0x24`/`0x48`/`0x49` plus
`0x4DE`/`0x4DF` as "those five".) Four rows in `failure_events_11.4186.tsv` were
wrong for the same reason and have been fixed: the generator had taken the next
string `push` past the handler's `jmp`.

**Done as a table, deliberately not as a source tree (2026-07-28).** 11.6096 has
no PDB, so its decompilation is entirely `sub_XXXXXX` with no module information.
The name-and-module transplant now exists as
`2015-10 11.6096/docs/symbol_transplant_11.6096.tsv` — one row per 11.6096
function, 36,087 rows:

| | |
|---|---|
| named from the 11.4186 PDB | **34,562** (95.8%) |
| unmapped | 1,525 |
| ambiguous | 76 (`alt_names` lists the rival names) |

Confidence is recorded per row, not assumed:

- `exact` (9,520) — the relocation-normalised body occurs exactly once in
  11.6096 `.text`; unambiguous, and these fix the address map
- `verified` (23,783) — placed by that map, then the normalised bodies compared
  equal at the predicted address
- `predicted` (1,259) — placed by the map onto a real 11.6096 function entry but
  the bodies do not compare equal

So **33,303 of the 34,562 names are byte-confirmed**, not inferred from position
alone.

**Measured error rates** (2026-11-28, stratified sample plus whole-table checks):

| Class | Error rate | Notes |
|---|---|---|
| `exact` | ≈ 0% | |
| `verified` | ≈ 2% | almost all in compiler-generated `$E` initializer rows, which pair the wrong string; ≈ 0.1% outside `$E` |
| `predicted` | **≈ 60%** | ≈ 17% outside `$E`; treat it as a hint only |
| `unmapped` | — | **not** "no counterpart": ≥ 467 match a named PDB function, 758 match unsymbolled 2013 code, only 46 match nothing |
| ambiguous | — | **not** COMDAT folds: every alt body differs, so these are placement collisions |

Only 35 of the 46 changed functions have a correct row: 9 are unmapped, and
`0x5B7F80` is labelled `AllegianceHierarchy::Add` but is a new 2015 helper (the
real `Add` is `0x5B7FD0`). 61.6% of named rows are `$E` initializers.
(Corrected 2026-11-28: this section previously described `predicted` as mostly
CRT thunks plus the 46, `unmapped` as "no 11.4186 counterpart", and the 76 as
COMDAT-folded.) Two guards worth keeping if this is ever regenerated: every placement had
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

**The structural finding: nothing responds to system-memory pressure.**

The main reclaim path is `SceneTool::PurgeOldGraphicsResources`. It runs at most
every 5 s, and only if `RenderDeviceD3D::IsAvailableVideoMemoryLow` returns
true. That function returns false whenever "total" ≥ 12 MB, available ≥ 24 MB,
*and* available ≥ ¼ of "total". "Total" is `GetAvailableTextureMem` sampled at
device creation and reset, not true VRAM. On a modern card this is expected to
be permanently false, so the purge never fires; that is a static inference, not
measured.

Even when the purge does fire, `m_bIsThrashable` defaults to 0, so most
resources are ineligible. `PurgeResource` only sets `m_bIsLost = 1`: the object
stays in `s_Resources`, and only the D3D-side payload is released.

Two other reclaim paths exist, and both are VRAM-only as well:
- `GraphicsResource::PurgeResources` runs on device reset and ignores the
  thrashable flag.
- `DiscardResourceBytes` is an LRU purge run on `D3DERR_OUTOFVIDEOMEMORY`.

(Corrected 2026-11-28: this previously said there was only one reclaim path.)

A steady 550–650 MB is therefore expected behaviour, not a leak: what the client
loads, it keeps.

**Where system RAM goes** (all verified 2026-11-28):
- **Every texture keeps a permanent `D3DPOOL_SYSTEMMEM` shadow**, created
  non-thrashable. `ImgTex::PurgeResource` never releases it.
- **Meshes are `D3DXMESH_MANAGED`**, so the D3D9 runtime holds a RAM copy of
  every VB/IB, on top of the `CGfxObj`'s own arrays.
- **DAT freelists keep full payloads.** `DBOCache::FreeObject` calls only vtable
  `+0x2C`, which is the `mov al,1; ret` stub `0x415200` for CGfxObj, ImgTex,
  CSurface, Palette, CSetup and RenderSurface. A freelisted object keeps its
  geometry and pixels, *and* the surfaces, textures and palettes it AddRef'd.

**Levers, ranked:**
1. **The palette leak**: ~19.8 MB/hr/client, about 297 MB/hr across 15 clients
   if all churn equally. It is the largest recoverable amount, and the 15-byte
   fix is designed.
2. **Texture detail**. `EnvironmentTextureDetail − 1` is a size shift applied
   before the shadow is created, so each step cuts both the RAM shadow and the
   VRAM copy about 4×. Landscape textures use `ImageShift` `{0,1,2,4,8}`.
3. **Draw distance**. `mid_width = 2·mid_radius + 1`, and the preference table
   (`0x7CA988` / `0x7CB740`) is **`{3,5,8,11,15,25}`**: "Extreme" is r=25. So
   resident blocks are 2,601 at r=25, 961 at r=15 and 289 at r=8. The block
   structures themselves are small, about 0.7 MB at r=8, 1.3 MB at r=15 and
   2.7 MB at r=25 including `InitPVArrays` cells, polygons and vertices. What
   matters is that they pin the distinct textures and meshes, which nothing
   evicts.
4. **Freelist ideal sizes**. In steady state each list holds about its ideal
   size: GfxObj 100, ImgTex 100, RenderSurface 100, CSurface 50, Palette 60.
   65 registrations, Σideal 1,304 / Σmax 3,956. This is unquantified without
   the DATs.

Not levers:
- **Turning sound off** in preferences: waves are still decoded and buffered.
- **The allocator**: there is no private heap (`HeapCreate` is not imported).
  Almost everything goes through MSVCR70 `operator new`; there are small
  `HeapAlloc`/`GlobalAlloc`/`LocalAlloc` uses.

(Corrected 2026-11-28. This section previously stopped draw distance at r=15,
put landblock memory at "~285 KB even at max", and said freelists are not a
lever.)

**Measurement point:** `ProfilerUI::Render` is the sole `GlobalMemoryStatus`
caller and prints a "Memory Counters" block. **Its ImgTex/D3DXMesh/Surfaces
fields (`0x8F1400`–`0x8F1438`) are never written, so they always read 0.**
`g_nTotalTextureRemoteBytes` is write-only, and counts SYSTEMMEM shadows as well
as VRAM. `UISurface::s_nBytesConsumed` (`0x837CD4`) tracks UI surface bytes but
is never read. Use an external tool for real numbers. (Corrected 2026-11-28.)

**Limit:** the dominant consumer is DAT-loaded texture/mesh payload, which cannot
be sized without the DAT files. The ceiling and the knobs are established; a
precise attribution of the 550–650 MB is not.

---

## Single-instance enforcement is live — relevant to multi-boxing

`Client::Init` dispatches `Client::IsAlreadyRunning` through vtable slot `+0x80`.
That function does `CreateSemaphoreA(NULL, 0, 1, "Empyrean Client")` and checks
`GetLastError() == 183`. **On a hit it shows a modal message box first**
(`PlatformString::DisplayString(0xCC)` at `0x411F95` → `DisplayFinalString` →
`MessageBoxW` at `0x43CE86`, `MB_ICONHAND|SETFOREGROUND|TOPMOST`) and *then*
returns true. `Init` then branches to `xor al,al; ret 0xc`, the same failure
return every other failed init step uses. **The retail client refuses to start a
second instance.** Running ~15 therefore depends on patching this out.

**Do not patch the `75 6C` in `Init`** (11.4186 `0x00411E4A`, 11.6096
`0x004121AA`). That only ignores the result after the message box, so every extra
client would block until OK is clicked. (Corrected 2026-11-28: this was
previously the recommended patch.) Use either of these instead, verified in both
builds:

| Patch | 11.4186 | 11.6096 | bytes |
|---|---|---|---|
| **Return "not running" immediately** (also skips creating the semaphore) | VA `0x00411F40` / file `0x011F40` | VA `0x004122A0` / file `0x0122A0` | `56 68 30` → `32 C0 C3` |
| Skip only the message-box branch | VA `0x00411F65` / file `0x011F65` | VA `0x004122C5` / file `0x0122C5` | `75 3A` → `EB 3A` |

Notes on the first patch:
- `IsAlreadyRunning` is thiscall with no stack arguments and a plain `ret`.
  `al = 0` means proceed, and `~Client` then skips `CloseHandle`.
- The `C3` lands on a relocated dword (`0x411F42` / `0x4122A2`). Rebase deltas
  are multiples of 0x10000, and there is no ASLR anyway, so the byte is never
  touched.

Static analysis only; untested at runtime.

**DAT sharing between instances.** `DiskDev::Open_File` always opens the DATs
with share mode `FILE_SHARE_READ`. It asks for `GENERIC_READ` only when the
read-only flag is set, and read+write otherwise. The flag defaults on. **`-rodat`
with any non-empty value turns it off**, and one read-write client then blocks
every later client from opening the DATs. Launch with no `-rodat`, or with a bare
`-rodat`. Log files are already multi-instance aware: `InstanceDiviner` probes named
mutexes `<exe>_N` and writes `acclient.log`, `acclient_2.log`, and so on.

---

## Verification status

All fifteen analysis documents were re-verified against the binaries in
2026-07-27/28. They held up: every reproducible formula and load-bearing
conclusion checked out. The recurring defect was citation drift (line numbers off
by a few) plus stale cross-document summaries, all since corrected. Substantive
fixes made at the time are listed in the git history around that date.

Two leaks reported externally were then checked (`11-…md` §4b). **Neither is a
leak:**
- **Leak 6.** The inventory icon pool is trimmed only while its panel is
  visible, but deleted items go to a reuse cache. The pool is bounded by its
  high-water mark, and the proposed patch frees nothing. Its second site would
  also break fixed-size lists. (Corrected 2026-11-28: this was recorded here as
  confirmed.)
- **Leak 5.** The `PurgeResource` stub is real and *is* reached: leaf
  RenderSurfaces are built for every icon, and device-reset purges ignore the
  thrashable flag. But a surface flagged lost still frees its buffers on
  destruction.

Do not patch those vtables or that pool on the strength of the original reports.

**Second full pass, 2026-11-28.** All fifteen documents, the reference tables,
the transplant table and this file were re-verified independently: about 1,650
claims, by parallel agents. About 45 of the load-bearing items were re-checked
directly by the coordinating session, and every one of those held.

Roughly 85–90% of claims stood as written. The recurring defects:
- counts done as text matches;
- 11.4186 addresses left unlabelled in 2015 documents;
- mechanisms verified in parts rather than end to end. The palette "resolution"
  was the costly instance.

Corrections are marked inline in each document with "(Corrected 2026-11-28)",
and the full record is `VERIFICATION-2026-11-28.md` at the repository root.

**The lessons repeat:**
- Count every reference holder before reasoning about which release is last.
- Check that a function given as "the" caller is not also reached through a
  vtable or an allocator tail-jump.
- When an agent reports a finding, re-check it in the binary before writing it
  down.

**Two lessons from that pass, both of which produced wrong answers before being
caught.** Verify a *mechanism end to end*, not just its components — leak 5's
parts were all real and the conclusion was still false. And plain per-line `grep`
gives false negatives on this repo's prose, because phrases wrap across lines;
normalise newlines first. Both errors were caught only by re-checking.

---

## User context

The user runs **roughly 15 clients concurrently** and cares about memory
footprint (observed 550–650 MB each) more than visuals or frame rate. That
framing matters for prioritisation. The levers that matter are the palette leak
(~19.8 MB/hr/client), texture detail, draw distance, and probably the DAT
freelist ideal sizes. Direct3D 11 migration is not one; it was assessed and
advised against for their purposes.

**DAT freelists *are* a candidate lever** (corrected 2026-11-28). An earlier
version of this note said they were not, calling them "dead object shells,
payloads already released, hundreds of KB". That was wrong: `FreeObject`'s
release slot is a stub for the main resource types, so freelisted objects keep
their full payload. The correct counts are 65 registrations, Σideal 1,304 /
Σmax 3,956. See the footprint accounting above.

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
