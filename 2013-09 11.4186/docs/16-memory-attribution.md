# 16. Where the memory goes — an accounting from the DAT files and retail captures

(Added 2026-11-29.) Earlier documents established that the client keeps what it
loads, but could not say how much each kind of content costs, because the DAT
files were not available. They are now (`resources/Dats`, beside this
repository), and so are 4,563 retail captures. This document sizes the game
world's share of a client's memory.

- **Content** comes from the DAT files: every texture, model, landblock and cell
  record was parsed, and each parser was accepted only if it consumed every
  record of its type to the last byte.
- **Sizes in memory** come from the binary: allocation sizes and loops read in
  11.4186. All 51 functions the rules rest on carry class `exact` in the
  11.6096 symbol table, so the rules hold for both builds.
- **What a client is shown** comes from the captures: 492 hours of play in 426
  sessions, replayed to find which server objects a client held at each moment.

Nothing was executed. Addresses are 11.4186. Sizes are requested bytes; 1 MB is
2²⁰ bytes. The scripts are in `tools/memattr/`.

---

## 1. Result

World content at the default settings (landscape detail Medium, environment
detail Medium, draw radius 8), in MB of system memory, over the captured play
time:

| | Outdoors (64% of the time) | | | Dungeons (36%) | | |
|---|---|---|---|---|---|---|
| | 10th pct | median | 90th pct | 10th pct | median | 90th pct |
| Merged terrain textures | 35 | 68 | 124 | 0 | 0 | 0 |
| Terrain source textures and merge buffers | 20 | 23 | 33 | 25 | 25 | 25 |
| Recoloured object textures | 6 | 35 | 154 | 3 | 14 | 108 |
| Shared object and building textures | 4 | 8 | 12 | 2 | 4 | 9 |
| Models and their meshes | 3 | 6 | 10 | 1 | 2 | 5 |
| Server objects (instances, palettes) | 1 | 2 | 10 | 0 | 2 | 14 |
| Static objects, scenery, buildings, cells | 1 | 3 | 3 | 0 | 0 | 1 |
| Landblock grid | 1 | 1 | 1 | 0 | 0 | 0 |
| **Total** | **89** | **149** | **319** | **32** | **49** | **168** |
| Direct3D device copies of the textures and meshes | 71 | 150 | 360 | 5 | 20 | 120 |

Each row's percentiles are taken separately, so a column does not add up to its
total.

What this shows:

- **Two things dominate: merged terrain textures and per-object recoloured
  textures.** Everything else in the world is small. All the static objects,
  scenery, buildings and interior cells near a town come to a few megabytes.
- **The world accounts for about 150 MB of a typical outdoor client at the
  default settings**, and about the same again in device copies. Whether the
  device copies count toward an observed process size depends on the driver and
  on which counter was read; that cannot be told from the files.
- **So most of an observed 550–650 MB is not world content, if the settings are
  the defaults.** The remainder is everything in §5: the process baseline,
  the Direct3D runtime and driver, the UI, sound, animation, heap overhead,
  anything injected into the process, and the palette leak (doc 12), which adds
  about 20 MB per hour until restart.
- **At landscape detail High or VeryHigh the picture changes**: terrain alone is
  270–600 MB near the four towns checked (§2).

---

## 2. What each setting buys

Median and 90th-percentile world content, MB of system memory, outdoors:

| Landscape detail | Environment detail | Radius | Median | 90th pct | Device copies, median |
|---|---|---|---|---|---|
| Medium | Medium | 8 | 149 | 319 | 150 |
| **Low** | Medium | 8 | 95 | 223 | 80 |
| **VeryLow** | Medium | 8 | 79 | 202 | 58 |
| **High** | Medium | 8 | 357 | 698 | 422 |
| Medium | **Low** | 8 | 117 | 208 | 108 |
| Medium | **VeryLow** | 8 | 109 | 193 | 98 |
| Medium | **High** | 8 | 270 | 743 | 308 |
| Medium | Medium | **3** | 146 | 312 | 148 |
| Medium | Medium | **25** | 174 | 363 | 162 |
| Low | Low | 5 | 65 | 117 | 40 |
| VeryLow | VeryLow | 3 | 40 | 61 | 9 |

- **Landscape texture detail is the largest fixed lever.** Medium → Low saves
  about 54 MB at the median, and more near towns. High costs about 208 MB more
  than Medium.
- **Environment texture detail is the largest variable lever.** It scales the
  recoloured textures, so it matters most where there are many creatures:
  Medium → Low saves 32 MB at the median and 111 MB at the 90th percentile.
- **Draw distance is a weak lever.** Radius 8 → 3 saves about 3 MB. Radius 25
  costs about 25 MB. §3.1 explains why.
- In a dungeon the landscape settings do nothing, because the terrain grid is
  released (§3.1). Environment detail Medium → Low takes the median from 49 MB
  to 37 MB.

Terrain alone at four towns and one stretch of open land, MB of system memory:

| Landblock | Near + far textures at radius 8 | High | Medium | Low | VeryLow |
|---|---|---|---|---|---|
| `A9B4` (Holtburg) | 137 + 208 | 600 | 150 | 38 | 2.7 |
| `F75C` | 110 + 143 | 476 | 119 | 30 | 2.1 |
| `C6A9` | 85 + 141 | 376 | 94 | 24 | 1.7 |
| `7D64` | 59 + 135 | 270 | 68 | 17 | 1.3 |
| `8080` (open land) | 28 + 153 | 150 | 38 | 10 | 0.8 |

---

## 3. The rules

### 3.1 What is resident: only the 3×3 blocks hold objects

`LScape` keeps a grid of `(2·radius + 1)²` landblocks centred on the player's
block. `LScape::get_block_orient` (`0x504F90`) gives each block a level of
detail from its distance `d` in blocks (the larger of the x and y distances):

| d | Cells per side | What the block holds |
|---|---|---|
| 0–1 | 8 | terrain, static objects, buildings, scenery |
| 2 | 4 | terrain and the landblock-info record |
| 3–4 | 2 | the same |
| 5 and over | 1 | the same |

- `CLandBlock::init_static_objs` (`0x530A40`) and `init_buildings`
  (`0x52FD80`) both begin `cmp [esi+0x48],8` / `jne` to their exit
  (`0x530A46`, `0x52FD86`). Scenery is generated inside `init_static_objs`. So
  static objects, buildings and scenery exist **only in the nine blocks around
  the player**, whatever the draw radius.
- A block that drops below 8 cells per side destroys its static objects and
  buildings and releases its cells (`CLandBlock::notify_change_size`,
  `0x5302C0`).
- Blocks further out cost about 1–9 KB each for terrain geometry, and their
  terrain textures are a sixteenth of the area (§3.2). **That is why the draw
  radius barely matters.**
- **Server objects follow the same nine blocks.** `LScape::get_landblock`
  (`0x505E40`) returns a block only if it has 8 cells per side
  (`cmp [edx+0x48],8` at `0x505EE6`). An object whose cell cannot be found goes
  to the lost-cell list, and `CObjectMaint::AddObjectToBeDestroyed`
  (`0x508F70`) destroys it 25 seconds later unless it comes back.
- **Indoors the terrain grid is released.** `CellManager::ChangePosition`
  (`0x4559B0`) calls `LScape::release_all` (`0x455A5E`) when the player's cell
  is an interior cell that is not flagged as seen from outside. The terrain
  source textures stay loaded.
- Interior cells are loaded by visibility, not by block. Outdoors they are the
  cells listed by the building portals of the nine blocks; indoors, the
  player's cell and its visible-cell list. (From one agent trace; not
  re-checked.)

### 3.2 Terrain textures

Every land cell draws with one merged texture, chosen by a code built from its
four corners (`CLandBlockStruct::GetCellRotation`, `0x532170`): the terrain type
and road bits of each corner, plus a size value that is 1 in a block with 8
cells per side and 4 in any other.

- **One texture exists per distinct code in the grid.** `LandSurf::SelectTerrain`
  (`0x503070`) looks the code up in `surf_info` and counts a reference, or
  builds a new texture. In this region's mode it uses the first code only, so a
  rotated cell does not share.
- **Its edge is `max(8, (base_tex_size >> shift) / size)`**
  (`TexMerge::MakeNewSurface`, `0x5049B0`–`0x5049D8`). `base_tex_size` is 1024
  in this DAT's region record. The shift comes from the table `{0,1,2,4,8}` at
  `0x7C638C`, which gives 0 for High and VeryHigh, 1 for Medium, 2 for Low and
  4 for VeryLow.
- **It is 32 bits per pixel, one level.** `ImgTex::LoadCSI` (`0x540340`) creates
  it as `X8R8G8B8` (`push 0x16` at `0x54036F`), and
  `ImgTex::CreateLScapeTexture` (`0x540520`) forces the environment shift to 0.

| Landscape detail | Near texture (the nine blocks) | Far texture |
|---|---|---|
| High, VeryHigh | 1024 × 1024, 4.0 MB | 256 × 256, 256 KB |
| Medium | 512 × 512, 1.0 MB | 128 × 128, 64 KB |
| Low | 256 × 256, 256 KB | 64 × 64, 16 KB |
| VeryLow | 64 × 64, 16 KB | 16 × 16, 1 KB |

How many there are, from the cell DAT:

- The nine near blocks hold 576 cells. Where the captured players stood, those
  cells needed a median of 59 distinct textures and 111 at the 90th percentile.
- The rest of the grid at radius 8 added a median of 98 far textures.
- The whole world has 9,059 distinct corner combinations in 4,161,600 cells.

Also kept, according to one agent trace: each terrain type's 512 × 512 source
texture, twice over (its system-memory copy and the surface it is read from,
2 MB together), the eight alpha maps, and a 4 MB merge buffer. Together
16–33 MB.

### 3.3 Object and building textures

`ImgTex::CreateD3DTexture` (`0x53EDB0`) builds a system-memory texture when the
texture is loaded. The device copy is made on first draw (one agent trace).

| Source image | In system memory |
|---|---|
| DXT1, DXT3, DXT5 | kept compressed, up to four levels |
| 24-bit or 32-bit | one level, 4 bytes per pixel on a card without a 24-bit texture format |
| Palettised (16-bit or 8-bit indices) | **no texture of its own**: `CreateD3DTexture` leaves at once (`0x53EDD4`). It is expanded with a palette into a separate 32-bit texture |

- The environment shift halves both dimensions per step below High, with a
  floor of 8 pixels (doc 06 §11).
- A palettised image combined with its own DAT palette is **shared**: one
  texture per image and palette pair.
- Once the system-memory texture exists, the source pixels are released
  (`0x53F01E`).

Near a town the shared textures are small: 150–260 textures and 2–3 MB at
Medium for all static content in the nine blocks.

### 3.4 Recoloured textures are per object and per surface

When a server object carries sub-palettes, `CPartArray::SetPalette`
(`0x518E10`) makes one modified palette for it. Every part whose own palette
matches gets all its surfaces copied (`CPhysicsPart::CopySurfaces`, `0x50D6A0`,
144 bytes each), and every copied surface with a palettised image gets **its own
32-bit texture**, at the environment shift (`CSurface::SetTextureAndPalette`,
`0x535FB0` → `ImgTex::Combine`, `0x540230`). Nothing shares them (doc 06 §11).

`ACCObjectMaint::CreateObject` (`0x558870`) does this for every object it is
sent, including items inside packs, which are never drawn.

From the captures, full-size pixels of unshared texture per object:

| Kind | Objects in the sample | With recoloured surfaces | Mean pixels each |
|---|---|---|---|
| Player | 1,930 | 99% | 795,000 |
| Creature | 16,727 | 79% | 387,000 |
| Item in the world | 36,815 | 32% | 65,000 |
| Item in a pack | 112,379 | 61% | 18,000 |

At Medium each pixel costs one byte (four bytes, a quarter of the pixels), so a
player is about 0.8 MB and a creature about 0.4 MB, plus about 1.1 KB of object
overhead per surface. At High it is four times that.

Outdoors a client typically held 1,660 recoloured surfaces (7,098 at the 90th
percentile). Creatures owned 78% of the bytes, items on the ground 11%, players
6% and pack contents 4%.

### 3.5 Objects, models and cells

| Thing | Bytes | Evidence |
|---|---|---|
| `CPhysicsObj` | 376 | `operator new(0x178)` in `makeObject`, `0x513970` |
| `CPartArray` | 120 + 4 per part | `0x78`, `CPartArray::CreateSetup` |
| `CPhysicsPart` | 232 each | `0xE8`, `makePhysicsPart` |
| `ACCWeenieObject`, per server object | 336 | `operator new(0x150)` |
| `CLandCell` | 264 each | `CLandBlockStruct::InitPVArrays`, `0x530E90` |
| Landblock, by cells per side 8 / 4 / 2 / 1 | 32,439 / 8,759 / 2,751 / 1,205 | one agent trace |
| Mesh vertex | 44 | FVF `0x252`, `0x59E316`–`0x59E334` |

- **Every level of detail is loaded with the part.**
  `CPhysicsPart::LoadGfxObjArray` (`0x50DCF0`) fetches every model in the
  degrade table in a loop (`0x50DDB9`), and each builds its own mesh.
- A mesh is created `D3DXMESH_MANAGED`, so there is a system copy and a device
  copy.
- A scenery object or a simple static object costs about 0.8–1.1 KB. The nine
  blocks hold at most a few hundred of each.

Over the whole portal DAT: 15,318 models take 126.6 MB once loaded (77.7 MB on
disk) in 2.9 million allocations, and 64.7 MB per mesh copy. A client held a
median of 1,006 of them outdoors.

---

## 4. The inputs

| | Records | On disk |
|---|---|---|
| `client_portal.dat` | 79,694 | 812.5 MB |
| — texture images | 20,684 | 578.4 MB |
| — models | 15,318 | 77.7 MB |
| — animations | 2,066 | 53.6 MB |
| — sounds | 786 | 50.0 MB |
| — palettes | 4,521 | 35.4 MB |
| `client_cell_1.dat` | 805,348 | 200.7 MB |
| — landblocks (252 bytes each) | 65,025 | 15.6 MB |
| — landblock info | 5,346 | 2.4 MB |
| — interior cells | 734,976 | 182.7 MB |

Texture images by format: 12,984 are 32-bit (12,394 of them 32 × 32 icons),
4,182 are 16-bit palettised, 1,971 DXT1, 1,190 24-bit, 127 DXT5, 86 8-bit alpha,
79 JPEG, and 65 others.

2,284 surface-texture records list a second image that is not in
`client_portal.dat`. Those are the high-resolution versions, which live in
`client_highres.dat`; that file is not present, and the client then uses the
standard image.

Captures: one file in five (913 files), 13.3 million packets carrying message
fragments, every one consumed to its last byte. Of 755 files with object
events, 426 begin with a login and were used.

---

## 5. What is not in this accounting

None of these can be sized from the DAT files or the captures. Together they
are the difference between §1 and an observed process size.

- **The process baseline**: the executable, system libraries, the Direct3D
  runtime and the display driver.
- **Anything injected into the process**, such as a plugin framework and its
  plugins.
- **The UI**: every UI surface is a 32-bit system-memory texture with each
  dimension rounded up to a power of two (`UISurface::CreateSurface`,
  `0x440990`, from one agent trace). How many exist, and how large, was not
  counted. Icons for pack contents belong here.
- **Sound and animation**: 50.0 MB and 53.6 MB on disk in total; what is loaded
  at any moment was not modelled.
- **Heap overhead.** The model sums requested bytes. A loaded model averages
  190 allocations.
- **The palette leak** (doc 12): about 20 MB per hour, until restart.
- **DAT freelists**: bounded by their ideal sizes (doc 07 §8) and not modelled.
  From average object sizes they would hold roughly 5–12 MB; that is an
  estimate, not a count.
- **Whether device copies count.** They are `D3DPOOL_DEFAULT` textures and the
  device half of managed meshes. Where the driver keeps them is not knowable
  from the binary.

Limits of what is in:

- **A capture is not the user's play.** The captures are other people's
  sessions from January 2017. A client standing with fourteen others in a quiet
  place holds less than the outdoor median; one in a crowded hunting ground
  holds far more.
- **The high percentiles are soft.** Objects were counted while their landblock
  stayed within the nine blocks. The client also drops objects for reasons the
  replay does not model, so busy scenes are probably overcounted.
- **Non-palettised textures may load unshifted.** The shift they get depends on
  which texture was built just before (doc 06 §11). The figures assume the
  preference applies. If none did, static shared textures near a town would be
  5–9 MB instead of 2–3 MB.
- **Scenery counts are upper bounds**: the road, building and slope rejections
  were not applied.
- **Device formats were assumed**: 32-bit for colour textures, DXT kept
  compressed, mip chains generated on the device.
- The per-model and per-cell size formulas and the interior-cell rule come from
  one agent trace each. The terrain, texture, recolour and residency rules in
  §3.1–§3.4 were re-checked in the binary at the addresses given.

To close the gap, measure one running client with a tool that separates image,
heap, private and shareable memory. The world-content share should match §1 for
the settings in use.
