# Memory attribution from the DAT files and captures

These scripts produce the figures in
`2013-09 11.4186/docs/16-memory-attribution.md`. They size what the client
keeps in memory for the game world, using the DAT files for content and the
retail captures for what a client was actually shown.

They are working scripts: terse, and written for this one analysis.

## Inputs

- `client_portal.dat` and `client_cell_1.dat`. Default location
  `../resources/Dats` beside the repository; override with `AC_DATS`.
- The capture tree. Default `../resources/Logs Unpacked`; override with
  `AC_CAPTURES`.

Nothing is written to either location.

## Running

Every script writes its tables to the **current directory** (about 300 MB with
the capture events). Run from a work directory outside the repository:

```
mkdir -p ~/memattr-work && cd ~/memattr-work
M=/path/to/repo/tools/memattr
for s in textures models models2 cells region scenery; do python3 "$M/$s.py"; done
python3 "$M/attribute.py" --places                     # per-location tables
python3 "$M/capture_objects.py" events.jsonl --every 5 # about 3 minutes
python3 "$M/attribute.py" events.jsonl                 # about 2 minutes
```

## What each script does

| Script | Reads | Writes | Check it prints |
|---|---|---|---|
| `datfile.py` | | | DAT container reader: header, B-tree directory, block chains |
| `textures.py` | portal DAT | `tex.pkl`, `stsf.pkl` | every image, surface-texture and surface record has the expected length |
| `models.py` | portal DAT | `models.pkl` | every model record is consumed to its last byte |
| `models2.py` | portal DAT | `gmem.pkl`, `env.pkl` | in-memory and mesh size per model and per cell structure |
| `cells.py` | cell DAT | `cells.pkl`, `stabs.pkl` | every landblock and cell record is consumed to its last byte |
| `region.py` | portal DAT | `region.pkl` | the region record is consumed to its last byte |
| `scenery.py` | `cells.pkl`, `region.pkl` | `scenery.pkl` | scenery objects per landblock |
| `terrain.py`, `objcost.py`, `model.py` | the tables | | the accounting rules; imported by `attribute.py` |
| `capture_objects.py` | captures | `events.jsonl` | every fragment-carrying packet is consumed to its last byte |
| `attribute.py` | everything above | `attribution_rows.pkl` | the tables in the document |

## Where the rules come from

Record layouts follow a community DAT reader and were accepted only where every
record of the type parsed to its exact length. Sizes in memory come from the
binary: each formula in `model.py`, `models2.py` and `objcost.py` is an
allocation size or a loop read from 11.4186, listed with its address in the
document.

## Limits

- Scenery counts apply the scene choice, the frequency test, the displacement
  and the inside-the-block test. They leave out the road, building and slope
  rejections, so they are upper bounds.
- Sizes are requested bytes. Heap overhead per allocation is not included.
- A dungeon's visible set is a stand-in: as many cells as the median
  visible-list length of that landblock's cells.
- The captures are one in five of the files, and only sessions that begin with
  a login are used, so that every object the client held is known.
- Device copies assume every texture has been drawn and that the card generates
  mip chains.
