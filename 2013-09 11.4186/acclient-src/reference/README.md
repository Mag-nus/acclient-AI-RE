# `reference/` — third-party enum names

`protocol_enums.tsv` maps numeric constants you meet while reading the
decompilation onto human names: property IDs, message opcodes, command IDs,
skills, spells, weenie errors, and 118 other enumerations.

**5,065 values across 124 enums.**

```
enum          value_dec  value_hex  name                    base
PropertyInt   390        0x186      Enlightenment           dec
GameEvent     4          0x4        Communication_PopUpString  hex
Command       271        0x10F      NextMonster             hex
WeenieError   1377       0x561      MaxFriendsExceeded      hex
```

## Provenance, and how far to trust it

This is **not** derived from the binary. It is a normalised copy of the community
protocol definition at `github.com/ACClientLib/ACProtocol` (itself based on
zegeger's `messages.xml` and ACE enum work). It is a useful naming aid and
nothing more — where it disagrees with the binary, **the binary wins**.

That said, the overlap that *has* been checked against `acclient.exe` came out
exact:

- **19 of 19** `PropertyInt` IDs recovered by disassembling the appraisal code
  matched named entries — the ten 2013 gear ratings `0x172`–`0x17B`
  (`GearDamage` … `GearMaxHealth`), the four PK-damage and four Overpower
  properties added in 2015, and `Enlightenment` at `0x186`.
- **9 of 9** message opcodes matched, including `0xF7DE` appearing in *both* the
  client-to-server and server-to-client enums, which independently confirms that
  Turbine Chat is tunnelled over the game link rather than using a separate
  service.
- `Command` values matched the client's ordinals exactly once the high
  (namespace) byte is masked off — `NextMonster` `0x10F`, `SideBySideVitals`
  `0x15E`. The match is on the low 24 bits. The client's IDs carry several
  different high bytes (`0x09`, `0x10`, `0x13`, `0x40`, `0x43`, `0x80`, …), not
  only `0x09`. (Corrected 2026-11-28: this previously said "the `0x09000000`
  prefix".)

Everything else — roughly 5,030 values — is **unverified** against this binary.

## The notation trap, and what was done about it

The source file writes some enums with an `0x` prefix but **decimal digits**.
`value="0x390"` in `PropertyInt` means property **390**, which is `0x186`. Across
its 390 `PropertyInt` entries not one contains a hex digit `A`–`F`, which is
impossible if they were genuinely hex. Other enums — `Command`, `GameEvent`,
`S2CMessage`, `WeenieError` — really are hex.

Read naively, the file appears to contradict the binary. Read correctly, it
agrees exactly.

`protocol_enums.tsv` resolves this once, so both columns are true numbers. The
`base` column records how each enum was classified:

| `base` | Enums | Basis |
|---|---|---|
| `hex` | 75 | contains `A`–`F`, or both readings coincide |
| `hex (mask attr)` | 22 | marked `mask="true"` in the source |
| `dec` | 13 | ≥20 values, none containing `A`–`F` — statistically conclusive |
| `hex (power-of-two)` | 5 | every value a power of two, i.e. a bitmask |
| `dec (unverified)` | 6 | too small to decide; **treat with suspicion** |
| `mixed (binary-checked)` | 1 | `ChessMoveResult` only (see below) |
| `hex (binary-checked)` | 1 | `NetAuthType`, reclassified from the binary (see below) |
| `pdb-corrected` | 7 rows in 3 enums | value replaced from the PDB's own enum, because the source is wrong (see below) |

**`ChessMoveResult` was misclassified and has been corrected (2026-11-28).** It
was filed under `hex (power-of-two)`, but 13 of its 16 values are not powers of
two. The enum mixes both notations:

- **The negatives are decimal digits behind an `0x-` prefix.** The source's
  `0x-100` … `0x-110` mean −100 … −110. The TSV had stored them as −256 … −272.
- **`0x400` and `0x800` are genuine hex.**

The corrected values match the binary and the PDB enum (`acclient.h:6643`,
`BadMoveDirection = 0xFFFFFF9C` … `BadMoveCantCastleAfterMoving = 0xFFFFFF92`).
The chess code returns `mov eax,0xFFFFFF9C`… in
`CChessLogic::TestCanGetThere`, `HandleCastling` and `Move`, and never anything
in −256…−272. The PDB also has `BadMoveInvalidBoardState` = −111, which the
source does not list.

The six undecidable ones are `ArmorType`, `EndTradeReason`, `FragmentGroup`,
`RadarColor`, `WeaponType` and `WieldRequirement`. For those, check the value
against the binary before relying on it. (`RadarColor` has since been confirmed
decimal: `gmRadarUI::GetBlipColor` switches on cases 1–10. `EndTradeReason`
cannot be decided from the client, which never tests the reason.)

**Corrected in the third pass (2026-11-28).** Every row was compared with the
PDB's enum definitions and the binary where either exists:

- **`NetAuthType.GlsTicket` was misread as decimal.** The table had 40000002;
  the client pushes `0x40000002` (`0x403135`, in `gmClient::InitAuth`). This is
  the only notation error the binary proves. The enum is now
  `hex (binary-checked)`.
- **Three enums carry errors in the source itself**, not notation errors. They
  now hold the PDB's values, marked `pdb-corrected`:

  | Enum | Source | PDB (`acclient.h`) |
  |---|---|---|
  | `EnchantmentMask` | all four rows `0x03912021` | `Packed_MultList` 1, `Packed_AddList` 2, `Packed_Vitae` 4, `Packed_Cooldown` 8 (line 7586) |
  | `ItemType.CraftFletchingBase` | `0x2000000` | `TYPE_CRAFT_FLETCHING_BASE = 0x1000000` (line 3327) |
  | `SubscriptionStatus` | `ThroneOfDestiny_Subscription` 3, `_Preordered` 4 | 4 and 8 (line 2908) |

- Not checked, because no PDB enum exists for them: `ActivationResponse`,
  `HookGroupType`, `PortalBitmask`, `ArmorType`, `WieldRequirement`.
- The current upstream XML writes `PropertyInt` and the other large decimal
  enums as plain decimals, so the `0x390` example above may describe an older
  snapshot than today's.

## Where it disagrees with the 2015 binary

Checked wherever the client carries something extractable — a complete name→ID
table, or a switch bound. **Every disagreement found points the same way: the
client-side enums describe the 2013 client, not the 2015 one.**

### `Command` — 136 IDs wrong, 4 missing, 1 stale

The client carries a full name→ID table (`string2command`, 408 entries in 2013,
412 in 2015), so this comparison is complete rather than sampled. Against the
XML's 408 `Command` values, on the 404 names present in both:

| | |
|---|---|
| IDs agree | 268 |
| **IDs disagree** | **136 — every one by exactly +3** |
| In XML, not in 2015 client | `SideBySideVitals` (replaced by `StretchUI`) |
| In 2015 client, not in XML | `SkillHealOther`, `CombatEat`, `CombatDrink`, `AI_TelegraphCast` |

The +3 is the enum shift caused by inserting those three motion commands at
ordinal `0x10F`; the XML predates it. `NextMonster` is `0x10F` in the XML and
`0x112` in the 2015 client.

Three further differences are cosmetic, not semantic: the XML spells `Magic` as
`Magi`, and `2HandedStaffCombat`/`2HandedSwordCombat` as
`TwoHandedStaffCombat`/`TwoHandedSwordCombat`.

### `EmoteType` — 6 values short

The XML is complete and contiguous, `0x00`–`0x79`, no gaps. `Emote::IsValid`
bounds-checks `cmp eax,0x79` in the 2013 client — an exact match — and
**`cmp eax,0x7F` in 2015**. Types `0x7A`–`0x7F` are undocumented. (`Emote::pack_size`
switches on `type-1` and moves `0x78` → `0x7E`, consistent.)

### `EmoteCategory` — 1 value short

XML tops out at `0x26`. `EmoteSet::pack_size` bounds `cmp eax,0x25` in 2013 and
**`0x26` in 2015**, i.e. a category `0x27` the XML does not list.

### `GameEvent` — 2 opcodes short

XML tops out at `0x315`. The 2015 client dispatches **`0x317` and `0x318`**, each
routed by a new 160-byte handler into the existing transient-string and pop-up-string
paths.

### `GameAction` — one wrong opcode, one missing

The client's 157 outbound senders were enumerated exhaustively from the binary
(2026-11-28). All but four match the XML by value and by name. The exceptions:

| | XML | Binary (both builds) |
|---|---|---|
| `Character_RemovePlayerPermission` | `0x220` | **`0x21A`**: `CM_Character::Event_RemovePlayerPermission` stores `0x21A` at 11.4186 `0x6A2D39` / 11.6096 `0x6A3B59`. Nothing in the client sends `0x220` |
| `TurnTo` | absent | `0xF649` |
| `Writing_BookAddPage` / `Writing_BookData` | `0xAA` / `0xAC` | **swapped**: `CM_Writing::Event_BookData` stores `0xAA` (`0x6A935A`) and `CM_Writing::Event_BookAddPage` stores `0xAC` (`0x6A928A`). Both values exist, but the XML has the names the other way round |

### `PropertyInt` — no disagreement found

Notably, this one *is* current: it carries `PKDamageRating` (381),
`GearPKDamageRating` (383), `Overpower` (386), `GearOverpower` (388) and
`Enlightenment` (390) — all of them 2015 additions, all matching the binary.

### Why the split

The reference is assembled from several sources, including ACE (a server
emulator). A server needs current *property* IDs but has no use for the client's
keybinding command table, emote type enum or UI event opcodes. So the
server-facing enums are up to date and the client-facing ones are frozen at the
2013 client. Treat `Command`, `EmoteType`, `EmoteCategory` and `GameEvent` as
**pre-2015** unless you have checked the value yourself.

### Coverage limits

This comparison is only as complete as what the binary makes extractable.

**Exhaustive:**
- `Command`, because of the static table.
- `GameAction`, because all 157 senders were enumerated.
- `WeenieError` / `WeenieErrorWithString` and the server-to-client
  `GameEvent` / `S2CMessage` opcodes, because the jump tables in
  `HandleFailureEvent` and `ProcessNetBlobData` have since been fully decoded
  (see below). Every dispatched code maps to a named entry.

**Bounds checks only:** `EmoteType` and `EmoteCategory`.

**Not covered:** the rest of `PropertyInt`. Absence of a reported disagreement
there is **not** evidence of agreement. (Updated 2026-11-28: this paragraph
previously said the jump tables had not been decoded.)

## Decoded dispatch tables

Two further files in this folder are derived **from the binary**, not from the
XML.

**`failure_events_11.4186.tsv`** has 344 rows. It covers every case of
`ClientCommunicationSystem::HandleFailureEvent` (`0x00571990`), with the ACProtocol
name and the handler VA.
- The `message` column is the text the client shows.
- `%s` marks text taken from the event payload.
- A bare `%s` (or `%s\n`) means the handler prints only the payload.
- An **empty** cell means the handler shows no text at all (`0x4B8`–`0x4BA`,
  which only call `SendNotice_AbuseReportResponse`).
- `0x24`, `0x48` and `0x49` show strings built by static initialisers, not
  literals. Their text was recovered from the initialisers (e.g. `0x7095AF` →
  `0x870888`).
- Corrected 2026-11-28:
  - `0x4B8`–`0x4BA` and `0x55E` carried a neighbouring handler's message. The
    generator had taken the next string `push` past the handler's `jmp`.
  - `0x4BF`, `0x4F8` and `0x518` carried only a fragment of a composed message.
  - `0x533` had CSV quoting.
- **Corrected again in the third pass (2026-11-28).** That fix was incomplete.
  All 344 rows were re-derived by following every handler to its exit, and 21
  more carried only a fragment:
  - 18 where the handler copies the payload and appends a literal, so the
    message starts with `%s`: `0x1E, 0x2B, 0x3EF, 0x46A, 0x4CE, 0x4CF, 0x4F7,
    0x4F9, 0x4FA, 0x4FF, 0x509, 0x50B, 0x50C, 0x50D, 0x517, 0x51E, 0x521, 0x522`;
  - `0x4DE` and `0x4DF`, which are payload + `"\n"`;
  - `0x53B`, which is `Banned Characters: %s\n`;
  - and `0x55E`, now `%s`.
- For `0x4BF` and `0x4C0` the client substitutes `"item"` when the payload is
  empty.
- Seven codes never reach this function when they arrive through opcode `0xA0`:
  the dispatcher filters `0x1E, 0x2B, 0x3EF, 0x43E, 0x46A, 0x4CE, 0x4CF` first
  (`0x55B37F`–`0x55B3C7`).

**`s2c_dispatch_11.4186.tsv`** has 168 rows. It covers every message ID
dispatched by `UIQueueManager::ProcessNetBlobData` (`0x0055B000`). 11.6096
dispatches the same 168 plus `0x317` and `0x318`.
- The `handler_fn` column was generated as "the first function the handler
  block calls". **For 19 rows that was not the handler, and those cells were
  corrected in the third pass (2026-11-28):** 17 that named a lookup or a
  constructor (`0x20, 0x22, 0x23, 0x24, 0x52, 0xA0, 0xB4, 0xB8, 0xC3, 0xC9,
  0x196, 0x19A, 0x1B1`–`0x1B4, 0xF630`), and `0x1AC`/`0x1AD`, which named
  `HandleKillerNotificationEvent` where the folded alias
  `HandleVictimNotificationEvent` applies.
- Some corrected cells describe two outcomes, because the handler branches on
  whether the item's weenie is known.
- Two opcodes have no real handler: `0xC3 Item_GetInscriptionResponse` is
  parsed and discarded, and `0xF630` calls a three-byte `ret 4` stub.
- `handler_va` remains the authority.

## Regenerating

Fetch `protocol.xml` from the repository above and re-run the normaliser
described in this file's history; the classification rules are the table above.
Nothing in `src/` or `include/` depends on this directory — it is a lookup aid,
deliberately kept out of the include chain so that unverified third-party data
can never leak into the extracted code.
