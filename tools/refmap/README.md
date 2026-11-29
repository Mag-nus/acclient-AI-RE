# Reference map: 11.4186 → 11.6096

These are the scripts that built the whole-image function map between the two
builds. That map is what `symbol_transplant_11.6096.tsv` was corrected from in
the third verification pass (2026-11-28), and it is the source of the
"eight new functions", "two data-reference changes" and call-edge figures in
doc 13.

They are working scripts, written by an analysis agent in one session and kept
so the map can be regenerated. They are terse, take no options, and several are
earlier attempts that a later script replaced.

They were copied here from that session's scratch folder. The only changes are
to paths: `lib.py` and `gaps_copy.py` now find the repository from their own
location, and the two inputs named under "How to run" can be redirected. On
2026-11-28 every script except `gaps_copy.py` ran to completion from this
folder.

## What you need

- `python3` and `objdump`. No third-party packages.
- Both binaries and `tools/pdb_symbols_11.4186.pkl` in their usual places.
- Both decompilations, `2013-09 11.4186/acclient.c` and
  `2015-10 11.6096/acclient.c`. Only their `//----- (XXXXXXXX)` function
  markers are read.

## How to run

Every script reads and writes its intermediate files in the **current
directory**, about 50 MB of pickles in all. Run from a work directory outside
the repository:

```
mkdir -p ~/refmap-work && cd ~/refmap-work
R=/path/to/this/repo
for s in step2 step3 step4 step5 wl prop4; do python3 "$R/tools/refmap/$s.py"; done
python3 "$R/tools/refmap/tp.py"
```

That chain takes under a minute. The repository root is found from the scripts'
own location, so nothing needs editing. Set `PYTHONDONTWRITEBYTECODE=1` to keep
`__pycache__` out of this folder.

Two inputs can be redirected with environment variables:

| Variable | Default | Used by |
|---|---|---|
| `BINARY_DIFF_OUT` | `binary_diff_out.txt` in the work directory | `acct`, `fin2`, `look1`, `look2`, `pair`, `rep4`, `tp2` |
| `TRANSPLANT_TSV` | the table in `2015-10 11.6096/docs/` | `tp`, `tp2`, `tp3` |

`binary_diff_out.txt` is the saved output of the diff tool (about two minutes):

```
python3 "$R/tools/binary_diff.py" "$R/2013-09 11.4186/acclient.exe" \
    "$R/2015-10 11.6096/acclient.exe" \
    --pdb-symbols "$R/tools/pdb_symbols_11.4186.pkl" > binary_diff_out.txt
```

## The pipeline

| Step | Reads | Writes | What it does |
|---|---|---|---|
| `step2.py` | binaries, PDB pickle, both `acclient.c` | `step2.pkl` | Cuts both `.text` sections at function entries and hashes each chunk. Splits a chunk found on one side only wherever its start matches a whole chunk of the other side. |
| `step3.py` | `step2.pkl` | `step3.pkl` | Adds split points where an unmatched chunk occurs whole inside an unmatched chunk of the other build. |
| `step4.py` | `step3.pkl` | `step4.pkl` | The same, also using chunks of 16 bytes or more whose body occurs a different number of times in the two builds. |
| `step5.py` | `step4.pkl` | `step5.pkl` | Removes seven split points by hand and recomputes the chunks. |
| `wl.py` | `step5.pkl` | `wl.pkl` | Refines each chunk's hash with what its relocated operands point at: an import name, a string, or the first bytes of the data. `prop4.py` loads this file but does not use it. |
| `prop4.py` | `step5.pkl`, `wl.pkl` | `prop4.pkl` | Builds the map (below). |
| `tp.py` | `step5.pkl`, `prop4.pkl`, PDB pickle, the table | `tp.pkl` | Adds eighteen pairs by hand, then compares every row of the transplant table with the map. |

**Entries.** The starting entries are the Hex-Rays function markers of each
decompilation, plus every PDB proc address for 11.4186: 38,634 and 36,087.
Splitting adds 38 and 2,596.

**Normalisation.** A chunk's hash covers its bytes with every `.reloc` dword
zeroed and the rel32 of `E8`, `E9` and `0F 8x` zeroed, plus the positions of its
relocations. Instruction boundaries come from `objdump`, run on each chunk
separately so it is phased at the chunk start.

**Propagation (`prop4.py`).** The seeds are the hashes that occur exactly once
in each build. From each pair of identical chunks the map follows every rel32
target and every relocated operand to the next pair. For data it walks the
initialised sections between mapped addresses and follows the relocated pointers
it finds; where a data segment changed length it aligns the two versions first.

## What a run produces

Measured on 2026-11-28 by running the scripts from this folder. Every figure
equals the original run's, and the map is equal pair for pair.

| | 11.4186 | 11.6096 |
|---|---|---|
| Chunks after `step5.py` | 38,672 | 38,679 |
| Chunks whose hash is absent from the other build | 281 | 286 |
| of which 16 bytes long | 234 | 235 |
| Seeds (hash occurs once in each build) | 12,530 | |
| Chunk pairs from propagation | 38,653 | |
| Data address pairs | 25,305 | |
| Pairs whose bodies differ | 269 (234 are 16 bytes) | |
| Chunks left unpaired by propagation | 19 | 26 |
| Pairs added by hand in `tp.py` | 18 | |
| Chunks unpaired in the final map | 1 | 8 |

- The 234 16-byte chunks on each side are the data-rate initializers
  (`small.py` decodes them: `0x400` → `0xFD0` and `0x7FFF` → `0x80000`, 117
  each). The 235th in 11.6096 is the new 16-byte function at `0x5D4740`.
- The one unpaired 11.4186 chunk is 304 bytes of `int3` at `0x606ED0`.
- The eight unpaired 11.6096 chunks are the eight new functions.
- Propagation reports three conflicts, and all three are the same fact:
  `0x8EDE60` (`PhysicsTimer::curr_time`) is referenced where 11.6096 references
  both `0x8EEE70` and `0x8379A8` (`Timer::cur_time`). That is the
  data-reference change in `track_object_collision` and `report_collision_end`.

## What was entered by hand

Two places hold hand-written constants. The results depend on both.

**`step5.py` removes seven split points**: six in 11.6096 (`0x6C6163`,
`0x726568`, `0x747361`, `0x4A1B8D`, `0x4A1B9D`, `0x676E69`) and one in 11.4186
(`0x675E09`). None is 16-byte aligned.

- Four of the 11.6096 ones (`0x6C6163`, `0x726568`, `0x747361`, `0x676E69`) are
  Hex-Rays function markers that sit inside a function. With them removed, each
  enclosing chunk equals its 11.4186 counterpart (`$E88`, `$E233`, `$E86`,
  `LRU_List::~LRU_List`). They are the four `unmapped` rows of the table that
  match nothing.
- The other three were added by the splitting itself: `0x675E09` by `step3.py`,
  and `0x4A1B8D` and `0x4A1B9D` by `step4.py`, in the last 19 bytes of the
  changed chunk at `0x4A05B0`.

**`tp.py` adds eighteen pairs** that propagation did not reach (the `extra`
dictionary):

- Seven have equal bodies: `0x4646B0`, `0x48C7F0`, `0x4F2A00`, `0x58E4C0`,
  `0x58F090`, `0x58F0B0`, `0x5D2090`. `fin3.py` checks every relocated operand
  and rel32 target inside them against the map, and finds no exception.
- Eleven have bodies that changed. Ten are entries of functions among the 46
  that `binary_diff.py` reports: `0x412AF0`, `0x4A02F0`, `0x5636A0`, `0x56B420`,
  `0x56C920`, `0x596400`, `0x5964A0`, `0x596620`, `0x5CDA00`, `0x5CE0E0`. The
  eleventh, `0x5CE976`, is the rest of `Emote::UnPack`, also one of the 46: its
  first six bytes at `0x5CE970` are unchanged and were paired by propagation.

Each of the eighteen 11.6096 addresses lies between the 11.6096 addresses of
its nearest mapped neighbours. No script in this folder checks the eleven
changed pairs further. Measured once on 2026-11-28, their normalised bodies are
95.2% to 99.6% similar (Python `difflib` ratio).

## Measuring the transplant table

`tp.py` prints, for each confidence class, how many rows agree with the map.

Against the table **before** the correction (commit `a65faf5`; extract it with
`git show` and point `TRANSPLANT_TSV` at the copy):

| Class | Rows | Agree | Disagree |
|---|---|---|---|
| `exact` | 9,520 | 9,520 | 0 |
| `verified` | 23,783 | 23,359 | 423, plus 1 with a wrong address but an alias of the right name |
| `predicted` | 1,259 | 463 | 786, plus 10 aliases |
| `unmapped` | 1,525 | | 551 have a named 11.4186 counterpart, 965 an unsymbolled one, 9 none |

`fin2.py` writes the 2,581 rows that could be improved to
`transplant_improvable_rows.tsv`: the 1,220 named rows that disagree or are
aliases, and the 1,361 unmapped rows whose counterpart has a name (551 PDB
procs, 810 public symbols only). Those are the rows that were then changed.

Against the **current** table every named row agrees with the map. The eight
`new` rows print as `ERR-no-counterpart(new fn)`, which is what `new` means; the
script predates that class. This agreement is a consistency check, not
independent evidence, because the table was corrected from this map.

## The other scripts

Reports on the finished map:

| Script | What it reports |
|---|---|
| `fin1.py` | Consistency of the map: 38,384 identical pairs, 85,370 rel32 edges and 92,655 relocated operands checked; BSS address deltas (four values, five runs, no inversions). |
| `fin2.py` | Sizes of the 46 changed and eight new functions; the `.text` growth sum (3,264 + 896 − 304 = 3,856). Writes `new_functions_2015.tsv`, `changed_46_sizes.tsv`, `transplant_improvable_rows.tsv`. The descriptions of the eight new functions are literals in the script. |
| `fin3.py` | Classifies the data bytes that differ between the builds; checks the seven hand-paired equal chunks and the anchor addresses. |
| `datarep.py`, `alrep.py`, `ex1.py`, `ladder.py` | Detail on the data differences. `datarep.py` writes `valranges.pkl`, which `ex1.py` and `ladder.py` read. |
| `rep4.py`, `confl.py` | List the unpaired chunks, differing pairs and conflicts. |
| `tp2.py`, `tp3.py`, `tp4.py` | Breakdowns of the table comparison. `tp4.py` re-checks 60 sampled rows each of `exact`, `verified` and `predicted` with a local body-and-reference comparison, then runs that comparison over the whole table. |

Independent measurements that do not use the map:

| Script | What it reports |
|---|---|
| `uniq.py` | For every PDB proc, where its body occurs in 11.6096 `.text`. Of the 20,271 distinct procs of 32 bytes or more: 9,796 at one site, 10,004 at several, 46 nowhere, 425 with too little unmasked code to search. Writes `uniq.pkl`. |
| `shift.py` | Reads `uniq.pkl`. Address deltas of the single-site procs, and counts of distinct bodies. |
| `small.py` | Counting rules for procs under 32 bytes, and the changed 16-byte data-rate initializers. Writes `changed_small_functions.tsv`. |
| `toolmask.py` | What `binary_diff.py`'s masking rule zeroes besides rel32, on the 11.4186 side: 12,586 relocated operands of control-flow instructions, and the last four bytes of 2,586 control-flow instructions that carry no relocation, such as `call [edx+0x90]`. Under that rule 10,181 of the 20,271 bodies are distinct. |
| `strs.py`, `cmds.py` | Strings and command-ID tables added, removed or shifted between the builds. |

Helpers and superseded attempts:

| Script | Note |
|---|---|
| `lib.py` | Shared loader: paths, section mapping, relocation and rel32 masking. |
| `xdis.py` | `python3 xdis.py 13\|15 <va> <length>` disassembles a range. |
| `step1.py`, `step1b.py`, `step1c.py` | First version of the chunk splitting. `step2.py` replaced it. `step1b.py` takes about 90 seconds. |
| `data1.py`, `data2.py`, `data1b.py`, `data2b.py` | Block maps of the data sections, used only by `prop.py` and `prop2.py`. |
| `prop.py`, `prop2.py`, `prop3.py` | Earlier versions of the propagation. `prop4.py` replaced them. |
| `look1.py`, `look2.py`, `pair.py`, `acct.py`, `findsim.py` | Exploration of the unmatched chunks before the propagation existed. |
| `gaps_copy.py` | A copy of a second-pass script that tested the `.text` growth attribution. **It cannot run from this folder**: it needs `rel32.pkl` and `cnt.pkl`, whose generators were not kept. `fin2.py` covers the same question. |

## Limits

- The map is a map of chunks, not of source functions. A function that Hex-Rays
  or the PDB did not mark as an entry is part of the chunk before it.
- Instruction boundaries come from `objdump` phased at each chunk start. Data
  embedded in a chunk can still desynchronise it, so a rel32 may be left
  unmasked, or four bytes that are not a rel32 may be zeroed. How often that
  happens was not measured.
- The hash ignores the *target* of every relocated operand and rel32. Targets
  are checked only by propagation, and only for pairs propagation reaches.
- Nothing here has been checked against a running client.
