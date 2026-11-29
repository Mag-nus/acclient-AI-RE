# Independent re-verification — 2026-11-28

A second full pass over every analysis document, the reference tables, the
11.6096 symbol-transplant table and the factual claims in `CLAUDE.md`, done
independently of the 2026-07 verification and with the binaries as the
authority. **Status: applied 2026-11-28.** Every correction below has been written into
the documents, `CLAUDE.md`, the READMEs and the reference tables, marked inline
with "(Corrected 2026-11-28)" or "(Added 2026-11-28)".

Items not marked ✓ were re-checked in the binary by the editor before they were
written, so every applied item now has two independent checks. Where a re-check
disagreed with this file, the binary was followed, and the entry here was
amended.

**Read Part 2 (§9 onward) before relying on anything below.** A third pass
reviewed this file and found eleven of its statements wrong (§10) and refined
many more (§11). The affected entries below are flagged "⚠ third pass".

## How it was done

- Nine parallel agents (Claude Opus 5.5), each assigned a set of documents and
  told not to trust the earlier verification. A ninth did no verification and
  only hunted for new memory-growth defects. Agents worked read-only on the repo.
- Roughly **1,650 claims** were checked: about 220 in docs 00/08/14 plus
  `CLAUDE.md` binary facts; 400 in 01/03; 125 in 02 plus all 512 dispatch rows
  re-derived; 240 claim groups in 04/05; 180 in 06/07; 180 in 09/10/15; 150 in
  11/12; and 150 in 13 plus the transplant table.
- **✓ marks an item that was re-checked directly against the binary by the
  coordinating session** (about 45 checks), independently of the agent that
  reported it. Every ✓ check held. Unmarked items are agent-reported with the
  evidence given. They have not been independently re-checked, so verify them
  before patching against them.
- Agent helper scripts were written to a session scratchpad and will not
  survive. Each item below carries enough addresses to be re-derived with
  `objdump` and `tools/relnorm.py`.

---

## 1. Patch-critical — read before patching anything

### 1.1 The six-byte palette patch reaches the double free on the hot path ✓

This contradicts doc 12 §0b (lines 44, 241–266 and 286–298), the corresponding
CLAUDE.md bullet, and the memory note written after the July pass. The original
CLAUDE.md wording ("should double-free on nearly every palette release") was
right.

Doc 12 counted only two references, `m_pals` and the part's `shiftPal`. It
missed **one reference per copied textured surface**. The chain, traced in
11.6096 (none of these functions are among the 46 changed, so 11.4186 behaves
the same):

| Step | 11.6096 |
|---|---|
| `CPartArray::SetPalette` puts one palette per base ID into `m_pals`, then calls `CPhysicsPart::UsePalette` on **every** part that uses that ID | `0x519940`, call at `0x5199F9` |
| `UsePalette` loops over the part's surfaces, calling `CSurface::UsePalette` on each, and only then takes `shiftPal` | `0x50E9A0`, loop at `0x50E9EA`, `copyRef` at `0x50EA1B` |
| `CSurface::UsePalette` → `CSurface::SetPalette` takes a reference with `copyRef` into `surf+0x70` | `0x536C60` → `0x536BE0`, `copyRef` at `0x536BFF` |
| Every textured surface qualifies. `makeCustomSurface` does `new(0x90)` and calls the copy ctor. The `DBObj` ctor in there sets refcount 1 and `+0x20` = 0, and the copy ctor turns handler 1 into 4. `UsePalette` needs `+0x20 == 0` and handler 4 (which it sets to 2) | `0x536FF0`, `0x536E40`, `0x415460` |
| Teardown starts with `CPartArray::Destroy` → `DestroyPals`, which calls `releasePalette` (−1) | `0x519DD0` → `0x518D40` |
| … then `DestroyParts` → `~CPhysicsPart`, which drops `shiftPal` **first**, via vtable `+0x14` = `DBObj::Release` (−1) | `0x519450` → `0x50ED40`, `0x50ED50` |
| … **then** `RestoreSurfaces` → surface `DBObj::Release` → sdd → `CSurface::Destroy` → **`releasePalette`** (−1 each) | `0x50ED89` → `0x50E22F` → `0x5375A0` → `0x536F4D` |
| The last decrement therefore lands in `releasePalette`, which deletes twice | `0x53ED72`, `0x53ED7B` |

Further results (memory and leak-hunt agents):

- **The "cold paths" in doc 12 are not cold.** `DoObjDescChangesFromDefault`
  runs on every server `0xF625` ObjDescEvent: `DispatchSB_ObjDescEvent` →
  `SmartBox::UpdateVisualDesc` → `ACCObjectMaint::SetVisualDesc` `0x557660`.
- **`PalShift` is not an independent leak** ✓. `PalShift::CleanupSurface`
  (2013 `0x4FFA40`) calls `releasePalette(surf+0x70)` without nulling it, then
  `releaseCustomSurface`, and `CSurface::Destroy` releases `+0x70` again. That
  second release balances the factory reference `MakeNewSurface` appears to
  drop. Unpatched, the count goes 3 → 1 (leaks); with the inc patch it goes
  2 → 0. So the inc patch fixes this path, and under the six-byte patch it
  double-frees too. Doc 12 lines 164–171 and the CLAUDE.md "unfixed" clause are
  wrong.
- **The global-palette double delete is dead code** ✓. `solid_color_palette`
  (2013 `0x845748`, 2015 `0x846758`) is in zero-initialised `.data`. Its only
  three relocated references per build are inside `releasePalette`: two reads
  and one store of 0. No patch is needed at that site.
- **The 15-byte patch is safe** (memory agent). The original bytes are
  verified ✓, no branch target lands inside a patched range, and the patch is
  stack-neutral (both callees `ret 4`). Every reference holder was traced:
  `m_pals`, `shiftPal`, the surface palette, Morph's pals, PalShift and CharGen.
- **Why the six-byte version is reported stable is unexplained.** It should
  execute about 40 double frees per minute per client at the published rate.
  An unverified hypothesis: the second `HeapFree` is detected and ignored,
  because this legacy 32-bit executable does not opt into terminate-on-corruption.
- **Doc 12 §0b labels 2013 addresses as 2015 ones.**

  | Function | Address cited | Correct 2015 address |
  |---|---|---|
  | `CPartArray::Destroy` | `0x5192A0` | `0x519DD0` |
  | `~CPhysicsPart` | `0x50E270` | `0x50ED40` |
  | `DoObjDescChangesFromDefault` | `0x519480` | `0x519FB0` |
  | `copyRef` sites | `0x50DF4B` / `0x535EBF` | `0x50EA1B` / `0x536BFF` |
  | `~ClientCharGenState` release | `0x56397B` | `0x56471B` |

  The asm shown under "0x53ED10 in 11.6096" is also 2013 bytes.
- **The leak unit is imprecise.** Doc 12 line 31 says "one per subpalette
  entry". It is one palette per `SetPalette` call: `Palette::Modify` folds the
  whole list into it, and makeModifiedPalette B returns a cached palette for a
  single whole-palette subpalette.

### 1.2 The single-instance patch in CLAUDE.md is not silent ✓

`Client::IsAlreadyRunning` (2013 `0x411F40`, 2015 `0x4122A0`) shows a modal
message box before it returns true. The chain is `PlatformString::DisplayString(0xCC)`
at `0x411F95` → `DisplayFinalString` → `call [__imp__MessageBoxW]` at
`0x43CE86`, with `MB_ICONHAND|SETFOREGROUND|TOPMOST`.

Patching the `75 6C` in `Client::Init` to `90 90` only ignores the result, so
every extra client would block until OK is clicked. Use either of these instead:

| Option | 11.4186 | 11.6096 | Bytes |
|---|---|---|---|
| Return "not running" immediately, skipping the semaphore | VA `0x411F40` / file `0x011F40` | VA `0x4122A0` / file `0x0122A0` | `56 68 30` → `32 C0 C3` |
| Skip the message box branch | VA `0x411F65` / file `0x011F65` | VA `0x4122C5` / file `0x0122C5` | `75 3A` → `EB 3A` |

The core agent confirmed `32 C0 C3` is correct. The function is thiscall with
no stack arguments and a plain `ret`; `al = 0` means proceed, and `~Client`
then skips `CloseHandle`. The `C3` lands on a relocated dword, but rebase deltas
are multiples of 0x10000, so the byte is untouched.

### 1.3 `-rodat <value>` makes the DATs read-write and locks out other clients ✓

`DiskDev::Open_File` (2013 `0x676DAD`–`0x676DD5`) always uses share mode
`FILE_SHARE_READ`. It asks for `GENERIC_READ` only when the read-only flag is
set, and `GENERIC_READ|GENERIC_WRITE` otherwise.

The `-rodat` parser sets the flag only when the value is empty: `sete` on
length == 1 at `0x4126F7`–`0x4126FE`. The agent reports that the flag defaults
to 1 (`0x412BB3`); that default was not independently checked. So bare `-rodat`,
or no flag at all, is safe. **Any value turns the flag off**, and one read-write
client blocks every later client from opening the DATs. Doc 14 §1's "no (flag)"
for `rodat` is also wrong, because the type code `0x03` means "optional value"
(see doc 14 below).

### 1.4 Leak 6 is not a leak, and its patch frees nothing ✓

- `UIElement_ItemList::InternalDeleteItem` (2015 `0x4E41C0`) does `RemoveItem`
  and then pushes the item into `m_listUIItemCache` at `+0x690`. It does not
  free it.
- `InternalCreateItem` (`0x4E4200`) pops from that cache first.
- So the pool is bounded by its high-water mark, and running the trim while the
  panel is hidden only moves items into the cache. `ItemList_AddItem` also
  reuses the first WAITING slot.
- Leak-6 patch site 1 (`0x4E439D`) is stack-safe but frees nothing.
- **Site 2 (`0x4E43C0`) is not recommended.** It removes the
  `fixedListSize == -1` guard (attribute `0x10000015`), so fixed-size lists
  would get dynamic slot add/remove.
- Doc 11 lines 428 and 549–560 and doc 12 §0c need revising.

### 1.5 Other patch notes

- **The 2015 code cave `0x6B65C0` (86 B) is live.** Doc 12 line 866 lists it as
  "probably" safe. Its only caller, `0x6B66EA`, is inside the `0x6B66E0` thunk,
  which is called from `AC1ClientChatManager::Init` at `0x557691`. The
  recommended cave, `DwExceptionFilter` (2013 `0x6B5820`, 2015 `0x6B6760`), is
  confirmed safe by two agents.
- **The CObjectMaint fix hooks.** The hash is intrusive (node == object). Doc 12
  §2's "+0x00 = object pointer" and §4.5's "the node's object pointer" would
  lead a patch author to pass the vptr as `this`. Fix 2's
  `ObjectBeingDeleted` also calls `Remove()` and `AddObjectToBeDestroyed` on
  contents during the bulk sweep; those side effects have not been evaluated.
- **Borderless fullscreen.** The site bytes are
  `f6 da 1b d2 81 e2 00 00 ca 80 81 c2 00 00 00 82` at 2013 `0x43B9C7` and 2015
  `0x43BC07`. The replacement bytes were never recorded in the repo.
  - Padding and centring are keyed on the `bWindowed` byte (`0x43B9FB`), not on
    the style. Under `WS_POPUP` the client area would be offset by the frame
    size, leaving uncovered strips.
  - `Device::ChangePresentation` (`0x43A333` / `0x43A573`) re-applies the
    original style on every presentation change, including Alt+Enter and
    preference changes. **A patch at this site alone is undone on the first
    change.**

---

## 2. Memory footprint — corrections and new levers

**No new leak that grows without bound on a routine path was found.** The
leak-hunt agent audited, all balanced or capped:

- Win32 GDI and icon resources, and sound buffers (refcounted; a fixed ring of 16
  voices).
- Network reassembly: refcounts balanced, ephemeral entries pruned every 5 s.
- The chat log, capped at 10,000 glyphs and trimmed to 7,500 (`0x4F52A0`).
- The transient-message box, the UI delete queue, notice registration and range
  checks.
- `CPhysicsObj::Destroy`, particles, scripts, material and surface copies.
- Texture velocity, sky, dungeon cells, landscape surfaces and
  `custom_texture_table`.
- Vendor, appraisal, fellowship and the effects list.

Not audited: string refcounts (12k sites), about 160 of the 168 message
handlers, anything reached only through virtual calls, and `m_PendingGets`.

**Corrections to the CLAUDE.md "Memory footprint" section:**

| Claim | Finding |
|---|---|
| "DAT freelist caps are *not* a lever … dead object shells, payloads already released" | **Wrong** ✓. `DBOCache::FreeObject` (`0x416700`) calls only vtable `+0x2C` before freelisting. For CGfxObj, ImgTex, CSurface, Palette, CSetup and RenderSurface that slot is the shared stub `0x415200` = `mov al,1; ret`. Three agents found this independently. Freelisted objects keep their vertex, polygon and BSP data, managed meshes and AddRef'd surfaces/textures/palettes, and those pinned objects are on no freelist. `Destroy` runs only from the destructor. Steady-state lists hold about their ideal sizes (GfxObj 100, ImgTex 100, RenderSurface 100, CSurface 50, Palette 60; sound tables 2, waves 3, animations 20). `UseTime` trims one object per call, only above ideal and after 30 s idle. **Lowering the ideal sizes is a real candidate lever**, unquantified without the DATs |
| "67 registrations, Σideal 1,336 / Σmax 3,988" | **65 / 1,304 / 3,956** (two agents independently). The 67 counted two declaration lines as text matches |
| Preset radii 3/5/8/11/15 | The draw-distance table is `{3,5,8,11,15,25}` in both builds ✓ (2013 `0x7CA988`, 2015 `0x7CB740`). "Extreme" = r 25 → 51 × 51 = **2,601** resident blocks |
| "~285 KB even at max" | That counts only `CLandBlock` objects at r=15. Including `InitPVArrays` (264 B per cell, 48 B per polygon plus small arrays, 32+12 B per vertex) under the LOD rule gives about 0.7 MB at r=8, 1.3 MB at r=15 and 2.7 MB at r=25. Still small |
| "The only reclaim path is `PurgeOldGraphicsResources`" | Also `DiscardResourceBytes` (`0x447270`, an LRU purge on `D3DERR_OUTOFVIDEOMEMORY`) and `GraphicsResource::PurgeResources` (`0x446BD0`, on device reset, ignores the thrashable flag). Both free VRAM only, so the system-RAM conclusion stands **⚠ third pass: `PurgeResources` also drops the system-memory shadows; see §10 item 5.** |
| Measurement point: `g_nTotalTextureRemoteBytes`, `g_nTotalSurfaceRemoteBytes`, ProfilerUI "Memory Counters" | `g_nTotalTextureRemoteBytes` is write-only and also counts system-memory shadows, so it is sysmem + VRAM. The profiler's ImgTex/D3DXMesh/Surfaces fields (`0x8F1400`–`0x8F1438`) are never written, so they always read 0. `UISurface::s_nBytesConsumed` (`0x837CD4`) tracks UI surface bytes but is never read |
| "Permanently false on modern cards" (`IsAvailableVideoMemoryLow`) | The formula in CLAUDE.md is right, but "total" is `GetAvailableTextureMem` sampled at device creation and reset, not total VRAM. Doc 11 lists this as an open question; CLAUDE.md states it as fact |

**New footprint facts:**

- **Every texture keeps a permanent system-RAM shadow.** It is created
  SYSTEMMEM (`push 2` at `0x53EF12`) and marked not thrashable. The device copy
  is `D3DPOOL_DEFAULT`, and there is no MANAGED texture path.
  `ImgTex::PurgeResource` releases `+0x78`/`+0x7C` but never `+0x80` (the
  shadow), so purging frees VRAM only.
- **Texture detail is the most direct RAM lever the user controls.**
  `EnvironmentTextureDetail − 1` becomes a size shift applied *before* the
  shadow is created (`0x53EE22`–`0x53EE4E`), floored at 8 px. Each step cuts
  both the shadow and the VRAM copy about 4×. Landscape textures use
  `ImageShift` `{0,1,2,4,8}`. Two agents found this.
- **Meshes are `D3DXMESH_MANAGED`** (`0x220`, or `0x18220` without hardware
  vertex processing, at `0x59E32F`). The D3D9 runtime keeps a system-RAM copy of
  every VB/IB, on top of the CGfxObj's own CPU arrays. Two agents found this.
- **Turning sound off in preferences saves no memory.** `CreateSound` →
  `SoundBuf::Create` checks no enabled flag. Waves are decoded into static
  DirectSound buffers whenever DirectSound initialised, and `SoundManager::Init`
  always runs. An untested lever: `SoundSetup` → `xor eax,eax; ret`, i.e.
  `51 56 57` → `33 C0 C3` at 2013 VA `0x552E70` / file `0x152E70` and 2015 VA
  `0x553A90` / file `0x153A90` (original bytes ✓). That leaves `pDirSound` NULL,
  so play paths return early.
- **Ambient sound tables are retained.** `CLandBlock::add_ambient_sounds` loads
  a sound table for every cell of every full-detail block *before* the
  enabled/120 m checks. `~AmbientSTBDesc` (`0x5511C0`) never releases it. The
  total is bounded by region.
- **Spell and spell-component icon caches are never evicted, even on relog.**
  `GetSpellIcon` / `GetSpellComponentIcon` (2015 `0x569990` / `0x569A50`) keep
  one 32×32 surface plus a `Graphic` per ID: a 4 KB pixel buffer at 32 bpp plus
  the objects. The "~4.4 KB" total is an estimate. Two agents found this; it is
  bounded.
- **The spellbook builds a full `UIElement_UIItem`** (`new 0x6C8` plus layout
  children) **per listed spell**, i.e. per known spell that `IsFilteredOut` does
  not reject.
- **Each `UIElement` deep-copies its description subtree**
  (`HashTable<ulong,ElementDesc>::operator=`, `0x699FF0`).
- **Text costs 44 B per character** (`push 0x2C` at `0x472962` ✓). A generic
  text element's default cap is `0xFFFF` characters, about 2.9 MB if full. The
  DebugConsole uses that cap. It is a cap, not a preallocation.
- **Hidden windows do free their surface** (`SetUIObject(0)` at `0x463764`), so
  hidden panels are ruled out as a footprint source.
- **The EXE has no allocator of its own to tune.** `VirtualAlloc` is called once
  (the gated pool), and `HeapCreate` is not imported; everything goes through
  MSVCR70 `operator new`. The `GrowBuffer` free list is dead: it needs `+0x12`,
  which only `ReconfigureAllocation(flag 8)` sets, and all 23 call sites pass 1.
- **`PString` over-allocates** 2–4× for lengths ≥ 16 (next power of two above
  2·len).
- **Leak 5's retraction reaches the right outcome for the wrong reasons.**
  Leaf RenderSurfaces *are* created for every composited icon:
  `RenderDevice::CreateLocalSurface`, vtable slot `+0xC`, is dispatched from 14
  sites including `IconData::RenderIcons`. `PurgeResources` reaches the stub on
  every device reset. The outcome holds because `RenderSurface::Destroy` and its
  destructor free buffers regardless of `m_bIsLost`.
- **Per object** (physics agent): non-players have no `PlayerDesc`. Measured
  always-allocated sizes are ACCWeenieObject `0x150`, CPhysicsObj `0x178` and
  CPartArray `0x78`, so none of this is a lever.

---

## 3. New defects and facts (not memory)

| Finding | Confidence | Evidence |
|---|---|---|
| **Level updates call the InstanceID overload** ✓. `UpdateStat<Attribute / Attribute_2nd / Skill, ulong>` all call `ACCWeenieObject::OnStatUpdated(ulong,ulong)` (`?OnStatUpdated@ACCWeenieObject@@QAEXKK@Z`, 2013 `0x58E220`), the handler meant for object IDs. Its byte-indexed switch writes stat 26 → `+0x128`, 32 → `+0x114` and 44 → `+0x140` unguarded; the agent identifies these as the monarch, house-owner and pet-owner IDs. Stats 2 and 3 write container/wielder IDs on objects other than the player. So a skill-*level* update for skill 26, 32 or 44 overwrites those IDs | Mechanism high; reachability depends on whether a server sends the level-only opcodes (`0x2DF`/`0x2E0`/`0x2E5`/`0x2E6`/`0x2E9`/`0x2EA`) | Callers `0x557D5F`, `0x557E5F`, `0x557F5F`, `0x5583C2`; table `0x58E310`/`0x58E2F8`; 2015 `0x58F050` |
| **Half-assembled ephemeral packets never expire.** `Indicator::CleanupWaitingBlobs` (`0x54A580`) is called only from `~Indicator`. A lost fragment wedges that sequence ID: newer fragments are dropped at `AcceptFrag` until the connection's Indicator is destroyed | Mechanism high; whether servers send multi-fragment ephemeral messages is unverified | `0x54A580`, `0x54A6BB` |
| **2015 doubled the PvP elemental modifier.** `CombatSystem::ElementalModPKModifier` went from 0.25 to **0.5** ✓. It is a data change, invisible to the code diff; it feeds the " vs. Players" line in caster appraisal | High | 2013 `0x822C50`, 2015 `0x823C60` |
| **234 functions under 32 bytes changed** ✓, which the diff excludes. They are 117 pairs of per-`.obj` initializers: `LOWEST_DATA_RATE` 0x400 → 0xFD0 and `HIGHEST_DATA_RATE` 0x7FFF → 0x80000. The 10-entry data-rate ladder table also changed. All of it is inert in the client (the globals are never read); server-side use is unverified | High | 2013 `0x6C2C70` vs 2015 `0x6C3B40` |
| **The +3 command-ID shift changes wire decoding.** `RawMotionState::UnPack` / `InterpretedMotionState::UnPack` / `unpack_movement` map wire values through `command_ids[u16]`, and those tables shifted. Wire ordinals ≥ 0x10F decode to different commands, which makes this a protocol change | High | 2013 table `0x7C73E8` / `0x7C7D38` |
| **At least six functions are new in 2015.** Doc 13 says only the two dispatchers are. The others: `0x5D4740`/`0x5D4750` (Hear PK Deaths get/set), `0x466D20` (spew-box font colour), `0x5B7F80` (AllegianceHierarchy::Add helper), `0x6F2BF0`/`0x6F2E30` (Enlightenment string-ID initializers). Together with the 46 they account for essentially all of the `.text` growth | High | — **⚠ third pass: exactly eight, and the "essentially all of the growth" attribution was a netting coincidence; see §10 item 7.** |
| **No change hides in call targets alone.** All 135 call-edge mismatches out of 63,392 are folds or table mislabels, apart from `AllegianceHierarchy::Copy` → `Add`. All 3,521 jump-table pointers match | High | — |
| **A wire-logging DLL hook.** `Client::Connect` does `LoadLibraryA("acpl.dll")`, falling back to `"pl.dll"`, from the default search path, and passes the log-wire callbacks into `ClientNet::Init`. It is absent from doc 08's DLL inventory and present in both builds | High | `0x412EB0` |
| **ACProtocol disagrees with the binary.** `Event_RemovePlayerPermission` sends **`0x21A`** in both builds ✓ (2013 `0x6A2D39`, 2015 `0x6A3B59`); ACProtocol says `0x220`, which nothing sends. ACProtocol has no `0xF649` TurnTo. The other 155 senders match | High | — |
| **The `ChessMoveResult` values in `protocol_enums.tsv` are wrong** ✓. The TSV's −256…−272 are decimal read as hex. The binary and the PDB enum (acclient.h:6643) use −100…−111 | High | `CChessLogic::TestCanGetThere` etc. |
| **`TSRecv` release rule.** Out-of-order per-object messages are released only when ≥ 20 are blocked *and* more than 300 s have passed, and only when another out-of-order message arrives | High | `0x5B018B`, 300.0 at `0x7ACF80` |
| **Particles and scripts update on inactive objects.** `UpdateObjectInternal` still calls `UpdateParticles`/`UpdateScripts` for objects culled beyond 96 units, every tick. That is a CPU cost across 15 clients | High | `0x5156BF` |
| **`ACCObjectMaint::CreateObject` can strand a physics object** if `set_description` fails (a missing motion table). No trigger was found with retail DATs | Low impact | `0x5594B0` |
| **11–12 gameplay notice slots are never dispatched** (e.g. `gmToolbarUI::RecvNotice_UseShortcut`). Component index 8 reads a vfptr as data. `gmUIElement_BurdenIndicator` returns gmEffectsUI's type ID | Medium / low | — |
| **Log-file naming is multi-instance aware.** `InstanceDiviner` uses named mutexes `<exe>_N` to choose `acclient_N.log` | High | — |
| **`Trowser.dll` is never unloaded.** The browser control is created in the constructor, and all 8 callbacks are stubs | High | handle `0x83D468` |

---

## 4. Corrections by document

Line numbers are those cited by the agents. Line citations generally drifted by
0–11 lines; only drift that matters is listed.

**00-architecture**
- The PlayerDesc premise is wrong (see 03).
- Per the core agent, `UIFlow::Update` (vtable `0x79E20C` +0x28) is reached
  only from `UIPersistantData::RecvNotice_CharacterSet` via
  `UIFlow::m_instance` (`0x47991C`).
- The frame chain omits `gmClient::UseTime` → `UIQueueManager::UseTime`
  (drains queue 9) → tail-jump to `Client::UseTime`.
- `GetIsOutdoors` (slot 26) is also an `E_NOTIMPL` stub, so there are 17 inert
  plugin slots, not 16. **⚠ third pass: 19; see §10 item 6.**
- "152 RecvNotice handlers" does not reproduce: the PDB has 169 distinct names
  and `acclient.c` has 154.
- Watson is gated by `fInstallNow=0`, not by the debug bit.

**01-physics**
- `get_block_offset` gives Δblock × **192**, not × 24 ✓ (`shr 0x15; and 0x7F8`,
  then × 24.0 at `0x799128`).
- `side_cell_count` is a LOD value (poly size 1/2/4/8 by ring distance in
  `LScape::get_block_orient`, entry `0x504F90`), not a constant 8.
- `UpdateObjectInternal` still runs particles and scripts for inactive objects.
- The stationary-fall gate tests `IS_VIEWER_OI` (`0x50AC35`), not ethereal.
- InterpolationManager's 7.5 is a fallback, not a cap.
- `charge_jump` gains Sanctuary in 2015, and there is no footnote for it.

**02-networking**
- Opcode `0xF630` is a no-op in 2013 ✓: its handler calls `0x508950` = `ret 4`.
- The outbound table lists 112 of 157 senders but claims to be complete for the
  groups shown; the full list is recoverable.
- `logonRecID_`/`currServerRecID_` do appear in the decompilation ✓ (11
  occurrences).
- The function is `FlowQueue::TransmitNewPackets`; there are 2 `SetToAuthType`
  call instructions, not 3.

**03-object-model**
- `PlayerDesc` is allocated only for the player's own weenie ✓ (`cmp ecx,[edx+0xF4]; jne`
  at `0x58C846`); `ResetPlayerDesc` is reached only through vtable slot 32.
- The Float timestamp mask is `0x20000` (`0x5581D1`), not "—".
- Line 95 calls `0x16D` "enlightenment", which clashes with doc 13's
  Enlightenment = `0x186`; the repo's protocol_enums names `0x16D`
  LumAugAllSkills.
- Titles are 7 pairs plus **3** further functions, each called from both gender
  branches of `GetTitle`, not "male-only". (Refined while the corrections were
  applied.)

**04-combat-magic**
- The "Magi" string is actually "Magic" ✓; IDA split it.
- `GetDefaultCombatMode` returns **4 (missile)** when `combatUse == 2` ✓
  (`0x56B35E`).
- The 2015 shift moves `0x80000138`/`139` to `0x8000013B`/`13C`, and there is
  no 2015 note for it.

**05-ui**
- Only 7 of the 8 mode IDs collide with element classes (0x1000000B is never
  registered).
- The `RegisterInputHandler` bits are swapped: `0x10` is mouse-move and `0x4` is
  mouse-look.
- Vtable slot 0 is `IsEngine`, a type guard, not an "is-being-deleted guard".
- Notice counts: 169 distinct `RecvNotice_*` names; 134 CM dispatch offsets
  (+0x64…+0x2A4); the gmNoticeHandler vtable has 170 entries. The +692 sites
  are UI calls, not notice dispatch.

**06-rendering**
- The last `IsAvailableVideoMemoryLow` test is inverted ✓: `shr edx,2; cmp; sbb`
  at `0x5A048C` returns low when avail < total/4. CLAUDE.md has it right.
- `DetermineOverallGraphicsQuality` recognises only presets 1 and 2 ✓: jump
  table `0x54B208` maps 3–5 to `inc eax; inc ecx`.
- `CreateD3DTexture` caps mips at 4 for DXT formats only.

**07-dat-resources**
- ImgTex is DAT type **11** ✓ (`b8 0b 00 00 00 c3` at `0x526880`).
- The `RMVT` gate is in `RenderMesh::Serialize` (`0x445691`).
- **The on-disk LRU is dead in both builds** ✓. `InitFile` writes
  `use_lru_fm = 0` at `0x6714A0` / `0x672440`, so the `Try_Delete_Oldest` arm is
  unreachable.
- The `WorkerExecuteRequest` slot reasoning is wrong; the mapping itself is
  right.

**08-client-core**
- The logon queue is drained by `Client::UseTime` (`0x411C62`), not
  `Client::Connect`.
- `PreFetchStatic` is referenced (8 call sites via `DBObj::PreFetch`).
- UI mode transitions are consumed by `UIFlow::ListenToGlobalMessage` on message
  3 (broadcast every frame), not by `UIFlow::Update`.
- `UIElementManager::UseTime` is plain thiscall.
- The Client field names are right with a +4 `this` correction (stale against
  doc 14).
- `RegisterPreference` has 36 call sites, not 44; `AttachPreference` has 34, not
  36.
- The debug bits `0x100` and `0x400` do have readers.
- The `.cpp` roots include `\portal` and `\ac`, and there is a fifth layer,
  CORE.
- `CrashCleaners` is reachable via `Turbine::Debug::Abort`.

**09-audio**
- `SoundManager::ShutDown` *is* called ✓: `Cleanup` at `0x5503E0` is a single
  `jmp` to it, and `Client::Cleanup` tail-jumps there.
- The "priority 0" test is really "the SoundBuf has no DirectSound buffer".
- `PlayProbability` multiplies by **1/32767** ✓ (`0x7CAF50`), so p = 1.0 fails
  one time in 32,768. **⚠ third pass: wrong, p = 1.0 never fails; see §10 item 2.**
- The environs bank has 21 sounds, not 22.

**10-crypto-obfuscation**
- The scenery hash is `K = 23399 + k` per object, in
  `CLandBlock::get_land_scenes`.
- The DH parameters are set in `SharedNet::SharedNet` (`0x545F7C`).
- DAT records use zlib1.dll `compress2`/`uncompress` ✓ (import names present),
  i.e. the zlib wrapper with Adler-32. "Raw deflate" and "no CRC on DAT
  records" are wrong; `d3dx_adler32` is D3DX-internal.
- `SetRegistryKeysForWatson` has one caller; the conclusion holds.
- Several caveats can now be closed: `randinit`, the `NetBlobID` stamp, and
  `MakeInitialSequenceID`.
- **Confirmed:** every formula (ISAAC reproduces the reference vector), the
  Family A constants `0x5111BFEF`/`0x70892FB7`, and the dead CRC table. A sweep
  for about 80 further crypto constants found nothing.

**11-memory-leak-investigation**
- Leak 6 (see 1.4).
- Leak 5's reasoning (see section 2).
- Lines 62–64 still say no site `copyRef`s a fresh palette and each creation
  pairs with one release; both are false.
- The global-palette branch is a genuine double delete but unreachable ✓.
- The icon table allocates 200 buckets but masks with 127.

**12-memory-leak-2015**
- All of 1.1 and 1.4.
- Cave `0x6B65C0` (1.5).
- The intrusive-hash wording (1.5).
- Lines 726 and 777 "correct" doc 11 text that doc 11 has since fixed.

**13-client-differences**
- `ProcessNetBlobData` dispatches **170, up from 168** ✓; the doc still says 164
  from 162.
- `HandleFailureEvent` has **344** cases, not 339.
- "Only 46 changed" holds only at ≥ 32 B; 234 smaller functions changed (section
  3).
- At least 6 new functions (section 3).
- `.text` growth is essentially fully attributed.
- Functions under 32 B total about 340 KB (17,260 procs), not "roughly 3.5 KB".
- The `DArray::grow` "fold" example is two separate functions.
- The shift is not monotonic: +0x360 → +0x1A0 → … → +0xED0.
- The "Allowed motion IDs" header is inverted: these IDs return 0x48, i.e. the
  jump is refused. Two agents found this.
- `.rsrc` differs in 12 resource-entry address bytes and the `Comments` build
  stamp, not just the version string.
- **17** strings were added (`+%d/-%d` is missing from the list) and 2 removed,
  not 16 and 3.
- The 136 shifted command IDs span six high bytes (0x09: 32, 0x10: 70, 0x13: 11,
  0x40: 4, 0x43: 17, 0x80: 2), not two namespaces.
- §3's subsystem totals reproduce only partly and under no single rule
  (objmaint 116 and audio 47 do; render 265 and UI 710 never do). The "changed"
  column is consistent.
- "87% match at one site" is 49% at ≥ 32 B.
- The 40,000 allegiance check runs before the increment, so the cap is 40,001.
- The 11,127 denominator has one candidate rule: distinct PDB functions of
  ≥ 8 B whose body is unique in 2015. If that was the rule, changed functions
  were excluded by construction, so "99.59%" meant nothing. **This did not
  reproduce when the corrections were applied**: re-checking gave 11,252 with
  objdump masking and 11,146 with relnorm, and the nearest was 11,124 at ≥ 12 B.
  11,127 remains unexplained. CLAUDE.md records the candidate only as a
  proposal that did not reproduce.

**14-command-line-arguments**
- The type code is a bitfield, not an enum: low nibble 1 = flag, 2 = value
  required, 3 = optional value; the high nibble picks the conversion. So `rodat`
  (0x03) takes a value.
- The arguments use `strtol` base 0, never `sscanf`.
- "Every function byte-identical" fails for `Client::Client` (`ret` vs `ret 4`).

**15-graphics-and-media-stack**
- D3DX **does** create vertex declarations: `D3DXCreateMeshFVF` →
  `GXTri3Mesh::Resize` → `CreateVertexDeclaration` (`0x5E6E96`). There is still
  no shader or state-block creation.
- `GetProcAddress` is not imported; `0x836388` is the MSLU pointer.
- Many addresses are 2013 values without a label, for example `c_dfDIMouse2`
  (2015 `0x807ACC`), `Trowser.dll` (2015 `0x79D564`) and `msxml4.dll` (2015
  `0x7CC598`).

**2015 docs README**
- The BinDiff mis-port list is confirmed. Add `0x6A56F0` (labelled
  `TransientString`, actually the new `0x317` dispatcher) and `0x5D47D0`
  (labelled `DisplayAge`, actually `DisplayDateOfBirth`).
- `HandshakeWireData` is a legitimate COMDAT fold rather than a mis-port.

**reference/ (2013 acclient-src)**
- `failure_events_11.4186.tsv`: rows `0x4B8`–`0x4BA` carry the wrong message ✓.
  Handler `0x5733AE` only calls `SendNotice_AbuseReportResponse`; the text
  belongs to `0x4BD`.
- Row `0x55E` is wrong too ✓: handler `0x574449` prints the payload, and the
  text belongs to `0x4EC`. Cause: the generator took the next string `push`
  past the handler's `jmp`.
- Row `0x4BF` shows only the fallback (the real message is a `sprintf` at
  `0x7D71B8`), and row `0x4F8` shows only the suffix.
- Row `0x533` uses CSV quoting inside a TSV.
- `s2c_dispatch_11.4186.tsv`: the `handler_fn` column is the first callee, not
  the handler, and COMDAT aliases are not flagged.
- `README.md`: the "every value a power of two" rule fails (ChessMoveResult);
  "the 0x09000000 prefix" is too narrow (18 high bytes); the coverage section
  still says the jump tables are not done.
- `protocol_enums.tsv`: the ChessMoveResult values are wrong ✓.
- **Confirmed by independent emulation:** both switches, all 344 + 168 handler
  VAs, 233/111, 113 of 113, 233 of 369, span `0x17`–`0x593`, only `0x1C8` never
  dispatched, and the 94% word overlap (94.1–94.7%). The 2015 versions dispatch
  344 and 170.

**CLAUDE.md** (beyond section 2)
- The palette open-thread bullet, edited 2026-11-28 to say "resolved" — that
  edit is wrong (1.1).
- The single-instance section (1.2).
- "Those five have no fixed message" is wrong both ways. `0x24`, `0x48` and
  `0x49` have fixed text set by static initialisers ✓ (e.g. `0x7095A0` →
  "You can't jump from this position"). Codes `0x55A`, `0x55E` and
  `0x4B8`–`0x4BA` have none.
- "The 136 unhandled are server-internal" is wrong: many are gameplay codes
  (Trade* `0x44C`–`0x45B`, LevelTooLow, SkillTooLow, …). Five codes
  ({`0x23`,`0x36`,`0x3E`,`0x43`,`0x3F7`}) are acted on before the switch
  (`0x5719BE`).
- Transplant: see section 5.

---

## 5. Symbol-transplant table reliability

Every summary figure reproduces, and every row is a Hex-Rays function entry. The
226-drop guard reproduces exactly: those are real functions (28 KB, e.g.
`HandleCombatAction`, `DoTell`) that Hex-Rays merged into the preceding entry,
so they have no row at all.

| Class | Estimated error rate |
|---|---|
| `exact` (9,520) | ≈ 0% (0 of 40 sampled, no anomaly in global checks) |
| `verified` (23,783) | ≈ 2% overall, almost all in `$E` initializer rows (424 of 18,015 hash a different string); ≈ 0.1% excluding `$E` |
| `predicted` (1,259) | ≈ **60%** (24 of 40 sampled; 694 of 891 `$E` rows mispaired); ≈ 17% excluding `$E` |
| `unmapped` (1,525) | Not "no counterpart": ≥ 467 match a named PDB function, 758 match unsymbolled 2013 code, and only 46 match nothing **⚠ third pass: the census is 551 / 810 / 155 / 9; see §10 item 8. The table itself has since been corrected; see §13.** |
| ambiguous (76) | **None** are COMDAT twins; every alt body differs, so these are placement collisions |

- 61.6% of named rows (21,283) are compiler-generated `$E` initializers.
- Only 35 of the 46 changed functions have a correct row; 9 are unmapped.
  `0x5B7F80` is labelled `AllegianceHierarchy::Add` ✓ but is the new helper,
  while the real `Add` (`0x5B7FD0`) is unnamed ✓. This contradicts CLAUDE.md,
  which places the 46 in the `predicted` class.
- Other confirmed wrong rows: `0x59A040` is the `CAllegianceData` ctor, not the
  FellowshipPortalSendingSpell ctor, and `0x4986F0`/`0x5D1460` are swapped
  template instances.
- `Render::UpdateFromPreferences` (2015 `0x54E460`), `PlayerInReadyPosition`
  (`0x56C570`) and `HandleCombatAction` (`0x56E3B0`) have no usable row.
- **Advice:** trust `exact`, mostly trust `verified` outside `$E`, and treat
  `predicted` as a hint only.

---

## 6. What held up

- **Binary identity:** all 14 facts (sizes, hashes, link dates, build roots,
  `DllCharacteristics` 0, LARGE_ADDRESS_AWARE, the section layout and the
  −0xCF000 shift, BSS 845,780, the PDB GUID/age).
- **Anchors:** all 11 rows in both builds, including both ACCWeenieObject vtable
  claims.
- **Build diff:** the 46-function set ✓ (tool re-run: 46 of 20,271); every one
  of the 46 described changes is real; the three "no behavioural change"
  claims; the Enlightenment/PK/Overpower/Hear-PK-Deaths content claims; the
  raised limits; and the command-ID shift itself. Two comparisons give two
  different correct counts:
  - 2013 client table vs 2015 client table: 271 unchanged and 136 shifted by
    exactly +3, of 407 shared IDs.
  - ACProtocol XML vs 2015 client: 268 agree and 136 off by +3, of 404 shared
    names.
- **Dispatch tables:** both re-derived from scratch with identical results.
- **Crypto:** every formula and constant in doc 10.
- **Memory patches:** every 15-byte patch byte and offset, and the
  DeleteObject/DestroyObjects listings in both builds.
- **Volume:** roughly 85–90% of all claims checked were confirmed as written.
  The recurring defects are text-match counts, 2013 addresses left unlabelled in
  2015 documents, and mechanism claims verified only in parts.

## 7. Not checked in this pass

- Nothing was executed.
- Nothing that needs the DAT files: retained sizes, the ~30 fps animation rate,
  whether PalShift terrain is used in retail.
- Runtime heap behaviour on a double free.
- String refcounts.
- Most of the 168 message-handler bodies, beyond their dispatch.
- Functions reached only through virtual calls, in the leak hunt.
- Doc 06: SetupState, picking, sky and particle internals.
- Doc 07: most §11 field orders.
- Docs 09/10: the 0xF750 blob layout, TabooTable, NameFilter.
- Doc 01: the "never read" field negatives, at byte level.
- The CLandCell Release-stub claim (doc 12) versus doc 11 §9's over-release
  lead; the two contradict each other and this was not resolved.

## 8. Found while applying the corrections — applied 2026-11-28

These came from the editors' binary re-checks. Each was then re-checked by the
coordinating session before being written in, and every one held. The outcome:

- **Written into the documents (15 of 16, counting the `0x3A` trace below; the 16th needed no change):** the 18 inert slots (00 §7, 08 §6; **⚠ third pass: 19, §10 item 6**),
  the `CheckRoom` hang (07 §9; **⚠ third pass: no hang, §10 item 1**), the `0xAA`/`0xAC` swap (reference README, 02 §3b),
  `PortalDH` allocated once and the citation drift (02 §2), `IsEngine` covering
  only the `CM_*` senders (05 §14), `init_player`/`enter_world` (03 §1), the
  revision note (03), the 7,540 figure (13 §4), `turbinecore.lib` and
  `ac2_sdk` (08 §14), `ParseArgs` (08 §1), the `gmClient::UseTime` wrapper
  (08 §2), and the doc 15 §3b heading.
- **`ac2_sdk`, refined:** it has no `.cpp`, but it does have 60 `.h`, 14 `.inl`
  and 7 `.c` paths, not only `.lib` paths.
- **`0x3A` arity, traced afterwards (14 §4).** It takes a value, but the value is
  not enforced:
  - followed by another switch, `-migrationurl` is silently discarded and the
    default URL kept;
  - as the last argument, it is evaluated with an empty string, which clears the
    default.

  It is the only wide-string type (`0x4095BE`–`0x4095CA`), and its destination
  is `gmClient+0x154` = `m_wstrMigrationURL`; the decompiler labels it one field
  early.
- **No change needed:** the call-edge figures. Doc 13 already uses the
  re-check's numbers.

| Item | Evidence | Where it belongs |
|---|---|---|
| **The plugin interface has 18 inert slots, not 17.** `IssueChatBarCommand` (slot 4) is also an unconditional `E_FAIL`: `mov eax,0x80004005; pop ebp; ret 0xC`. Docs 00 and 08 now mention `GetIsOutdoors`, but neither asserts a total | `0x559B90` | 00 §7, 08 §6 **⚠ third pass: 19 fail unconditionally and 24 of 52 cannot do what they are named for; see §10 item 6.** |
| **Possible hang in `DiskDev::CheckRoom`.** On a dat that cannot grow, it loops on `Try_Delete_Oldest` and ignores the return value. With the LRU dead, nothing is freed, so a full non-expandable dat (or a failed `ExpandFile`) would spin. Static analysis only | `0x670790`, loop `0x6707B3`–`0x6707D7` | 07 §9 **⚠ third pass: wrong, there is no hang; see §10 item 1.** |
| **ACProtocol swaps the names of `0xAA` and `0xAC`.** `CM_Writing::Event_BookData` sends `0xAA` and `Event_BookAddPage` sends `0xAC` | `0x6A935A`, `0x6A928A` | reference README |
| **`PortalDH` is allocated once** in `SharedNet::SharedNet`. Only `NetKeyExch` is per connection; doc 02 §2 says both are per connection | `0x545E80` | 02 §2 |
| **Doc 02 §2 citations have drifted.** Decrypt is at acclient.c:372100, not 372062, and EncryptChecksum at 374455, not 374446 | — | 02 §2 |
| **Only the `CM_*` senders call `IsEngine` first.** `ECM_Physics::SendNotice_BeingDeleted` does not; doc 05 §14 says every sender does | acclient.c:682291 | 05 §14 |
| **`init_player` / `enter_world` run in `SmartBox::HandleCreateObject`** after `CreateObject` returns, not inside it | acclient.c:≈145962–145980 | 03 §1 |
| **Doc 03's revision note** still gives "enlightenment" as an example inferred name | doc 03 line 14 | 03 |
| **Doc 13 §4's "7,540 functions that match at a unique site"** re-measures as 9,799 at ≥ 32 B | — | 13 §4 |
| **The call-edge figures differ by method.** The application re-check found 43,530 direct `E8` edges with 130 off-map, versus §3's 63,392 / 135. Doc 13 uses the re-check's figures. The conclusion (no hidden call-target change except Copy → Add) is the same | — | 13 §7 |
| **`turbinecore.lib` is Turbine's own CORE layer**, but doc 08 §14 lists it as "Third-party" | PDB module paths | 08 §14 |
| **`d:\ac2_sdk\` has no `.cpp` under it in the PDB**; it appears only in `.lib` paths | PDB | 08 §14 |
| **Doc 08 §1 says WinMain calls `ParseCommandLine`**, but doc 14 §4 says that function has zero callers, and WinMain calls `ParseArgs` through the vtable | — | 08 §1 |
| **Doc 08 §2's frame listing** still omits the `gmClient::UseTime` wrapper; only doc 00 was fixed | — | 08 §2 |
| **The arity of type code `0x3A` (`migrationurl`) is not pinned down.** Its low nibble is `0xA`, which is none of 1/2/3 | — | 14 §4 |
| **Doc 15's §3b heading says "statically linked"**, but its body describes a dynamic load | — | 15 §3b |

---

# Part 2 — third pass: independent review of the second pass (2026-11-28)

A different model (Claude Fable 5.2) reviewed everything above: the findings in
§1–§8, the text those findings put into the documents, and the areas §7 listed
as unchecked. The brief was adversarial: treat each second-pass finding as
possibly wrong and try to break it.

## 9. How the third pass was done

- Eight parallel agents, read-only. Six re-verified second-pass findings by
  area; each also sampled claims carrying **no** correction marker, to estimate
  what both earlier passes missed. Two worked new ground: multi-instance
  behaviour, and a second leak hunt over the areas §7 left open.
- The coordinating session then re-checked the load-bearing results directly in
  the binary. **✓ marks those.** About 45 items; every one held.
- Corrections from this pass are marked in the documents with
  "(Corrected 2026-11-28, third pass: …)" or "(Added 2026-11-28, third pass.)".

**Headline.** The second pass's major conclusions survived: the palette
analysis, the 15-byte patch, the single-instance advice, the DAT-sharing
conclusion, the leak-6 retraction, the freelist finding, and the 46. But **eleven
of its statements were wrong**, and in nine of them every component had been
read correctly and the consequence was drawn without checking the last link.
Four of those were in text the coordinating session itself added during
application.

**Residual error in unmarked text.** 232 sampled claims with no correction
marker: 1 wrong (doc 01), about 0.4%. The sample favoured addresses, constants
and call structure, and was not random.

## 10. Second-pass findings that were wrong

| # | Claim (where) | What the binary shows |
|---|---|---|
| 1 | **"`CheckRoom` spins forever if `ExpandFile` fails"** (§8; doc 07 §9) | ✓ **No hang.** `CLBlockAllocator::ExpandFile` (`0x6740A0`) adds `0x100000 / iBlockSize_` to the free-block count at `0x6740B4`–`0x6740C4`, *before* any I/O, and never takes it back, so the loop always ends. Every dat is opened expandable (flag bit 2 at all four open sites), so the `Try_Delete_Oldest` arm is never reached. What a failed expansion really leaves is a free count larger than the free chain, which is then written to the header (`0x67419F`) |
| 2 | **"A sound with p = 1.0 fails one roll in 32,768"** (§4 doc 09 ✓; doc 09 §4) | ✓ **It never fails.** The constant at `0x7CAF50` is the float `0x38000100` = 2⁻¹⁵ + 2⁻³⁰ exactly, so the largest roll is 32767 × that = 1 − 2⁻³⁰. The compare at `0x5500F5`–`0x5500FE` is strict (`roll·c < p` plays), and the FPU runs at 53-bit precision (`_control87(0x10000, 0x30000)` at `0x401133`; `D3DCREATE_FPU_PRESERVE` kept), where the product is exact |
| 3 | **"The DB allocators are tail-jumps straight into the base constructors, so leaf objects are built"** (§2 leak-5 bullet; doc 11 §4b; doc 12 §0c) | ✓ Only on the `DBCache::IsRunTime() == 0` branch. `RenderSurface::Allocator` (`0x4443A0`) and `RenderTexture::Allocator` (`0x44C4A0`) call `IsRunTime` (`0x4137C0`, returns `DBCache+0x128`), and the constructor sets that byte to 1 (`0x4150C8`). At run time they jump through `render_device` vtable `+0x10` / `+0x14` to the D3D factories. So **no leaf `RenderTexture` is built**; the original statement was right. Leaf `RenderSurface`s are still built by `CreateLocalSurface`, and the leak-5 verdict is unchanged |
| 4 | **"With the `SoundSetup` patch, `rand()` stays unseeded"** (doc 09 §8, added during application) | ✓ `ClientNet::ClientNet` calls `srand(time)` unconditionally (`0x54640E`–`0x546414`; 11.6096 `0x546FCE`), from `InitNet`, before `InitUI`. There are three `srand` sites; only one had been looked at. No side effect |
| 5 | **"`PurgeResources` frees VRAM only"** (§2 table; CLAUDE.md; doc 06; doc 11 §4; doc 12 §0) | ✓ It also releases the system-memory texture shadows. The shadow is a `RenderTextureD3D`, whose purge slot (`0x800888` + 8) is `RenderTextureD3D::PurgeResource` (`0x6953B0`) → `ReleaseD3DTexture`, and `PurgeResources` tests no thrashable flag. So a device reset, or a texture-detail change (`Render::FlushGraphicsResources` `0x54D650`), drops every shadow; they are rebuilt on restore. `DiscardResourceBytes` and the periodic purge do test the flag and are VRAM-only. Neither trigger responds to memory pressure, so the structural conclusion stands; "permanent" means "between resets" |
| 6 | **"18 inert plugin slots of 52"** (§8; docs 00, 08) | ✓ **19 fail unconditionally.** `GetCurLoc` (slot 28, `0x559FD0`) was missed: both paths end in `mov eax,0x80004005; ret 0x18`. Enumerating all 52: 19 unconditional failures (slots 4, 26, 28; nine at `0x559E40`: 19, 33–36, 40–42, 48; seven at `0x559E50`: 20, 21, 38, 39, 43–45); `CastSpell` (18) always fails through a dependency; four return `S_OK` and do nothing (14 `ChangeCombatMode`, 15 `GetCombatMode`, 30 `GetVendorID`, 32 `GetSelectedStackCount`); 28 are functional. **24 of 52 cannot do what they are named for.** The count had moved 16 → 17 → 18 because each pass spotted individual stubs instead of enumerating the table |
| 7 | **"The 46 changed and the new functions grew by exactly 3,856 bytes; everything else nets to zero"** and **"at least six new functions"** (§3; doc 13 §7) | The 3,856 was a netting coincidence. Measured by padded size: the 46 changed grew **+3,264**, the new functions add **+896**, and an alignment gap ahead of the page-aligned block at 2013 `0x607000` shrank by **304** (2,160 → 1,856 bytes). 3,264 + 896 − 304 = 3,856. And the new-function list is **complete at eight** (the two dispatchers plus six), not "at least" |
| 8 | **"Unmapped rows: ≥ 467 match a named PDB function, 758 unsymbolled code, 46 nothing"** (§5; CLAUDE.md) | Whole-table census: **551** have a counterpart with a PDB proc name, **810** one with only a public symbol, **155** unsymbolled code, **9** nothing (5 new functions plus 4 IDA mid-function fragments) |
| 9 | **The failure-events table was fixed** (§4 reference; reference README) | Only partly. **21 more rows** carried a fragment of a composed message: 18 where the handler copies the payload and appends a literal (`0x1E, 0x2B, 0x3EF, 0x46A, 0x4CE, 0x4CF, 0x4F7, 0x4F9, 0x4FA, 0x4FF, 0x509, 0x50B, 0x50C, 0x50D, 0x517, 0x51E, 0x521, 0x522`), `0x4DE`/`0x4DF` (payload + `"\n"`), and `0x53B`. ✓ (three checked in the decompilation.) All 344 rows have now been re-derived by following every handler to its exit |
| 10 | **"Every function byte-identical except `Client::Client`"** (doc 14 intro) | `gmClient::gmClient` also differs (added `push 0`); doc 13 §5 already lists both |
| 11 | **"Four independent leaks, plus a structural amplifier"** (doc 11 §0, introduced when "five" was decremented) | Doc 11 documents **three** unbounded leaks (palette, null-weenie table, `IconData` on relog) plus the amplifier |

Two further second-pass statements were right in substance but rested on a link
that had not been traced; both are now traced and hold:

- **DAT sharing** (§1.3). ✓ `Client+0x70` (default 1) → `InitDatabase` →
  `gmCLCache::Init` → `CLCache+0x1EC`, whose only writers are `CLCache::Init`
  (`0x4F9D2F`) and the constructor (`0x4FC436`, sets 1). All four open sites read
  that byte. The earlier note that the portal is opened with `(lru != 0) + 2`
  had dropped the conditional `or ecx,4` at `0x4F9EC0`: **the portal is opened
  read-only by default too.**
- **`-rodat` default.** ✓ `ebp = 1` at `0x412B7C`, stored at `0x412BB3`.

## 11. Refinements to second-pass findings

**Palette (§1.1).** The conclusion is unchanged; the wording is tightened.
- It is every *copied* surface of a part that received the palette, not only
  "textured" or "palettized" ones: `CSurface::UsePalette` tests only `+0x20` and
  the handler, and `CSurface::Serialize` sets handler 1 on every load
  (`0x53673D`). A part gets the palette when one of its surfaces has a matching
  original palette ID (`DetermineBasePal` `0x50DC80`). If no part matches, the
  `m_pals` slot is the sole holder and `DestroyPals` itself performs the doubled
  delete. So the hazard does not depend on DAT content.
- "On most palette releases" should read "once per manufactured palette, at its
  final release".
- `~ClientCharGenState` also double-deletes under the six-byte patch (sole
  reference, 1 → 0 inside `releasePalette`).
- Two reference takers were missing from the accounting: the surface copy
  constructor's `copyRef` of the source's own palette (`0x536F1B` in 11.6096, a
  cache palette) and Morph's AddRef (`call [edx+0x10]`, 11.4186 `0x518DEC`).
  Counts still balance.
- **One ordering does end in `DBObj::Release`:** the paper doll.
  `gmPaperDollUI::RedressCreature` (11.4186 `0x4A3BC0`) morphs a copy that
  shares the player's surface objects, so `RestorePalette` on the copy strips
  the palette from the player's own surfaces, and on that object's later
  teardown `shiftPal` is the last reference. Narrow; it does not rescue the
  six-byte patch.
- **What the second delete executes.** `Palette`'s destructor chain ends in
  `DBObj::~DBObj`, which stores the `DBObj` vtable (`0x7951E0` / `0x7961E0`) at
  `+0` just before `operator delete`. If that dword survives the free, slot
  `+0x18` is `DBObj`'s deleting destructor (`0x415470` / `0x415710`), which frees
  the 72-byte block again. The 8 KB colour buffer is freed once only.
- **Static facts bearing on why the six-byte patch runs.** `operator delete` is
  `jmp [0x79227C]` → MSVCR70.dll. `MajorSubsystemVersion` 4.0, no load-config
  directory, `HeapSetInformation` and `HeapCreate` not imported, no allocator
  layer or fill pattern in the image. A second thread exists (the `CLCache`
  worker). These fit the "detected and ignored" hypothesis; they do not prove it.
- Unlabelled addresses: `0x557660` (§1.1) is 11.4186, 11.6096 is `0x5582A0`;
  CLAUDE.md's `0x43B9FB` is 11.4186, 11.6096 is `0x43BC3B`.

**Patches and caves (§1.5).**
- **The recommended cave contains 43 relocation fixup sites** in each build
  (`0x6B582A`…`0x6B5D26`; `0x6B676A`…`0x6B6C66`). They are inert only while the
  image loads at `0x400000`. Code written over them is safe under the default
  loader behaviour and would be corrupted if the image were ever rebased.
- Fix 2: `Remove()` is called on the object itself; `AddObjectToBeDestroyed` is
  the call made on content IDs. Partial evaluation: `Remove()` reaches the plugin
  (`call [ecx+0x28]`) and UI notices; `AddObjectToBeDestroyed` writes
  `this+0x158`, `+0x15C`, `+0x1E4`, not `weenie_object_table`.
- Leak 6: the cache is "freed only by the destructor" (it is popped by
  `InternalCreateItem`).
- Borderless: "uncovered strips" is inference; the code shows only that the
  window size is padded by frame metrics when the windowed byte is set.
  `ChangePresentation` has two early exits (`0x43A2DE`, `0x43A323`), a fourth
  route in (console command `UpdatePresentation`), and builds its style at
  `0x43A337` / `0x43A33C` (`and eax,0x7F360000; add eax,0x12CA0000`) — the second
  site a borderless patch needs.
- `PurgeResources` is also called from `ShutdownDevice`,
  `ShutdownRenderingSystem` and `StartupRenderingDevice`.

**Memory (§2).**
- Freelists: nine DBObj types override the release slot (Font, FontLocal,
  EnumMapper, RenderMesh, RenderMaterial, MaterialInstance, MaterialModifier,
  RenderTexture, RenderTextureD3D); 59 use the stub. 65 registrations is right
  for the table, but **only 56 caches are constructed**: live totals are
  Σideal **1,277** / Σmax **3,821**. `m_bRecycle` is 0 in all 65. Only category 6
  or 10 `RenderSurface`s are freelistable. `Destroy` is also called at the top
  of `UnPack` for 13 pack types and from `GetFreeObj`; the point that matters,
  that `FreeObject` does not call it, holds. `CGfxObj::InitLoad` prunes the
  drawing BSP; everything else is kept.
- "No MANAGED texture path": there is one, a 1×1 texture in
  `RenderDeviceD3D::GetD3DResources` (`0x5A0B3A`).
- Texture detail, precisely: the stored value is inverted (VeryHigh = 0 …
  VeryLow = 4) and the shift is `max(v − 1, 0)`, so **VeryHigh and High share
  shift 0**. Landscape shifts are effectively `{0,0,1,2,4}`: Low → VeryLow is
  16× in area, not 4×. The 8-pixel floor applies only when the shift is non-zero.
- `g_nTotalSurfaceRemoteBytes` is write-only too.
- Landblock estimates recompute to about 0.76 / 1.4 / 2.9 MB at r = 8 / 15 / 25.
- The hidden-window surface release is conditional on flag bit 14.

**Defects (§3).**
- **Level updates.** ✓ mechanism; consequence now established. The guard skips
  when the object is the item in the client's own pending inventory request
  (`prevRequestObjectID`, `0x870EC4`) or is player-owned, which includes the
  player. So the private forms, which target the player, write nothing through
  cases 2/3: the constantly arriving vital updates are harmless. Only skill IDs
  reach 26/32/44. What reads those fields: `_monarch` only via the radar blip
  shape; `_house_owner_iid` in hook checks; `_pet_owner` nothing. The heavier
  case is a *public* `0x2E6` / `0x2EA` overwriting container or wielder on an
  object the player does not own. No intended overload exists; the other eight
  instantiations emit no call.
- **Half-assembled ephemeral blobs.** Mechanism confirmed, wording too strong.
  A sequence clears itself once the stamp is ≥ 0x8000 ahead (replace branch at
  `0x54A6C1`). Single-fragment blobs cannot wedge. The client never originates
  an ephemeral blob, so it needs a server that marks a message over 448 bytes
  ephemeral.
- **`CreateObject` strand.** Only the physics object is in no table; its weenie
  is registered, and `HandleCreateObject` still calls `enter_world`.
- **Component index 8** (doc 04) does not walk the vtable as a list: the list
  head is vtable slot 0, which is code.
- **`0xF630`**: the "rent" label rests on one of 140 folded names. ACProtocol
  calls it `Character_SetPlayerVisualDesc`; it is a no-op here.
- **`NoticeHandlerVtbl`** has 24 slots, not 21 (doc 05, unmarked).

**Build diff (§3, §5).**
- "Inert, never read" for the data-rate constants: each `LOWEST_DATA_RATE` is
  read once, by a third initializer that copies it to a global nothing
  references. 169 `.obj`s carry the constants: 117 through the 234 changed
  initializers, 52 as static `.data` pairs.
- Doc 13 §4: "471 distinct step values" does not reproduce (223 distinct deltas
  over 9,796 unique-site procs); non-decreasing is 98.64%; the shift starts at 0
  and ends at +0xF10. The unique-site count is **9,796** (strict masking) or
  9,784 (the tool's masking).
- Transplant error rates, now a whole-table census rather than a sample:
  `exact` 0 / 9,520; `verified` 423 / 23,783 (1.8%; 7 outside `$E`);
  `predicted` 786 / 1,259 (62.4%; 15% outside `$E`).
- CLAUDE.md "decoded" section: `0x43` has no switch case, so it acts only before
  the switch; the abort needs a combat system and a repeat attack in progress.
  With the corrected table the "94% share a word" denominator is 337, not 339.

**Smaller items.** Doc 08: there are two `ParseCommandLine` overloads (`+0x14`
and `+0x18`), neither with a direct caller; `m_instance` has 16 relocated
references; `UIQueueManager::UseTime` also calls slot `+0x1C` on every
registered `ClientSystem`; 727 of the 730 `.cpp` paths lie under the four roots;
the minimum string block is `0x24` narrow / `0x34` wide; §15's last paragraph is
stale. Doc 10: the DH strings share 58 leading nibbles and differ in the last 6;
`NetKeyExch::Pack` / `UnPack` are vtable slots, so "no call sites" should read
"no direct call sites". §8 named `DiskDev::CheckRoom`; the function is
`DiskController::CheckRoom`.

## 12. New findings

### 12.1 Running many clients

| Finding | Evidence | Confidence |
|---|---|---|
| **DAT open table** ✓. Portal and highres: flags `2 \| 4·ro`; local and cell: `3 \| 4·ro` (cell gets bit 8, create, only if the file does not exist). `Open_File` maps bit 4 to `GENERIC_READ`, always `FILE_SHARE_READ`, and `OPEN_EXISTING` (`CREATE_ALWAYS` only with bit 8). By default N clients share one directory. `-rodat <any value>`, including `on` and `off`, means read-write | flag sites `0x4F9EB6`, `0x4F8D6C`, `0x4F8889`, `0x4FA2E3` (11.6096 `0x4FAA56`, `0x4F990C`, `0x4F9429`, `0x4FAE83`) | high |
| **A failed DAT open is not retried.** Portal: box `0xC9`, `Init` fails. Local: silent exit on a failed open, box `0xCA` if not found. Cell: box `0xC9`, `_exit(0)`. Highres: silently skipped. DATs are searched in four steps (`LookFile::LookForFile`, `0x671960`): the given path, the current directory, `%PROJECT_DAT%`, then an HKLM registry value if a key is set (whether any caller sets one was not traced) | — | high |
| **Read-only clients exit on a server DAT patch** ✓. Every write is gated on `DiskController+5` (`SaveDataEx` `0x671116`). A DDD data message still queues a save; it fails; `CLCache::OnSaveRequestFinished` (`0x4FC310` / `0x4FCEB0`) shows box `0xCF` and calls `Turbine::Debug::Abort`. To take a patch, run one client alone with `-rodat 1` | — | high for the client side; what servers send is unknown |
| **Background clients are throttled to about 10 fps** ✓. `Device::DoFrameSleep` (`0x438FB0` / `0x4392B0`): `Sleep(0)` when active; when `m_bIsActiveApp` is 0, sleeps to pad the frame to 99 ms. The 99 is hard-coded. The loop itself is unconditional: `Client::UseTime` runs network, simulation, draw and `EndFrame` every pass, **even when minimised** (`m_bIsMinimized` is read only inside `WndProc`) | bytes `83 F8 63 73 07 BE 63 00 00 00 2B F0` at `0x438FCB` / `0x4392CB` | high |
| **Lever, untested: lower the background rate.** Replace those 12 bytes with `BE <N le32> 2B F0 73 02 33 F6 90` (N ms per frame; 250 → `BE FA 00 00 00 …`). Same logic, falls through to `push esi` at `0x438FD7`; no relocation in range. Network handling runs in the same loop, so a lower rate delays it | — | bytes ✓; effect untested |
| **One named object is shared by all clients:** `midiSetup` creates the auto-reset event `"Wait For Buffer Return"` ✓ (`0x5537F7` / `0x554417`). One client's signal can release another's 2 s wait | string `0x7CB308` | high for the fact |
| **No other instance limiter exists.** FindWindow, OpenMutex, OpenEvent, OpenSemaphore, OpenFileMapping, EnumWindows and Toolhelp are not imported, and the names do not occur in the image | — | high |
| **Preferences.** Path: `-prefs`; else `<cwd>\UserPreferences.ini` if it exists; else `<My Documents>\Asheron's Call\UserPreferences.ini`. Read once at startup; written at exit, by a console command, and by `SaveKeymap`. Concurrent clients: last writer wins. A per-client `-prefs <file>` isolates the settings; the keymap, journal, layout and screenshot files follow the prefs file's *directory*, so each client needs its own directory to separate those | `gmClient::gmClient` `0x402721`; `UserPreferences::Save` `0x437F30` | high for path, medium for save semantics |
| **UDP port**: OS-assigned by default (`Net.UserSpecifiedPort` 0), so no conflict | `ClientNet::InitAddresses` `0x544B00` | high |
| **Each start deletes its own log** (`DeleteFileA` in `TextFileOutputHandler`'s constructor, `0x40EFA1`) | — | high |
| `SetThreadExecutionState(ES_CONTINUOUS\|ES_SYSTEM_REQUIRED)`: each client blocks system sleep. `Display.SyncToRefresh` defaults to 0 and `Flip` retries `Present(DONOTWAIT)` with no sleep. `Sound.PlaySoundOnlyWhenActive` (default 1) mutes background clients | — | medium |

### 12.2 Memory

| Finding | Evidence | Confidence |
|---|---|---|
| **Recoloured surfaces never share a texture** ✓. `ImgTex::CreateCombinedTexture` (`0x540420`) builds its key from the palette and texture IDs only when the palette has a cache maintainer (`+0x20`). A manufactured palette gets key 0, and a key-0 result is never inserted into `texture_table` (`0x5404BD`–`0x5404C1`); it goes to `custom_texture_table`. So every recoloured surface of every object gets its own ARGB texture. Per-object texture memory scales with the number of recoloured objects in view | — | high on mechanism; size unmeasured |
| **Freelisted objects are reused without reloading** ✓. A freelisted object stays in the cache hash; `GetIfInMemory` takes it off the freelist, and `BlockingGet` (`0x418670`) then calls only vtable `+0x28` because the loaded flag is clear. Nothing is reloaded and nothing leaks on reuse. The freelist is a working cache; shrinking it trades memory for disk reads | `0x418729`–`0x418748` | high |
| **Motion queues grow on objects more than 96 m away** ✓ (mechanism). Every motion message does `new 0x10` in `CMotionInterp::add_to_queue` (`0x527B80`) and again in `MotionTableManager::add_to_queue`. The queues drain only for active objects, and `update_object` clears the active bit every tick when `player_distance > 96.0` (`0x515D98`–`0x515DB2`). Memory returns when the object is deleted or comes within range | — | mechanism high; rate unmeasured (estimate 0.35–0.7 MB/hr per sustained message per second) |
| Untested fix for the above: at `0x528455` / `0x529065`, `8B 81 90 00 00 00 85 C0 75 05` → `F6 81 AC 00 00 00 80 90 75 05` flushes for inactive objects instead of cell-less ones. It would also flush motions on wielded (parented) objects | bytes ✓ | design only |
| **Texture detail also selects the source art.** `ImgTex::GetSurfaceDID` (`0x53F0E0`) uses the high-res level only when `client_highres.dat` is loaded and `EnvironmentTextureDetail` is VeryHigh | — | high |
| **Preference keys** (`UserPreferences.ini`, `[Render]`): `EnvironmentTextureDetail` and `LandscapeTextureDetail` take VeryLow, Low, Medium (default), High, VeryHigh; `LandscapeDrawDistance` takes VeryLow=3, Low=5, Medium=8 (default), High=11, VeryHigh=15, Extreme=25. A **number is a 0-based index**, not a value: `LandscapeDrawDistance=8` is out of range and gives radius 3 | `GRPTypedVariableObject::SetFromString` `0x435870` | high |
| **Dead preferences.** `SceneryDrawDistance` and `LandscapeDetailTextures` are registered keys with no consumer. `ModelDetail` and `MaxHardwareClass` are `RenderPrefs` fields with no references and are not settable keys (✓ no `ModelDetail` string exists in the image; `Render.MaxHardwareClass` is never registered). No key-shaped string is a cache-size, residency or freelist setting; the count of such strings depends on the rule (61 to 64) | — | high |
| **Freelist patch designs, untested.** (a) Drain after 30 s idle: `3B 86 F8 00 00 00` → `83 F8 00 90 90 90` at `0x416829` / `0x416AC9` ✓ bytes. (b) No freelists: `74 1E` → `EB 1E` at `0x41671F` / `0x4169BF` ✓ bytes, every object destroyed on last release. The constructor variant (`B0 01` → `B0 00` at `0x41729F` / `0x41754F`) also clears two other flags and is not recommended | — | designs only |
| **Radius below 3.** `LScape::SetMidRadius` accepts r ≥ 1; the INI can only select table values, so a smaller radius needs the table entry changed (file `0x3CA988` / `0x3CB740`) | — | untested |
| **Sticky texture-scale global.** `CSurface::InitEnd` loads the `ImgTex` without setting `fCurrentTextureScale`, so a non-palettised texture first loaded after a landscape build ignores the preference until the next flush | `0x53642E` | medium |
| `CLCache::UseTime` never releases the DDD queue's blob reference (0x50 B plus payload per DDD message). Negligible | `0x4FC09E` / `0x4FCC3E` | high |

**Settled negatives** (the questions §7 left open):
- **`m_PendingGets` does not grow in normal play.** A request is created only
  for an ID that is neither in memory nor in the local DAT; with complete DATs
  the table stays empty.
- **`CLandCell`: no defect.** Its `Release` slot is `mov eax,1; ret` by design,
  and the only release of a land cell is the virtual call at `0x455A0A`. The
  over-release lead in doc 11 §9 is closed.
- **No new unbounded leak** across all 168 message handlers and the 16 SmartBox
  opcodes. This negative rests mainly on reading the decompilation; only the
  items reported here were re-verified in the binary.

### 12.3 Defects and facts

| Finding | Evidence |
|---|---|
| **Use-after-free in the contract tracker** ✓. `CPlayerSystem::UpdateContractTracker` (`0x55F190` / `0x55FF00`) frees the hash node in `remove` (`0x55F1E9`, which calls `operator delete`) and then writes seven dwords into it (`0x55F229`–`0x55F256`). Trigger: opcode `0x315` with the delete flag for a tracked contract | high |
| **The UI-queue ephemeral path is dead code** ✓. `GetOrderingType` returns `hi & 0x1F000000`, and `UIQueueManager::UseTime` compares that with `0x80000000` at `0x55D382` (11.6096 `0x55E0A2`). Never equal, so `ProcessEphemeralNetBlob` is not reached from there. Doc 11 §2 lists it as a live feeder of the null-weenie table; only `HandleOrderingForBlob` is | high |
| **Two more functions changed behaviour between builds** ✓. `CPhysicsObj::track_object_collision` (`0x513F10` → `0x514A10`) and `report_collision_end` (`0x514620` → `0x515120`) are byte-identical except that they read `PhysicsTimer::curr_time` (`0x8EDE60`) in 2013 and `Timer::cur_time` (2015 `0x8379A8`) in 2015. Invisible to every earlier diff, which masked relocated operands. Gameplay effect not analysed | high |
| **`tools/binary_diff.py` over-masks.** It zeroes the disp32 of indirect calls (2,586 non-relocated sites) and all relocation targets. A rel32-only rule still yields exactly 46, so nothing else hides this way | high |
| **Exactly eight functions are new in 2015**: `0x466D20` (UI property helper; caller `gmSpewBoxUI::Update`), `0x5B7F80` (`AllegianceHierarchy::Add` helper), `0x5D4740` / `0x5D4750` (Hear PK Deaths get/set), `0x6A56F0` / `0x6A5790` (opcode `0x317` / `0x318` dispatchers), `0x6F2BF0` / `0x6F2E30` (Enlightenment string-ID initializers) | high |
| **A fourth run of command IDs** shifted too: 28 individually referenced constants at 2013 `0x7E34D4`–`0x7E3540`, used by `ACCmdInterp::InitializeEmoteInputActionHash` (the two below ordinal `0x10F` are unchanged; it is not a bounded table). The data diff is now fully classified, with nothing unexplained. One detail was corrected while writing doc 13: the `.rdata` "block that moved" is the 16-byte `D3DXTex::CCodecDXT` vtable (2013 `0x7ECE08` → 2015 `0x7EE1B4`); the data around it shifted uniformly | high |
| Opcode `0xA0` filters seven codes before `HandleFailureEvent` (`0x1E, 0x2B, 0x3EF, 0x43E, 0x46A, 0x4CE, 0x4CF`; `0x55B37F`–`0x55B3C7`). `0xC3 Item_GetInscriptionResponse` is parsed and discarded | high |
| `acpl.dll` / `pl.dll` receive every raw datagram: `LogWireDataReceived` after `recvfrom` (`0x542602`), `LogWireDataSent` after `sendto` (`0x541B8D`) | high |
| The plugin is called back on trade close (`IACPlugin +0x40`, `0x56DEB1`) and trade complete (`+0x50`, `0x575091`) | high |
| Net queue 2 has a producer and no consumer (`Client::InitNet` creates queues 2, 10, 9, 4, 5; only 4, 5, 9, 10 are read). Whether any server message uses group 2 is unknown | candidate |
| Server pop-up dialogs (`0x4`) stack with no timeout or de-duplication (`new 0x690` each). Matters only on unattended clients | not re-checked |
| A failed DAT expansion corrupts the free-space count (what item 1 of §10 leaves behind). The LRU bit in the open flags is requested and never read | high / medium |
| Doc 01: there are **191** static-initialised copies of `MIN_QUANTUM` / `MAX_QUANTUM`, not 100 (100 is the named count). Only three globals are ever read | high |
| Another BinDiff mis-port: the new helper `0x5B7F80` is labelled `AllegianceHierarchy::GetPatron` | high |

## 13. Data files corrected in this pass

- **`failure_events_11.4186.tsv`**: 21 rows (§10 item 9).
- **`s2c_dispatch_11.4186.tsv`**: 19 rows' `handler_fn` (17 that named the first
  callee, 2 COMDAT aliases).
- **`protocol_enums.tsv`**: `NetAuthType.GlsTicket` was misread as decimal
  (binary: `push 0x40000002` at `0x403135`). Three upstream errors, corrected
  from the PDB: `EnchantmentMask` (four identical rows), `ItemType.CraftFletchingBase`
  (`0x1000000`), `SubscriptionStatus` (4 and 8).
- **`symbol_transplant_11.6096.tsv`**: 2,581 rows corrected or named from a
  whole-image reference map (1,220 wrong named rows; 551 unmapped rows named
  from PDB procs; 810 from public symbols). ✓ on a 75-row sample tested by an
  independent method. New confidence values record how each row was derived:
  `mapped` 1,733, `mapped-changed` 35, `mapped-public` 810, `new` 8 (all eight
  new functions) and `exact-dataref` 2 (the two functions that changed only a
  data reference), leaving `exact` 9,518, `verified` 23,359, `predicted` 463
  and `unmapped` 159. The scripts that built the map are kept in
  `tools/refmap/`. Re-run from the repository afterwards, they reproduce the map
  pair for pair, and the corrected table agrees with it on every named row.
  That agreement is a consistency check, not independent evidence, because the
  table was corrected from the same map. Eighteen of the map's 38,671 pairs
  were entered by hand (see `tools/refmap/README.md`).

## 14. Not checked in the third pass

- Nothing was executed. Every patch in §12 is a design.
- What any server actually sends: DDD data, the level-only opcodes, ephemeral
  blobs over 448 bytes, net-queue group 2.
- Anything needing the DAT files.
- MSVCR70 internals and OS heap behaviour.
- The gameplay effect of the two timer-reference changes.
- The examine-text builders, `PlayerModule::UnPack`, housing and chess handler
  bodies, read line by line.
- String reference counts beyond the per-frame and per-message paths.

## 15. Refinements made while the third pass was applied

The editors re-checked each unmarked item before writing it. Where the binary
disagreed with the wording above, the documents carry what the binary shows, and
the entries above were amended. For the record:

- **`-prefs` isolation.** The keymap, journal, UI-layout and screenshot files
  follow the *directory* of the preferences file, not its name.
- **Failed DAT opens.** A local DAT that is not found, or an unknown language,
  shows box `0xCA`; only a found file that fails `InitFile` exits silently.
  `Open_File` uses `CREATE_ALWAYS` when flag bit 8 is set.
- **The "fourth command table"** is 28 individually referenced constants, not a
  30-entry table.
- **The `.rdata` "block that moved"** is the 16-byte `D3DXTex::CCodecDXT` vtable.
- **`LOWEST_DATA_RATE`**: one of the 169 copies (`0x83E6F8`) also has its address
  taken as an end-of-array pointer (`0x760BEA`); that loop never reads it.
- **`ModelDetail` / `MaxHardwareClass`** are not registered preferences.
- **The vertex-declaration search** in doc 15 found five `call [reg+0x158]`
  sites per build, three of them D3DX device calls; the other two are
  game-object vtable calls.
- **The plugin table**: which folded name sits in stub slots 15 and 30
  (`GetCombatMode` / `GetVendorID`) is inference from `CastSpell`'s use of
  `+0x3C`; it cannot be recovered from the vtable.
- **Symbol table**: all eight new functions are now labelled `new`.

**Noticed during application, then fixed** (each checked in the binary first):
- **Doc 10 §2.3, `QTIsaac::srand` "dead — no call sites".** ✓ It is unreachable
  virtually too. `QTIsaac` objects are constructed only in
  `CryptoSystem::CryptoSystem` (`0x65FC3D`), and the only virtual calls made on
  them use slots 0, `+0x4`, `+0xC` and `+0x10`; `srand` is slot `+0x8`
  (vtable `0x7FDABC`). The doc now says so, with the limit of the check.
- **Doc 06, `@render radius <5-25>`.** ✓ Real, and wider than the table: the
  handler accepts any integer from 5 to 25 (`0x455CAA`–`0x455CB2`) and passes it
  to `ModifyPreference` on `LandscapeDrawDistance`. It cannot go below 5.
- **Doc 08 §2, "one per translation unit".** ✓ Holds: the 191 `MIN_QUANTUM`
  thunks sit in 191 different `.obj` modules, never two in one. The paragraph's
  leading "100" is now 191.
- **Doc 13 §7, call-edge figures.** The 43,530 / 130 measurement is now labelled
  as taken against the pre-correction symbol table, and the table-independent
  third-pass measurement is given beside it: 85,370 rel32 edges all consistent,
  and 92,655 relocated operands consistent apart from the three sites in the two
  timer functions. Re-run afterwards from `tools/refmap/fin1.py` with the same
  result; not measured by an independent method.
- **Doc 13 §7, "13% of functions occur at several sites".** Replaced: under the
  strict rule it is 10,004 of 20,271 (49%), which agrees with §4.
- **Symbol table.** `track_object_collision` and `report_collision_end` now
  carry the confidence value `exact-dataref`.

## 16. Found after the third pass (2026-11-29)

- **Doc 02 §2, "`0x8000` is never sent".** ✗ Wrong, and all three passes left it
  standing. `ClientNet::LogOffServer` (`0x543EF0`) builds the header inline and
  sends it once per connection, from four call sites. ✓ in the binary. ✓ in the
  retail captures now on the share (`../resources/Logs Unpacked`): 2,040 client
  packets have header flags exactly `0x8000`, and no server packet has the bit.
  The claim rested on a text search of the decompilation for `CEmptyHeader`. The
  inlined constructor appears there under another name for the same folded
  vtable. Reported from a session working in another repository.
- **Doc 02 §2, "`0x400` is never sent".** ✓ Holds. The folded header vtable is
  stored at 22 places in `.text`; the only one that also stores mask `0x400` is
  the stream constructor. No captured packet carries `0x400` in either
  direction.
- **New tool:** `tools/pcap_header_flags.py` produced the capture counts
  (4,563 files, 44.8 million client and 96.2 million server packets).

## 17. Memory attribution from the DAT files and captures (2026-11-29)

The record is `2013-09 11.4186/docs/16-memory-attribution.md`; the scripts are
in `tools/memattr/`. Two agents traced the in-memory size rules, and the
coordinating session re-checked the ones the result rests on (✓).

- **New.** The game world is about 150 MB of system memory for a typical
  outdoor client at default settings, led by merged terrain textures and
  per-object recoloured textures. Most of an observed 550–650 MB is therefore
  not world content.
- ✗ **CLAUDE.md, draw-distance lever**: "the blocks pin the distinct textures
  and meshes". Static objects, buildings, scenery and server objects exist only
  in the nine blocks around the player. ✓ `init_static_objs` `0x530A46`,
  `init_buildings` `0x52FD86`, `LScape::get_landblock` `0x505EE6`,
  `get_block_orient` `0x504F90`. Draw radius 8 → 3 saves about 3 MB.
- ✗ **Doc 11 §4**: the system-memory texture "holds the full mip chain". It
  holds one level, or up to four for DXT (doc 06 already had this).
- ✗ **Docs 06 §11 and 11 §4, CLAUDE.md**: "every texture keeps a system-memory
  shadow". A palettised image has no Direct3D texture. ✓ `0x53EDD4`.
- ✗ **Doc 07 §11**: landblock records are 252 bytes, not 248. ✓ all 65,025
  records in the DAT.
- **Terrain rule.** ✓ key `0x532170`; one texture per code, no rotation sharing
  `0x503070`; edge `(1024 >> shift) / size`, floor 8, `0x5049B0`–`0x5049D8`;
  `X8R8G8B8`, one level, `0x54036F`; built at load, `0x53F389`.
- **Recolour rule.** ✓ format `0x540277`; one texture per copied surface with a
  palettised image; built for every created object, pack contents included
  (`ACCObjectMaint::CreateObject`, from the decompilation).
- **Dungeons release the terrain grid.** ✓ `0x455A5E`.
- **Unchanged in 11.6096.** ✓ all 51 functions used carry class `exact`.
- **Not re-checked** (one agent trace each): the per-model and per-cell size
  formulas, the interior-cell visibility rule, lazy creation of device copies,
  and the retained terrain sources and merge buffers.
- **An interim figure was wrong and never reached a document.** A progress
  note said the scenery generator yields 38,000–54,000 objects in the default
  grid. That is what the generator would produce for every block; the client
  builds scenery for nine blocks only, a few hundred objects.
