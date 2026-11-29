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
Exactly eight functions are new in 2015. See doc 13 (corrected 2026-11-28).

**The 46 counts functions whose *code* changed. Two more changed behaviour
through a data reference** (third pass, 2026-11-28):
`CPhysicsObj::track_object_collision` (`0x513F10` → `0x514A10`) and
`report_collision_end` (`0x514620` → `0x515120`) are byte-identical except that
they read `PhysicsTimer::curr_time` (`0x8EDE60`) in 2013 and `Timer::cur_time`
(`0x8379A8`) in 2015. Every relocation-masked diff misses this by construction.

**Tool limits worth knowing.** `binary_diff.py` masks *all* relocated dwords,
so a changed data-reference target is invisible, and its rel32 rule also zeroes
the disp32 of indirect calls such as `call [eax+0x80]` (2,586 sites), so a
changed virtual slot would be invisible too. A stricter rule (mask rel32 of
`E8`/`E9`/`0F 8x` only, then propagate a one-to-one map through every call
target, relocated operand and data pointer) still finds exactly 46, plus the two
above. To check a suspected data-reference change, compare each relocated
operand's target delta against its neighbours'.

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
and owning `.obj`), and `tools/refmap/` (the scripts that built the
2013 → 2015 reference map behind the symbol-table corrections; its README gives
the run order and says what was entered by hand), `tools/pcap_header_flags.py`,
and `tools/memattr/` (DAT parsers, the capture replay and the memory
accounting behind doc 16). Everything else lived in `/tmp` scratchpads and is
gone.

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
| Code cave (`DwExceptionFilter`, dead; holds 43 relocation fixups, see doc 12 §4.6) | `0x006B5820`, 1292 B | `0x006B6760` |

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
  - Every copied surface of a part that received the palette holds its own
    reference, and `~CPhysicsPart` drops `shiftPal` (through `DBObj::Release`)
    *before* `RestoreSurfaces` releases the surfaces. If no part matched, the
    `m_pals` slot is the sole holder and `DestroyPals` does the doubled delete
    itself, so the hazard does not depend on DAT content.
  - So with the increments removed, the last reference normally dies in
    `CSurface::Destroy` → `releasePalette`, and is freed twice. That happens on
    ordinary object teardown, on every `0xF625` ObjDescEvent, and in PalShift
    cleanup.
  - Why the six-byte version is *reported* stable across 15 clients is
    **unexplained** statically. Facts that bear on it: the second delete reads
    the vptr `~DBObj` left in the freed block and frees the 72-byte object again
    through MSVCR70 `operator delete`; the image is subsystem 4.0 with no
    load-config directory and imports neither `HeapSetInformation` nor
    `HeapCreate`. Those fit "the heap detects the second free and ignores it",
    but do not prove it.
  - The 15-byte patch is re-verified safe: bytes, branch targets, stack balance
    and every reference holder.
  - The `PalShift` path is balanced once the increment is gone (its cleanup
    releases twice).
  - The global-palette double delete in `releasePalette` is dead code.
  - Full trace: `12-memory-leak-2015.md` §0b. (Corrected 2026-11-28. A same-day
    edit had called this "resolved" on a release-ordering argument that missed
    the per-surface references. The third pass tried to falsify the corrected
    version and could not.)
- **The borderless-fullscreen patch** at `0x0043B9C7` / `0x0043BC07`. The site
  holds `f6 da 1b d2 81 e2 00 00 ca 80 81 c2 00 00 00 82` in both builds. The
  replacement bytes were never recorded.
  - Padding and centring are keyed on the `bWindowed` byte (`0x43B9FB` /
    `0x43BC3B`), not on the style. The window is therefore still sized with
    frame metrics; what that looks like under `WS_POPUP` is inference, not
    something the code shows.
  - **`Device::ChangePresentation`** (`0x43A333` / `0x43A573`) **re-applies the
    original style** on presentation changes: preference changes,
    `AllowFullScreenMode`, `ForceDisplayResolution`, and the console command
    `UpdatePresentation`. It builds the style at 11.4186 `0x43A337`–`0x43A33C`
    (`and eax,0x7F360000; add eax,0x12CA0000`). A patch at the `Device::Init`
    site alone is undone; this is the second site it needs.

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
  - Five codes (`0x23`, `0x36`, `0x3E`, `0x43`, `0x3F7`) are acted on *before*
    the switch, at `0x5719BE`: they abort a repeating attack, if a combat system
    exists and a repeat attack is in progress. `0x43` has no switch case, so
    that is all it does.
  - Opcode `0xA0` filters seven codes before `HandleFailureEvent` ever sees
    them: `0x1E, 0x2B, 0x3EF, 0x43E, 0x46A, 0x4CE, 0x4CF` (`0x55B37F`–`0x55B3C7`).

  Client span is
  `0x17`–`0x593`; ACProtocol's `0x594 ContractError` sits one past the last
  table entry.
- Opcodes: 99 `GameEvent` + 69 `S2CMessage`. **Only one `GameEvent` is never
  dispatched — `0x1C8 Allegiance_AllegianceUpdateDone`.**
- `0x46A` and `0x528` appear in *both* error enums under different names
  (`TradeAiDoesntWant`/`DoesntKnowWhatToDoWithThat`,
  `FellowshipIsLocked`/`YouCannotOpenLockedFellowship`) — an ACProtocol
  ambiguity, not a client one.

Corroboration: for the codes carrying both a name and a literal message (339 as
first measured; 337 with the corrected table),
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
wrong for the same reason and were fixed: the generator had taken the next
string `push` past the handler's `jmp`. The third pass then re-derived all 344
rows by following every handler to its exit and found 21 more that carried only
a fragment of a composed message (payload + literal). Those are fixed too, and
`%s` in the table now marks payload text consistently. In
`s2c_dispatch_11.4186.tsv`, 19 `handler_fn` cells that named the first callee
or a folded alias now name the real handler.

**Done as a table, deliberately not as a source tree (2026-07-28).** 11.6096 has
no PDB, so its decompilation is entirely `sub_XXXXXX` with no module information.
The name-and-module transplant now exists as
`2015-10 11.6096/docs/symbol_transplant_11.6096.tsv` — one row per 11.6096
function, 36,087 rows. Confidence is recorded per row, not assumed. **The table
was corrected in the third pass (2026-11-28)**, and its classes are now:

| Class | Rows | Meaning | Reliability |
|---|---|---|---|
| `exact` | 9,518 | the relocation-normalised body occurs exactly once in 11.6096 `.text` | 0 errors in a whole-table census |
| `exact-dataref` | 2 | as `exact`, but one relocated operand targets a different global in 11.6096: `CPhysicsObj::track_object_collision` and `report_collision_end` | the name is right; the behaviour changed |
| `verified` | 23,359 | placed by the address map, bodies compared equal | the 423 rows found wrong were moved to `mapped`; what is left agrees with the reference map |
| `predicted` | 463 | placed by the map, bodies do not compare equal | the address agrees with the reference map; mostly relocation-dense CRT thunks |
| `mapped` | 1,733 | corrected or newly named from a whole-image reference map (below) | 75-row sample re-checked by an independent method: all consistent |
| `mapped-changed` | 35 | counterpart identified, body changed between builds (10 of the 46, plus 25 data-rate initializers) | — |
| `mapped-public` | 810 | counterpart has only a mangled public symbol, which is given as the name; no module | — |
| `new` | 8 | the eight functions new in 11.6096 (three of these rows had carried a wrong 2013 name) | — |
| `unmapped` | 159 | 155 match unsymbolled 2013 code; 4 are IDA mid-function fragments that match nothing | — |

**How the reference map was built.** Both `.text` sections were cut at function
entries, each chunk normalised by zeroing `.reloc` dwords and `E8`/`E9`/`0F 8x`
rel32 only, and a one-to-one 2013 → 2015 map propagated from 12,530 unique-body
seeds through every call target, relocated operand and data pointer.
Propagation pairs 38,653 of the 38,672 2013 chunks. Eighteen more pairs were
entered by hand: seven equal-body chunks, and eleven chunks of functions among
the 46 that changed. Each of the eighteen lies between its mapped neighbours.
With those, the map covers all but one 2013 chunk (int3 padding) and all but
eight 2015 chunks (the eight new functions). The scripts are in `tools/refmap/`.
Re-run from the repository on 2026-11-28 they reproduce the map pair for pair,
and the corrected table agrees with it on every named row. That agreement is a
consistency check only, because the table was corrected from this map.

**Before the correction**, measured against that map: `exact` 0 / 9,520 wrong
(the two `exact-dataref` rows were among them and are correctly named);
`verified` 423 / 23,783 (1.8%), almost all compiler-generated `$E` initializers
paired with the wrong instance; `predicted` 786 / 1,259 (62.4%; 15% outside
`$E`). 1,516 of the 1,525 unmapped rows did have a counterpart: 1,361 with a
name (551 PDB procs, 810 public symbols only) and 155 unsymbolled. The 76
`alt_names` rows are placement collisions, not COMDAT folds: every alt body
differs.

Still true: 61.6% of the original named rows were `$E` initializers. 2,421 PDB
procs have no row at all, because their 11.6096 address is not a Hex-Rays
function entry (226 of them are the `exact` matches the original generator
dropped); they could be appended. Two guards worth keeping if this is ever regenerated:
every placement had to land on a real function entry in the 11.6096
decompilation (that list comes from Hex-Rays, so it is an independent check),
and matches that landed somewhere that is *not* a function entry were dropped
rather than snapped to the nearest one. All 11 known 11.6096 anchors above
resolve to the correct name and owning `.obj`.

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

**The game world's share is now sized** (2026-11-29, from the DAT files and
retail captures): `2013-09 11.4186/docs/16-memory-attribution.md`. At default
settings it is about 150 MB of system memory for a typical outdoor client (89 to
319 MB from the 10th to the 90th percentile of captured play) and about 49 MB in
a dungeon, with roughly as much again in Direct3D device copies. Merged terrain
textures and per-object recoloured textures are nearly all of it. The rest of an
observed 550–650 MB is not world content and was not sized: process baseline,
Direct3D runtime and driver, UI, sound, animation, heap overhead, injected
code, and the palette leak.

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

Two other reclaim paths exist. Neither responds to memory pressure:
- `DiscardResourceBytes` is an LRU purge run on `D3DERR_OUTOFVIDEOMEMORY`. It
  tests the thrashable flag, so it is VRAM-only.
- `GraphicsResource::PurgeResources` runs on device reset and when a
  texture-detail preference changes (`Render::FlushGraphicsResources`). It
  ignores the thrashable flag, so it **also releases the system-memory texture
  shadows** (`RenderTextureD3D::PurgeResource`, `0x6953B0`). They are rebuilt on
  restore.

(Corrected 2026-11-28: this previously said there was only one reclaim path.
Third pass: it then said both extra paths were VRAM-only, which is wrong for
`PurgeResources`.)

A steady 550–650 MB is therefore expected behaviour, not a leak: what the client
loads, it keeps.

**Where system RAM goes** (verified 2026-11-28; third-pass refinements marked):
- **Every Direct3D texture keeps a `D3DPOOL_SYSTEMMEM` shadow**, created
  non-thrashable. `ImgTex::PurgeResource` never releases it; only a device reset
  or a texture-detail change does, and it is rebuilt afterwards. "Permanent"
  means "between resets". (Corrected 2026-11-29: a palettised image has no
  Direct3D texture of its own; only the 32-bit texture expanded from it does.
  The shadow is one level, or up to four for DXT.)
- **Terrain is the largest fixed item** (2026-11-29). Every land cell draws with
  a merged 32-bit texture, one per distinct corner combination in the grid:
  512 × 512 (1 MB) at landscape detail Medium in the nine blocks around the
  player, 1024 × 1024 (4 MB) at High, and a sixteenth of the area elsewhere. A
  typical outdoor spot needs 59 near and 98 far textures: 68 MB at Medium.
- **Recoloured surfaces never share a texture** (third pass).
  `ImgTex::CreateCombinedTexture` (`0x540420`) keys its cache on the palette and
  texture IDs only when the palette comes from the DAT cache. A manufactured
  palette gets key 0, and a key-0 texture is never put in the shared table. So
  every recoloured surface of every object carries its own ARGB texture, with
  its own shadow. Per-object texture memory scales with the number of recoloured
  objects in view.
- **Meshes are `D3DXMESH_MANAGED`**, so the D3D9 runtime holds a RAM copy of
  every VB/IB, on top of the `CGfxObj`'s own arrays.
- **DAT freelists keep full payloads.** `DBOCache::FreeObject` calls only vtable
  `+0x2C`, which is the `mov al,1; ret` stub `0x415200` for 59 of the 68
  DBObj-family vtables, including CGfxObj, ImgTex, CSurface, Palette, CSetup and
  RenderSurface. A freelisted object keeps its geometry and pixels, *and* the
  surfaces, textures and palettes it AddRef'd. **It is a working cache** (third
  pass): a freelisted object requested again is taken off the list and reused
  with no reload (`AsyncCache::BlockingGet`, `0x418729`–`0x418748`), and nothing
  leaks on reuse.
- **Motion queues grow on objects more than 96 m away** (third pass; mechanism
  verified, rate not measured). Each motion message queues 16-byte nodes
  (`CMotionInterp::add_to_queue`, `0x527B80`) that drain only for active
  objects, and `update_object` clears the active bit every tick beyond 96 m.
  The memory returns when the object is deleted or comes within range.

**Levers, ranked:**
1. **The palette leak**: ~19.8 MB/hr/client, about 297 MB/hr across 15 clients
   if all churn equally. It is the largest recoverable amount, and the 15-byte
   fix is designed.
2. **Texture detail** (`UserPreferences.ini`, `[Render]`,
   `EnvironmentTextureDetail` and `LandscapeTextureDetail`: `VeryLow`, `Low`,
   `Medium` (default), `High`, `VeryHigh`).
   - Sized in doc 16, outdoors, median of captured play. **Landscape** Medium →
     Low saves about 54 MB and → VeryLow about 70 MB; High costs about 208 MB
     more than Medium. **Environment** Medium → Low saves 32 MB at the median
     and 111 MB at the 90th percentile, because it scales the recoloured
     textures of creatures and players.
   - Environment covers every texture built through `CSurface`: objects,
     creatures, characters, buildings. UI, icons and fonts are unaffected.
   - `High` is full size. Each step below it halves both dimensions, so a
     quarter of the pixels in both the RAM shadow and the VRAM copy. The shift
     is applied before the shadow is created.
   - `VeryHigh` is also full size, and additionally selects the high-res source
     art when `client_highres.dat` is loaded.
   - Landscape: `High` and `VeryHigh` are full size; `Medium` halves each
     dimension, `Low` quarters it, and `VeryLow` divides it by 16 (effective
     shifts `{0,0,1,2,4}`). So `Low` → `VeryLow` cuts area 16×, not 4×.
3. **Draw distance** (`LandscapeDrawDistance`: `VeryLow`=3, `Low`=5,
   `Medium`=8 (default), `High`=11, `VeryHigh`=15, `Extreme`=25).
   `mid_width = 2·radius + 1`, so resident blocks are 49 / 121 / 289 / 529 /
   961 / 2,601. **It is a weak lever**: radius 8 → 3 saves about 3 MB, and
   radius 25 costs about 25 MB. Static objects, buildings, scenery and server
   objects exist only in the nine blocks around the player, whatever the
   radius (`init_static_objs` and `init_buildings` start with a test for 8 cells
   per side; `get_landblock` returns only such blocks). Blocks further out hold
   terrain at reduced detail and small terrain textures. (Corrected 2026-11-29:
   this said the blocks pin the distinct textures and meshes.) The block
   structures are about 0.8 MB at r=8. The console command
   `@render radius N` sets any radius from 5 to 25 directly, not only the table
   values (`GraphicsOptions::HandleRenderOption`, `0x455C30` / `0x455D50`). A
   radius below 3 is accepted by `LScape::SetMidRadius` but needs the table
   entry changed (file `0x3CA988` / `0x3CB740`); untested.
4. **Freelists.** 65 registrations (Σideal 1,304 / Σmax 3,956), of which 56
   caches are actually constructed (Σideal 1,277 / Σmax 3,821). In steady state
   each list holds about its ideal size: GfxObj 100, ImgTex 100, CSurface 50,
   Palette 60, and up to 100 UI-category RenderSurfaces. There is no setting
   for any of this. Two patch designs, **both untested**, each trading memory
   for reload I/O:
   - drain every list after 30 s idle: `3B 86 F8 00 00 00` → `83 F8 00 90 90 90`
     at `0x416829` / `0x416AC9` (`DBOCache::UseTime`);
   - no freelists at all: `74 1E` → `EB 1E` at `0x41671F` / `0x4169BF`
     (`DBOCache::FreeObject`), which destroys every object on last release and
     would expose any use of a pointer after release.

**INI trap:** a preference given as a number is a 0-based *index* into the
choice list, not a value. `LandscapeDrawDistance=8` is out of range and falls
back to radius 3; `EnvironmentTextureDetail=4` is `VeryHigh`. Use the names.

Not levers:
- **Turning sound off** in preferences: waves are still decoded and buffered.
- **`SceneryDrawDistance` and `LandscapeDetailTextures`**: registered
  preference keys that nothing reads. (`ModelDetail` is not a key at all: no
  such string exists in the image. `Render.MaxHardwareClass` exists as a string
  but is never registered. Both are `RenderPrefs` fields with no references.)
  None of the preference keys in the image controls a cache size, residency or
  a freelist; that is from a text search of key-shaped strings, whose count
  depends on the rule (61 to 64).
- **The allocator**: there is no private heap (`HeapCreate` is not imported).
  Almost everything goes through MSVCR70 `operator new`; there are small
  `HeapAlloc`/`GlobalAlloc`/`LocalAlloc` uses.

(Corrected 2026-11-28. This section previously stopped draw distance at r=15,
put landblock memory at "~285 KB even at max", and said freelists are not a
lever. The third pass added the setting names, the precise texture-detail rule,
and the freelist-as-cache finding.)

**Measurement point:** `ProfilerUI::Render` is the sole `GlobalMemoryStatus`
caller and prints a "Memory Counters" block. **Its ImgTex/D3DXMesh/Surfaces
fields (`0x8F1400`–`0x8F1438`) are never written, so they always read 0.**
`g_nTotalTextureRemoteBytes` and `g_nTotalSurfaceRemoteBytes` are write-only,
and the texture counter includes SYSTEMMEM shadows as well as VRAM.
`UISurface::s_nBytesConsumed` (`0x837CD4`) tracks UI surface bytes but is never
read. Use an external tool for real numbers. (Corrected 2026-11-28.)

**Limit:** doc 16 sizes the world content. What it leaves out is listed in its
§5 and is most of an observed 550–650 MB at default settings. Closing that gap
needs a measurement on a running client, not more static work.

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

**No other instance limiter exists** (third pass). FindWindow, OpenMutex,
OpenEvent, OpenSemaphore, OpenFileMapping, EnumWindows and Toolhelp are not
imported, and none of those names occurs in the image.

**DAT sharing between instances (traced end to end in the third pass).**
- The read-only flag is `Client+0x70`, default 1 (`0x412BB3`). It flows through
  `InitDatabase` and `gmCLCache::Init` to `CLCache+0x1EC`, whose only writers
  are `CLCache::Init` (`0x4F9D2F`) and the constructor (sets 1).
- All four DATs read that byte when they are opened:

  | DAT | Flag site (11.4186 / 11.6096) | Default | With `-rodat <value>` |
  |---|---|---|---|
  | `client_portal.dat` | `0x4F9EB6` / `0x4FAA56` | read-only | read-write |
  | `client_local_<Lang>.dat` | `0x4F8D6C` / `0x4F990C` | read-only | read-write |
  | `client_cell_<region>.dat` | `0x4F8889` / `0x4F9429` | read-only | read-write |
  | `client_highres.dat` (optional) | `0x4FA2E3` / `0x4FAE83` | read-only | read-write |

- `DiskDev::Open_File` maps the flag to `GENERIC_READ` and always passes share
  mode `FILE_SHARE_READ`. The disposition is `OPEN_EXISTING`, except
  `CREATE_ALWAYS` when flag bit 8 is set, which happens only for a cell DAT that
  does not exist yet. So by default any number of clients can share one install
  directory.
- **`-rodat` with any non-empty value turns the flag off, and that includes
  `-rodat on` and `-rodat off`.** A read-write client cannot coexist with any
  other client, in either start order. A failed open is not retried: the portal
  shows box `0xC9` and `Init` fails; a local DAT that fails to open exits
  silently (one that is not found shows box `0xCA`). Launch with no `-rodat`, or
  a bare one. ("Not retried" was verified in `Open_File` and the four opening
  functions, not in the `DiskController` layer between them.)
- **Read-only has a cost.** Every DAT write is gated off, and a failed save is
  fatal: if a server pushes DAT data (DDD), `CLCache::OnSaveRequestFinished`
  (`0x4FC310` / `0x4FCEB0`) shows box `0xCF` and calls `Turbine::Debug::Abort`.
  Keep the DATs current. To take a patch, run one client alone with `-rodat 1`.
  What any given server actually sends is not known from the client.
- An earlier note that the portal is opened with flags `(lru != 0) + 2`, i.e.
  never read-only, had dropped the conditional `or ecx,4` at `0x4F9EC0`.

**Other state shared between instances.**
- **Preferences.** The file is `-prefs <file>` if given; else
  `<cwd>\UserPreferences.ini` if it exists; else
  `<My Documents>\Asheron's Call\UserPreferences.ini`. It is read once at
  startup and written at exit, by a console command, and by a keymap save, so
  with concurrent clients the last writer wins (inference from the save sites).
  A per-client `-prefs <file>` isolates the settings. The keymap, journal,
  UI-layout and screenshot files follow the *directory* of the preferences file,
  not its name, so give each client's file its own directory to separate those
  too.
- **Logs.** `InstanceDiviner` probes named mutexes `<exe>_N` and writes
  `acclient.log`, `acclient_2.log`, and so on. Each start deletes its own log
  first.
- **UDP port.** OS-assigned by default, so there is no conflict.
- **One named object is shared:** `midiSetup` creates the event
  `"Wait For Buffer Return"` in every client (`0x5537F7` / `0x554417`). It is
  used only by `midiStop` and `MidiProc`, so the worst case is one client's
  music stop releasing, or stalling for up to 2 s, another's.

**Background clients are already throttled, and the rate is patchable.**
- `Device::DoFrameSleep` (`0x438FB0` / `0x4392B0`) calls `Sleep(0)` when the app
  is active. When it is not, it sleeps to pad each frame to **99 ms, about
  10 fps**. The 99 is hard-coded; no preference controls it.
- The loop itself never stops: `Client::UseTime` runs network, simulation, draw
  and `EndFrame` on every pass, **even when the window is minimised**.
- Untested lever: the 12 bytes at `0x438FCB` / `0x4392CB` are
  `83 F8 63 73 07 BE 63 00 00 00 2B F0`. Replacing them with
  `BE <N as 4 little-endian bytes> 2B F0 73 02 33 F6 90` gives the same logic
  with N ms per frame (250 ms: `BE FA 00 00 00 2B F0 73 02 33 F6 90`). No
  relocation falls in the range. Network handling runs in the same loop, so a
  lower rate delays it; how much a server tolerates is unknown.
- `Sound.PlaySoundOnlyWhenActive` (default 1) already mutes background clients.
  Each client also calls `SetThreadExecutionState`, blocking system sleep.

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
  vtable.
- When an agent reports a finding, re-check it in the binary before writing it
  down.

**Third pass, 2026-11-28 (a different model reviewing the second pass).** Eight
agents re-verified the second pass's findings adversarially and worked the areas
it had left open; the coordinating session re-checked about 45 results in the
binary, and all held. The second pass's major conclusions survived, including
the palette analysis, which the third pass tried and failed to break. But
**eleven of its statements were wrong**. The ones that mattered:

- "`CheckRoom` hangs if DAT expansion fails": it cannot; `ExpandFile` bumps the
  free count before any I/O.
- "p = 1.0 sounds fail one roll in 32,768": they never fail; the constant is
  2⁻¹⁵ + 2⁻³⁰.
- "The DB allocators build leaf render objects": only on a branch the client
  never takes.
- "The sound patch leaves `rand()` unseeded": `ClientNet`'s constructor seeds
  it.
- "`PurgeResources` frees VRAM only": it also drops the system-memory shadows.
- "18 inert plugin slots": 19, and 24 of 52 cannot do what they are named for.
- The `.text` growth "attributed exactly" was a netting coincidence.

In nine of the eleven, every component had been read correctly and the
consequence was drawn without checking the last link. Four were in text the
coordinating session itself added while applying corrections. Sampling 232
claims that carry no correction marker found one error, about 0.4%.

Third-pass changes are marked "(Corrected 2026-11-28, third pass: …)" or
"(Added 2026-11-28, third pass.)", and recorded in Part 2 of
`VERIFICATION-2026-11-28.md`. It also corrected four data files: 21 rows of
`failure_events_11.4186.tsv`, 19 of `s2c_dispatch_11.4186.tsv`, 8 of
`protocol_enums.tsv`, and 2,581 of the symbol-transplant table.

**What the third pass adds to the lessons:**
- **A consequence is a claim of its own.** "The loop ignores the return value"
  is not "the loop hangs" until you have checked what the callee does to the
  loop condition. Check the last link.
- **When you count things in a table, enumerate the table.** The inert-slot
  count went 16 → 17 → 18 → 19 because each pass spotted individual stubs.
- **Before writing "side effect: X never happens", search for every site that
  does X.** There were three `srand` sites; one had been read.
- **A partial fix reads as a complete one.** Four composed error messages were
  repaired and 21 of the same kind were left; re-derive the whole table.
- **Masking hides what it masks.** The diff masked relocated operands, so a
  changed data reference could not be seen. State what a method cannot detect.

**Two lessons from that pass, both of which produced wrong answers before being
caught.** Verify a *mechanism end to end*, not just its components — leak 5's
parts were all real and the conclusion was still false. And plain per-line `grep`
gives false negatives on this repo's prose, because phrases wrap across lines;
normalise newlines first. Both errors were caught only by re-checking.

**Found afterwards (2026-11-29).** Doc 02 said optional header `0x8000` is never
sent. It is the client's log-off notice: `ClientNet::LogOffServer` sends it once
per connection, and the retail captures show it. Three passes missed this. The
claim came from a text search of the decompilation for the class name, and the
constructor is inlined there under another name for the same folded vtable.
- **To find every construction of a class, enumerate references to its vtable
  address in the binary.** A class-name search of the decompilation misses
  inlined constructors and folded vtables.
- **Check a claim about the wire against the captures** (see "Environment
  notes").
- **Read the guard at the top of a loader before charging its cost to the
  caller's loop** (doc 16). Static objects and scenery were assumed to exist for
  every block in the grid; the loaders begin with a level-of-detail test that
  limits them to nine blocks.

---

## User context

The user runs **roughly 15 clients concurrently** and cares about memory
footprint (observed 550–650 MB each) more than visuals or frame rate. That
framing matters for prioritisation. The levers that matter are the palette leak
(~19.8 MB/hr/client), landscape and environment texture detail, and probably the
DAT freelist ideal sizes. Draw distance is a weak one (doc 16). Direct3D 11 migration is not one; it was assessed and
advised against for their purposes.

**DAT freelists *are* a candidate lever** (corrected 2026-11-28). An earlier
version of this note said they were not, calling them "dead object shells,
payloads already released, hundreds of KB". That was wrong: `FreeObject`'s
release slot is a stub for the main resource types, so freelisted objects keep
their full payload. The correct counts are 65 registrations, Σideal 1,304 /
Σmax 3,956, of which 56 caches are constructed (Σideal 1,277 / Σmax 3,821). The
freelist is a working cache: an object taken back off it is reused with no
reload, so shrinking it trades memory for disk reads. See the footprint
accounting above.

They do not use the account-migration path (`-migrationurl`); do not spend
effort there. When an open question falls in a subsystem they do not use,
record it as a limit and move on.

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

**Line endings.** In the usual working copy (a Windows checkout reached from
Linux through a shared folder) most text files are CRLF while the committed
blobs are LF, so `git status` from Linux shows hundreds of files "modified".
Use `git diff --ignore-cr-at-eol` to see real changes, preserve each file's
existing line endings when editing, and commit from Windows or stage only the
files you changed.

**Retail captures and DATs are on the share**, outside this repository and
read-only: `../resources/Logs Unpacked` (4,563 `.pcap`/`.pcapng` files, 25 GB)
and `../resources/Dats` (`client_portal.dat`, `client_cell_1.dat`,
`client_local_English.dat`, `client_portal_cellshaded.dat`).
- Check any claim about what goes on the wire against the captures.
  `tools/pcap_header_flags.py` counts `ProtoHeader` flag bits by direction over
  the whole tree in about five minutes.
- The `pkt_*.pcap` files sampled carry a synthetic 42-byte Ethernet/IP/UDP
  header with the client as 127.0.0.1, then the packet.
- `tools/memattr/` parses both DATs and replays the captures (doc 16). Its
  record layouts follow the community reader in `../ACE/Source/ACE.DatLoader`
  and were kept only where every record parsed to its exact length.
- Which client build the DATs match is not established. `client_highres.dat`
  is not among them.

**Subagents cannot write report files** in this harness ("subagents should
return findings as text"). Brief them to return everything in the final
message. Their scratch scripts do not survive the session, so anything worth
keeping has to be written into the repo by the coordinating session.
