# Command-Line Arguments

Complete reference for `acclient.exe`, derived from the binaries rather than
from documentation. **Everything here is identical in 11.4186 and 11.6096** —
every function involved compares byte-for-byte between the two builds, except
`Client::Client`, which differs only in ending `ret 4` instead of `ret`, and
`gmClient::gmClient`, which gained a `push 0` before its call to
`Client::Client` (doc 13 §5), so no argument was added, removed or changed in
2015. (Corrected 2026-11-28: `Client::Client` is not byte-identical. Corrected
2026-11-28, third pass: `gmClient::gmClient` was not named as a second
exception. It is `0x00402630` → `0x00402810`, and the two bytes `6A 00` at
`+0x0A` are its only difference once relocated operands are masked.)

---

## 0. Summary

**There are exactly 16 arguments, and that is provably all of them.** The whole
image contains exactly 16 call sites to
`ArgumentParser::CommandLineArgList::AddCmd`, split between two functions and no
others. There is no second registration path, no hidden or debug-only set, and
nothing registered at runtime.

Arguments are introduced with **`-` or `/`**, and both a short (single-character)
and long (full-name) form are supported. Long-form names are matched
**case-insensitively**; the short-form lookup is an exact character compare (it
falls back to the long-form lookup).

One argument, **`usemem`, does nothing at all** — see §5.

For running several clients at once, two arguments matter: leave `rodat` off,
and give each client its own `prefs` file. Both are covered at the end of §1.
(Added 2026-11-28, third pass.)

---

## 1. Core arguments — `Client::BuildCommandLineArgs`

| Argument | Takes a value | Help text (verbatim from the binary) |
|---|---|---|
| `account` | yes | `<string>: Specifies the account name to logon with.` |
| `debug` | yes | `<32 bitfield>: Controls what kinds of debug outputs are enabled.` |
| `host` | yes | `[host/IP]:Specifies where to find the server to talk to.` |
| `port` | yes | `<1-65535>: Specify the server port to contact. See 'host'` |
| `outport` | yes | `<1-65535>: Specify the outgoing network port to use.` |
| `language` | yes | `<string>: Language to run the client in.` |
| `prefs` | yes | `<string>: Specify the preferences file to use.` |
| `rodat` | optional (see below) | `Opens the DAT files readonly` |
| `usemem` | no (flag) | `Enables the use of the memory manager.` — **inert, see §5** |

> **Correction (2026-11-28).** `rodat` is not a flag. It is registered with type
> code `0x03`, an optional value (§4), and `Client::EvaluateCommandLineArg` sets
> the read-only flag at `Client+0x70` to *whether the value is empty*
> (`cmp edx,0x1; sete cl` on the string length, `0x004126F7`–`0x004126FE`). The
> flag defaults to 1 (`Client::Client`, `0x00412BB3`), so a bare `-rodat`, or no
> `-rodat` at all, opens the DATs read-only. **Any value, such as `-rodat 1`,
> opens them read-write.** `DiskDev::Open_File` (`0x00676DAD`–`0x00676DD5`) then
> requests `GENERIC_READ|GENERIC_WRITE` while always sharing `FILE_SHARE_READ`
> only, so one such client stops every later client from opening the DATs.
> Addresses are 11.4186; all three functions behave identically in 11.6096.

### `rodat` traced, and what it means for several clients

(Added 2026-11-28, third pass. Addresses are 11.4186 unless marked. Static
analysis; nothing was executed.)

**The chain.** The flag at `Client+0x70` is preset to 1 (`0x00412BB3`) and is
rewritten only if `rodat` appears on the command line. `Client::Init` reads it
(`mov edi,[esi+0x70]` at `0x00411F03`) and passes `flag != 0` as the third
argument of `Client::InitDatabase`. From there it goes through
`gmCLCache::Init` (`0x0058AA40`) to `CLCache::Init`, which stores it at
`CLCache+0x1EC` (`0x004F9D2F`). The only other writer of that byte is the
constructor, which sets 1 (`0x004FC436`). All four places that open a DAT read
it:

| DAT | Opened by | Flag site, 11.4186 / 11.6096 | Open flags |
|---|---|---|---|
| `client_portal.dat` | `CLCache::Init` | `0x004F9EB6` / `0x004FAA56` | 2, plus 4 if read-only |
| `client_local_*.dat` | `CLCache::SetLanguageInternal` | `0x004F8D6C` / `0x004F990C` | 3, plus 4 if read-only |
| `client_cell_*.dat` | `CLCache::SetRegion` | `0x004F8889` / `0x004F9429` | 3, plus 4 if read-only, plus 8 if the file was not found |
| `client_highres.dat` | `CLCache::LoadHighResDat` | `0x004FA2E3` / `0x004FAE83` | 2, plus 4 if read-only |

(The portal site also adds 1 when `CLCache::Init`'s fourth argument is
non-zero; `Client::InitDatabase` passes 0, `push 0` at `0x00412D5B`.)

`DiskDev::Open_File` (`0x00676D20`) turns the flags into a single `CreateFile`
call. Flag value 4 selects `GENERIC_READ`; without it the request is
`GENERIC_READ|GENERIC_WRITE` (`0x00676DAD`; 11.6096 `0x00677E0D`). The share
mode is `FILE_SHARE_READ` in both cases. The disposition is `OPEN_EXISTING`, or
`CREATE_ALWAYS` when flag value 8 is set (`0x00676D9E`).

**The default is the multi-client mode.** With no `rodat`, or a bare `-rodat`,
every DAT is opened for reading with read sharing, so any number of clients can
run from one directory.

**Every value means read-write.** The value is never parsed, only tested for
being empty. `-rodat on`, `-rodat off`, `-rodat 0` and `-rodat 1` all open the
DATs read-write.

**A read-write client must be alone.** It asks for write access while sharing
read only. Under the Win32 sharing rules that open fails while any other client
holds the file, and once it succeeds no other client can open the file. (This
is the operating system's rule applied to the flags above; it was not run.)

**A failed open is not retried.** `Open_File` makes one attempt and returns −2,
and none of the four opening functions tries again. The `DiskController` layer
between them was not read line by line.

| DAT | On a failed open |
|---|---|
| portal | `CLCache::Init` returns false; `Client::InitDatabase` shows message box `0xC9` (`0x00412DBE`) and `Client::Init` fails |
| local | `SetLanguageInternal` returns false with no message (`0x004F8ECD`–`0x004F8EF8`); `InitDatabase` returns that and `Init` fails. A local DAT that is not *found* does get a box, `0xCA` at `0x004F8D09` |
| cell | `CLCache::OnServerInterrogation`, the caller, shows box `0xC9` and calls `Turbine::Debug::Abort` (`0x004FA5C7`–`0x004FA5D4`), which ends in `_exit(0)` |
| highres | skipped with no message, whether missing or unopenable (`0x004FA2DD`, `0x004FA369`); the client runs without it |

**A read-only client cannot take a server DAT patch, and exits if one
arrives.** Every write is gated on the controller's read-only byte
(`DiskController+5`, tested in `SaveDataEx` at `0x00671116`). A DDD data message
still queues a save, the save fails, and `CLCache::OnSaveRequestFinished`
(`0x004FC310`; 11.6096 `0x004FCEB0`) then shows message box `0xCF` and calls
`Turbine::Debug::Abort`. To take a patch, run one client alone with `-rodat 1`,
then go back to the default. Whether a given server sends DDD data at all
cannot be read from the binary.

**Where the DATs are looked for.** `LookFile::LookForFile` (`0x00671960`) tries
the current directory (`get_cwd` at `0x00671A5F`) and then the directory named
by the `PROJECT_DAT` environment variable (`0x00671AAB`). An earlier
conditional check at `0x00671A12` was not traced, and the registry lookup that
follows is the dead branch described in doc 08 §7.

### `prefs` with several clients

(Added 2026-11-28, third pass.) Without `-prefs`, the preferences file is
`<current directory>\UserPreferences.ini` if that file exists, and otherwise
`<My Documents>\Asheron's Call\UserPreferences.ini`. `gmClient::gmClient` makes
that choice (`0x00402721`–`0x004027EC`) and stores it at `Client+0x64`;
`-prefs <file>` is type `0x32` and overwrites the same field (`0x004123AD`).
The file is read at startup and written at exit, so clients that share it
overwrite one another and the last to save wins. That is inference from the
call structure (doc 08 §7). Giving each client its own `-prefs <file>`
separates their settings. The keymap, journal, UI-layout and screenshot paths
are built from the *directory* of that file, so put each client's file in its
own directory if those should be separate as well.

## 2. Game and login arguments — `gmClient::BuildCommandLineArgs`

| Argument | Takes a value | Help text (verbatim from the binary) |
|---|---|---|
| `user` | yes | `<name> : Character Name you would like to play` |
| `create` | yes | `<name> : Character Name you would like to create/play` |
| `glsticket` | no (flag) | `Tells the client to use GLS authentication.` |
| `glsticketdirect` | yes | `<ticket> : Raw GLS ticket data.` |
| `zoneticket` | yes | `<string>: Specify ticket data.` |
| `migrationurl` | yes, but not enforced (see §4) | `<name> : Location of the account migration server` |
| `vgpassword` | yes | `<pw> : Vanguard pw.` |

---

## 3. Syntax

### Prefix characters: `-` and `/`

This is not a hardcoded comparison, which is why it takes some digging. The
`ArgumentParser` holds a **string of accepted switch characters** in its
sub-object at offset `+0x08`, and `ArgumentParser::IsCommandLineArgument`
(`0x00408A00`) tests the token's first character for membership with `strchr`:

```asm
408a2c: movzx eax,WORD PTR [eax]     ; first character of the token
408a2f: mov   ecx,[esi+0x8]          ; ArgumentParser::m_switchChars
408a3b: call  edi                    ; strchr(switchChars, firstChar)
408a40: test  eax,eax
408a42: jne   408aca                 ; found -> this token IS an argument
```

That string is built in `Client::Client`:

```asm
412b13: push 0x794c7c                ; the literal
412b18: lea  ecx,[esi+0xc]
412b1b: call PStringBase<char>::PStringBase<char>
```

and the bytes at `0x00794C7C` are `2D 2F 00` — **`"-/"`**. So both `-host` and
`/host` are accepted, and any future prefix would only require changing those two
bytes.

> The offset arithmetic is worth spelling out because it looks contradictory at
> first glance. `Client::Client` writes the shared empty string to `Client+0x08`
> and `"-/"` to `Client+0x0C`, while `IsCommandLineArgument` reads `[esi+0x08]`.
> These agree because the **`ArgumentParser` sub-object begins at `Client+0x04`**
> — its vptr is written there at `0x00412B60` — so `ArgumentParser+0x08` *is*
> `Client+0x0C`.

Confirmed at `0x00795C7C` in 11.6096, the only occurrence of that literal in
either image.

### Short and long forms

After the prefix is recognised, `ArgumentParser::ParseArgs` (`0x0040A0A0`) strips
the first character, then strips a second if it matches, and dispatches on what
remains:

- a **single character** → `CommandLineArgList::FindByShortCmd`
- **anything longer** → `CommandLineArgList::FindByLongCmd`

So `--host`-style double prefixes are tolerated as well as `-host`.

### Case-insensitivity

The argument-name lookup table is an
`IntrusiveHashTable<CaseInsensitiveStringBase<PStringBase<unsigned short>>, …>`,
so **`-HOST`, `-Host` and `-host` are equivalent**.

### Quoting

`ConvertCommandLineToArgListTemplate<char>` (`0x00409400`) tokenises on spaces
(`0x20`) and honours double quotes (`0x22`), so values containing spaces can be
quoted. An unterminated quote is reported as `Unmatched quote`.

---

## 4. Parsing pipeline and diagnostics

```
WinMain                                       0x004013E0
  ├ GetCommandLineA
  ├ ConvertCommandLineToArgListTemplate       0x00409400   tokenise, handle quotes
  │     (called through the thunk at 0x00409640)
  └ ArgumentParser::ParseArgs (virtual, vtable slot +0x10)  0x00409850
      └ ArgumentParser::ParseArgs           0x0040A0A0
          ├ IsCommandLineArgument           0x00408A00   prefix test via "-/"
          ├ FindByShortCmd / FindByLongCmd  0x00408CD0 / 0x00409010
          └ EvaluateCommandLineArg          0x00408140   value conversion
```

`WinMain` does not call `ArgumentParser::ParseCommandLine` (`0x00409650`) —
that function has **zero callers** in `.text` and is reachable only virtually.
`WinMain` inlines the equivalent: it calls `GetCommandLineA`, then the `Convert`
thunk, then invokes `ParseArgs` through the vtable. (`ParseCommandLine` itself
does the same `Convert` + virtual-`ParseArgs` sequence, but nothing was found to
invoke it.) (Added 2026-11-28, third pass: there is a second `ParseCommandLine`
overload at `0x00409750`, vtable slot `+0x14`; `0x00409650` is slot `+0x18`.
Neither has a direct caller.)

`ArgumentParser::EvaluateCommandLineArg` switches on the argument's type code.
The type code is a bitfield, not an enum. Its low nibble is the arity, which
`ParseArgs` masks with `0xF` and compares against 3, 2 and 1 (`0x0040A1C2`,
`0x0040A246`, `0x0040A327`): 1 = flag, 2 = value required, 3 = optional value.
Its high nibble names the conversion. `EvaluateCommandLineArg`'s jump table
(`0x004082C8`, indexed through the byte table at `0x004082EC`) handles `0x11`
(store a constant), `0x22` (`strtol(s, NULL, 0)`), `0x32` (copy the string),
`0x42` / `0x52` / `0x62` (`sscanf` with `%f` / `%lf` / `%hu`), `0x71` (store a
constant bool) and `0x82` (`sscanf` `%d`, reduced to a bool). Any other code
falls to the default and is left to the `Client` / `gmClient` override. The
values registered in this binary are `0x01`, `0x02`, `0x03`, `0x11`, `0x22`,
`0x32` and `0x3A`, so the flags are `0x01` (`glsticket`) and `0x11` (`usemem`),
and `0x03` (`rodat`) takes an optional value. `0x3A` (`migrationurl`) is traced below.

**`0x3A`, traced (2026-11-28).** `ParseArgs` (`0x0040A0A0`) tests the arity
nibble for *equality* with 3, 2 and 1, never as bits, so `0xA` gets none of
those behaviours. Its handling, step by step (11.4186 addresses; the function
is unchanged in 11.6096):

1. **The switch itself.** Only nibble 1 is evaluated on the spot
   (`cmp cl,1` at `0x0040A327` → `call [edx+0x3C]`). `0xA` takes the exit at
   `0x0040A32A` and becomes the *pending* argument (`idxArgs`).
2. **Next token is not a switch.** The token goes to the value path at
   `0x0040A3DB`. Only nibble 2 rejects an empty token there (`cmp dl,2` at
   `0x0040A450`); `0xA` goes straight to `ArgumentParser::EvaluateCommandLineArg`
   (vtable `+0x40`, `0x004095B0`) with the token. So the value **is** consumed.
3. **Next token is another switch.** Nibble 3 would be evaluated with an empty
   value and the switch re-read (`0x0040A1C2`). Nibble 2 would take the switch
   text as its value (`0x0040A246`). `0xA` matches neither, so the new switch
   simply replaces it as the pending argument. **`-migrationurl` followed
   directly by another switch is silently discarded**: no error, and the
   default is kept.
4. **`-migrationurl` is the last token.** The loop runs one extra pass with an
   empty token (`cmp m_CurArg,m_argc; jle` at `0x0040A4FA`), and step 2 then
   evaluates it with an **empty string**, no "requires parameter" error. That
   *overwrites* the default.

**Conversion.** `EvaluateCommandLineArg` (`0x004095B0`) gives `0x3A` its own
branch (`cmp eax,0x32; je` / `cmp eax,0x3A; jne` at `0x004095BE`–`0x004095CA`).
It is the only type stored as a **wide** string, assigned straight into
`VariableToModify`. Every other type is narrowed and passed to
`Client::EvaluateCommandLineArg` (`+0x3C`, `0x004124F0`). `0x3A` differs from
`0x32` only in bit 3, and is the only wide-string type. Its arity nibble is
`2 | 8`, and because `ParseArgs` tests for equality, the `8` stops it being
treated as "value required".

**Destination.** `gmClient::BuildCommandLineArgs` (`0x004028B0`) registers it as
`AddCmd(0x3A, 0, "migrationurl", …, ebp+0x150)` at `0x00402B3F`. `ebp` is the
`ArgumentParser` sub-object at `gmClient+4`: the function sits directly in that
sub-object's vtable (`0x00792BF8` + `0x38`), with no adjustor thunk. So the
target is `gmClient+0x154`, which is `m_wstrMigrationURL`; the constructor
initialises it there at `0x004026F2`. `vgpassword` (`0x32`, short `v`) writes
`ebp+0x154` = `gmClient+0x158` = `m_strVGPassword`.

The decompiler assumes `this` is the full object, so it labels these two
destinations `m_strGLSTicket` and `m_wstrMigrationURL`, one field early. That is
the same off-by-4 as the `Client` fields in doc 08 §15.

**Default.** The constructor sets `m_wstrMigrationURL` to
`http://acbm.turbinegames.com/IISAcBillingMigration/IISAcBillingMigration.dll?ac1`
(identical string in both builds).

**Net effect.**

| Command line | Result |
|---|---|
| `-migrationurl <url>` | sets the URL |
| `-migrationurl` followed by another switch | ignored; the default stays |
| `-migrationurl` as the last argument | clears the URL to empty |

None of these cases reports an error. Who reads the URL afterwards was not
traced. No registered argument reaches a
`sscanf` case: `port` and `outport` (`0x22`) go through `strtol` base 0, and
`debug` (`0x02`) through `strtoul(s, NULL, 0)` in `Client::EvaluateCommandLineArg`
(`0x004125E9`), so hex values such as `0x200` are accepted. (Corrected
2026-11-28: this paragraph called the type code an enum, counted `0x03` as a
flag, and said values are converted with `sscanf`.)

Error strings the parser can emit:

| String | Meaning |
|---|---|
| `Unrecognized argument '%ls'` | token began with `-` or `/` but matched nothing |
| `Argument '%ls' unknown` | lookup failed |
| `Argument %ls requires parameter` | a value-taking argument was given none |
| `Unmatched quote` | tokeniser hit end of line inside a quoted string |

Usage output is produced by `ArgumentParser::Usage` (`0x0040A050`) and
`DisplayUsage` (`0x00409080`), word-wrapped to a width returned by
`Client::GetCharactersToWrapUsageTo`.

---

## 5. `usemem` does nothing

Its help text ("Enables the use of the memory manager") makes it look like a
memory-tuning knob. It is inert, and the chain is short enough to state fully:

1. `Client::BuildCommandLineArgs` registers it at `0x68` past its `this`
   pointer. `ebp` is loaded once (`mov ebp,ecx` at `0x004120C7`) and modified
   exactly once, by `add ebp,0x68` at `0x00412491`. But `this` here is the
   **`ArgumentParser` sub-object at `Client+0x04`** (§3), not the `Client` base,
   so the true destination is `Client+0x6C` — not `Client+0x68`. The same +4
   this-adjustment is visible on the neighbouring fields: the `host` dest
   `ebp+0x88` is read back by `Client::GetHostName` at `this+0x8C`, the `port`
   dest `ebp+0x90` by `GetPort` at `this+0x94`, and the `account` eval-dest
   `+0x70` by `GetAccountName` at `this+0x74`.
2. `Client+0x6C` has **no reader anywhere** in the scanned code. `Client::InitUI`
   (`0x00411660`) does read `Client+0x68` at `0x00411670`, reduce it to a boolean
   with `test ecx,ecx; setne cl`, and pass it as **argument 1** of `Device::Init`
   — but `Client+0x68` is a *different* dword: a constant written once to `1` in
   `Client::Client` at `0x00412BAD`, unrelated to `usemem`. The value `usemem`
   writes, at `Client+0x6C`, is never read by anyone.
3. `Device::Init` (`0x0043B820`) **overwrites that argument slot before reading
   it**. Every access to `[esp+0x10C]`, in order:

   | Address | Access |
   |---|---|
   | `0x0043B93A` | **write** `0` |
   | `0x0043B944` | **write** `1` |
   | `0x0043B9B9`, `0x0043B9EA`, `0x0043BBA5`, `0x0043BBCB` | reads, all later |

   The value written comes from `ds:0x00817B02` — set by
   `Device::AllowFullScreenMode` — and a field of the `RenderDevicePresentation`
   populated by `Device::LoadDisplayPreferences`. The slot now carries a
   **windowed/full-screen determination** and has nothing to do with memory.

The parameter was evidently repurposed and the caller never updated.

*Scope of the claim:* `Client+0x6C` was checked against every `Client::`,
`gmClient::`, `ClientMain` and `WinMain` function and has **no reader** among
them. Nothing outside that set is expected to reach it, but that was not
exhaustively proven.

---

## 6. Address reference

All of these are byte-identical between the builds; only their addresses move.

| Symbol | 11.4186 | 11.6096 |
|---|---|---|
| `Client::BuildCommandLineArgs` | `0x004120C0` | `0x00412420` |
| `gmClient::BuildCommandLineArgs` | `0x004028B0` | `0x00402A90` |
| `Client::EvaluateCommandLineArg` | `0x004124F0` | `0x00412850` |
| `ArgumentParser::ParseCommandLine` | `0x00409650` | `0x00409900` |
| `ArgumentParser::ParseArgs` (main) | `0x0040A0A0` | `0x0040A400` |
| `ArgumentParser::ParseArgs` | `0x00409850` | `0x00409B00` |
| `ArgumentParser::IsCommandLineArgument` | `0x00408A00` | `0x00408CB0` |
| `ArgumentParser::EvaluateCommandLineArg` | `0x00408140` | `0x004083F0` |
| `ArgumentParser::CommandLineArgList::AddCmd` | `0x004024C0` | `0x00402660` |
| `ArgumentParser::Usage` | `0x0040A050` | `0x0040A3B0` |
| `ArgumentParser::DisplayUsage` | `0x00409080` | `0x00409330` |
| `Client` vtable (ArgumentParser sub-object) | `0x00794CF8` | — |
| **Switch-character literal `"-/"`** | **`0x00794C7C`** | **`0x00795C7C`** |

---

## 7. Provenance

The argument list is complete rather than sampled: a full `E8`/`E9` `rel32`
cross-reference scan of `.text` finds **16 call sites to `AddCmd`**, nine in
`Client::BuildCommandLineArgs` and seven in `gmClient::BuildCommandLineArgs`, and
`AddCmd` itself is the only caller of `CommandLineArgList::add`. Names and help
strings were read directly from the `push` operands at each site, not from the
decompiled C.

The switch-character finding was reached by locating the `Client` vtable
(`0x00794CF8`) via its `ArgumentParser::ParseArgs` entries, reading slot `+0x48`
to identify `IsCommandLineArgument` as the virtual that `ParseArgs` calls, and
then following `[esi+0x08]` back to the literal constructed in `Client::Client`.
