# cinch-dwarf

Reading DWARF debugging data in Cinch: which source line, function and variable a program's machine
code came from. It ports the reading half of the Rust crate `gimli` 0.34.1 (gimli-rs/gimli at
0863a36ad, MIT OR Apache-2.0). It is one of the Cinch Ports.

**An independent port, owned by Pehr Anderson, in deference to the upstream authors.** It is not
affiliated with or endorsed by the gimli developers, the DWARF committee or the Cinch project. Where
this library and gimli disagree, the bug is ours until the DWARF specification says otherwise.

## Status

**Don't read units from files of people you don't trust, until this is repaired** (found 2026-12-26). A small
file can keep the reader of units, `check_units` from Rust and Python, busy for a very long time, in two ways:

- An entry of one byte may name a shape with very many attributes that take no bytes, and all of them are walked for
  each such entry.
- Each unit reads its whole abbreviation table again, however small the unit is.

By calculation, not measured: two sections of 1 MiB each can ask for some 500 billion steps, about 1,000,000 entries
times 500,000 attributes.

**Two crashes found on 2026-12-25 are fixed.** Before that, `find-line` stopped the calling program on a valid
line table of very many rows (about 21,700 on a 2 MiB stack, 87,200 on 8 MiB), and `check-units` on very many
abbreviations (about 18,600 on 2 MiB). Both now pass cases of a million bytes, called from Rust and Python (52 of 52
cases), and the comparison and the proofs below were run again on the repaired version.

As of 2026-12-25 the readers of line tables, abbreviations, units and the strings and addresses an entry
refers to compile with the pinned Cinch and pass their tests by hand. **What it reads
agrees with other readers** (conformance/verdict.txt): 2.8 million lines of answers with gimli's, on 30
builds of a sample, a Rust program and 9,000 damaged copies, and on the samples 4,354 rows, 3,272 entries and
926 names and addresses with GNU readelf and llvm-dwarfdump. **Its claims are
proved** (below), for the compiler and options proofs/result.json names. The search for an address's source line
is covered by those proofs, and for each of 20,678 addresses in the samples it gives the file, line and column that
llvm-symbolizer gives, or none where that gives none. **Called from Rust and from
Python**, installed as a wheel and as a crate, it gives the right answer on 52 of 52 cases and leaks nothing.

## Scope

| Part | What is read | State |
| --- | --- | --- |
| `.debug_line` | Tables of versions 2 to 5: header, directories and files, every row | Agrees with three other readers |
| | The row that covers an address | Agrees with llvm-symbolizer, on the samples |
| `.debug_abbrev`, `.debug_info` | Units of versions 4 and 5: headers, entries with their depth, every attribute form as its raw value | Agrees with three other readers |
| `.debug_str`, `.debug_line_str` | The names of a line table's files and directories | Agrees with three other readers |
| `.debug_str`, `.debug_line_str`, `.debug_str_offsets`, `.debug_addr` | The strings and addresses an entry refers to, numbered ones by the unit's own bases | Agrees with three other readers |
| 32-bit and 64-bit DWARF, either byte order, addresses of 1, 2, 4 and 8 bytes | | In the readers |
| Units of versions 2 and 3 | Nothing: refused by their version, though line tables of versions 2 and 3 are read (below) | Left out |
| Location and range lists, expressions evaluated, unwinding, `.debug_names`, split DWARF packages, `.debug_types`, writing | Nothing | Left out |
| Reading an entry's attributes one at a time, without a list | `open` gives an entry with its attributes' shapes, and `attribute` reads the value for one shape; `next` gives the entry with the list of them all | The two agree on every entry and every refusal of the conformance run |
| Relocatable `.o` files | Nothing: their sections need relocations applied first | Left out |

The library takes sections as `Bytes`. Finding them in a file is the standard library's `data/elf`.

A line table's rows come one at a time, so a caller holds one row however many a few bytes expand to.

Line tables of versions 2 and 3 are read and units of those versions are not. The two are numbered
apart: assemblers write version 2 and 3 tables beside version 4 units, so a program built today can
hold both. A unit of version 2 or 3 comes only from an old compiler, or one asked for old data.

`dwarf/locate` looks an address up by reading the tables from the start each time. That suits a few
addresses; a caller with many reads the rows once and keeps its own index.

Every module follows gimli's source, its error names included ([NOTICE](NOTICE)); upstream.json maps
each to its file. No text of the DWARF standard is copied.

## Differences from gimli

- Units of versions 2 and 3 are refused with `UnknownVersion`.
- A file named by the instruction `DW_LNE_define_file` is read and not added to the header's files.
- A numbered string or address is refused with `MissingBase` where the unit does not say what its numbers
  count from; gimli counts from 0. **So a split file (`.dwo`) of version 5 has its numbered strings
  refused**, though gimli reads them when told the file is split. A split unit's numbered addresses
  count from a base in the program's own file, and are refused too unless the caller gives that base.
  Strings numbered before version 5 count from 0, as in gimli.
- Finding the row that covers an address is ours; gimli leaves it to its callers.

## From Rust and Python

`cinch-dwarf.cinch` exports three functions: `find_line`, `check_lines` and `check_units`
([docs/package-readme.md](docs/package-readme.md)). The wheel is 343 KB and the
crate 408 KB, neither published. The 52 cases that pass from both languages are in `conformance/routes`, with the
run's result: sections of one C program that GCC built, with the lines GNU
`readelf` and `addr2line` give for its addresses, and an input written by hand for each refusal code.

## Claims

Stated in port.json and proved, with the answers in proofs/result.json: every byte read is in bounds, no
trap is reached and every loop ends, on any bytes whatever, **as long as memory and stack do not run out**; and no function has an effect or calls C. The false programs
under `proofs/false` were each refused. That an answer is right is tested, not proved, and no claim bounds time: units that
share one abbreviation table each read it again.

The pinned compiler has two known faults through which it can accept a false proof: it can take a reused
name for the outer one, and it can be talked into a loop that never ends. A text search finds neither
pattern in this library's own code (2026-12-25); the standard library's code was not searched. Both are
rows of the ports' shared list of assumptions, which port.json answers.

Nothing tests three of those assumptions. The conditions the compiler declares for its built-in operations
are taken to be strong enough for the claims about bounds and faults. Running out of memory is outside every
claim, and so is running out of stack. The proofs therefore did not exclude the crash described under
Status; the long cases in `conformance/routes` test for one. A file table with many columns is what we know to use the most stack.

## Conformance

Run on 2026-12-25 with no differences: 31 of 31 undamaged programs and 9,000 of 9,000 damaged copies read as gimli
reads them, 30 of 30 samples as readelf, llvm-dwarfdump and llvm-symbolizer do, and 3,913 answers that this library refuses by its
own rule were refused as stated, counted apart. There is no official DWARF test suite that
we know of. The step `conformance` builds one C
file with every C compiler on the machine, in DWARF 2 to 5, 32-bit and 64-bit, at two optimisation
levels, and asks four judges about it:

- **gimli 0.34.1**: this library's whole reading of each program must equal gimli's, and so for a Rust
  program and for 300 damaged copies of each C sample, where the two must also refuse alike. This shows
  only that the port is faithful: it would repeat gimli's mistakes. **Two refusals are this library's own**
  (Differences from gimli): units of versions 2 and 3, and numbers with nothing to count from. gimli reads
  on there, so our program around gimli gives the refusal itself and marks it. Those answers are counted
  apart, in no judge's total. Only the tests by hand show that they are right.
- **GNU readelf**, which shares no code with gimli: every row's address, line and statement flag, for
  tables of every version, and every entry's offset, depth, tag and number of attributes, for units of
  versions 4 and 5.
- **llvm-dwarfdump**, the only independent judge of columns, files and flags: every field of every row,
  and every entry's offset, depth and tag. Also every name (`DW_AT_name`) and low address (`DW_AT_low_pc`)
  with its reference followed, which judges the strings and addresses.
- **llvm-symbolizer**, for the search by address: the file, line and column of every address the samples'
  tables cover, and of two on each side, where most have none. It shares its line-table reader with
  llvm-dwarfdump, so what it adds is a second opinion on which row covers an address.

The verdict names the three tools' versions, and the step fails without any of them.

These tools are not asked about other attributes' values or damaged data. For damaged data gimli is
the only judge, and agreement there proves only agreement. Big-endian data and 4-byte addresses are not
reached.

## How much of gimli is here

<!-- coverage:begin -->
Counted by feature, so roughly, against the Rust crate gimli 0.34.1, and pyelftools at 52ce43518 where its DWARF part has more: 66 public features, of which 64 are planned here.

| | of all features | of the planned ones |
|---|---|---|
| Code | 27% (18 of 66) | 28% (18 of 64) |
| Tests | 22% (15 of 66) | 23% (15 of 64) |
| Proved in bounds | 27% (18 of 66) | 28% (18 of 64) |
| Proved never to trap | 27% (18 of 66) | 28% (18 of 64) |
| Proved to end | 27% (18 of 66) | 28% (18 of 64) |
| Proved right | 0% (0 of 66) | 0% (0 of 64) |

Code: we have it, for a program in Cinch; what Rust and Python can call is said elsewhere on this page. Tests: its answers were compared with the reference or an official test set. The three proofs of safety are counted apart: in bounds (every read and write by index stays inside its buffer), never to trap (running out of memory or stack is not counted as one), and always to end. All three hold of 27% (18 of 66), which is the one figure the results page gives. Proved right: that it gives the right answer is proved. A proof is of the port's own code: what that calls in the standard library is outside it, unless the claim says otherwise. A function with no read by index, or nothing that can trap, is ticked only where a claim covers it, and a type or a constant has nothing to prove and is not. Computed from the committed list and results, never typed in.

**Not written yet:** `Numbers in LEB128: written`, `Relocations applied while reading`, `Sections loaded by name into one value`, `A supplementary file, for data shared between programs`, `.debug_abbrev: tables kept and shared between units`, `.debug_info: headers of version 2 and 3 units`, `.debug_types: type units of version 4`, `Entries: the next one beside this, skipping its children`, `Entries: walked as a tree`, `Entries: an attribute found by its name`, `Attributes: the value by the attribute's own meaning, such as a language or an encoding`, `Attributes: read as a number or an expression whatever the form`, `Attributes: skipped unread`, `.debug_addr: its tables listed`, `The code ranges of a unit or an entry`, `Range lists: .debug_ranges and .debug_rnglists`, `Location lists: .debug_loc and .debug_loclists`, `Expressions: their operations read`, `Expressions: evaluated`, `Line tables: the instructions one by one`, `Line tables: files that an instruction defines`, `Line tables: sequences listed, and one resumed`, `.debug_aranges: which unit covers an address`, `.debug_pubnames and .debug_pubtypes`, `.debug_names: the name index of version 5`, `.debug_macinfo and .debug_macro`, `Split DWARF: a .dwo file's units with their parent's`, `Split DWARF packages: .debug_cu_index and .debug_tu_index`, `Unwinding: .debug_frame and .eh_frame entries`, `Unwinding: the search table of .eh_frame_hdr`, `Unwinding: rows of register rules`, `Unwinding: registers named, for nine processors`, `Constants as their names in the standard, and the reverse`, `Case folding for name lookup`, `Writing: units and entries`, `Writing: strings`, `Writing: line tables`, `Writing: range and location lists`, `Writing: expressions`, `Writing: frame tables`, `Writing: what was read, converted`, `pyelftools: a unit found by an offset within it`, `pyelftools: a type unit found by its signature`, `pyelftools: the entry a reference attribute names`, `pyelftools: an entry's parent, and its path of names`.

**Partly written, and counted as not written:**

- `Strings an attribute refers to by number: .debug_str_offsets`: a split file's, which give no base

**Left out on purpose:**

- `pyelftools: descriptions of values as readelf words them`, `pyelftools: a C++ type written out from its entry`: it is for printing, and gimli has none
<!-- coverage:end -->

## Speed

**Slower than gimli in both cases, 7.5 times for line tables and 14 times for entries, and faster than pyelftools in
both** (2026-12-25). `run.py compare` times the three on the same sections, taken from one Rust program, in one
process and on one clock (compare.cinch). Each library's loop is in its own language, one call a case.

pyelftools does more than the other two: it keeps every row and entry it reads, and fetches the text an attribute
refers to. That is what a Python program gets from its public calls. Finding the row for an address, and version 5
data, are not timed.

gimli has two ways to read an entry, and so does cinch-dwarf, so each is timed against its like. `entries` gives the
whole entry: a new list each time here, one buffer filled again and again in gimli (`read_entry`). `attributes` hands
each attribute on as it is read, by `attribute` here and `read_attribute` in gimli; pyelftools has no such call. It has not
been timed yet; counted, it runs 25% fewer instructions than `entries` in this library.

What each checks of its input was read in its source (bench/checks.json). cinch-dwarf and gimli check the same things
and decode the same fields: every row, and every attribute of every entry. pyelftools checks less: a read is held to
the section's end and not to the unit's, and it takes a unit's length, a number of more than 64 bits, a code given
twice and an address that overflows as they come.

The times below are of the version before entries were read without an object for each number. Since then the
entries case runs 30% fewer instructions; its time has not been measured again.

<!-- portbench:begin -->
<!-- DO NOT CHANGE - Autogenerated by portbench render.py. Edit the records in bench/results/ (by a bench run) instead. -->

2026-12-25 on chatg: chatg, 12 cores (Intel(R) Core(TM) Ultra X7 358H, microcode 0x11a), a KVM guest on girdwood, kernel 7.0.0-56-generic, load 0.7, 1.0, 2.3 at the start; Cinch Stage 3 at upstream `dd48b4847` (2026-12-24), unpatched; `--opt 2`, LTO thin. Milliseconds, the median of 10 launches' medians, each over 20 rounds after a warm-up; the chart shows every round and each median's 95% interval. Every implementation gave the same answer. The full report, with every run so far: [bench/report/](bench/report/README.md).

![cinch-dwarf against gimli: from 7.5x slower (lines) to 14x slower (entries) (time per call, lower is faster): read a Rust program's debugging data · dwarf/compare/2026-12-25T1335-chatg](bench/report/2026-12-25T1335-chatg.svg)

Each round is a faint dot and each median a large one with its 95% interval; the axis is logarithmic.

**read a Rust program's debugging data, `dwarf/compare/2026-12-25T1335-chatg`: time per call in milliseconds, and Cinch's time over each other's.** Cinch is faster than gimli in 0 of 2 cases and slower in 2; faster than pyelftools in 2 of 2 cases. A time is the median of 10 launches' medians, each over 20 rounds; a ratio is each launch's median of its rounds paired, then the median over launches, and below 1 Cinch is faster.

| case: what it times | cinch-dwarf, ms per call | gimli, ms per call | Cinch / gimli, time ratio, below 1 = Cinch faster | pyelftools, ms per call | Cinch / pyelftools, time ratio, below 1 = Cinch faster |
|---|---|---|---|---|---|
| read every row of the line tables (lines) | 0.468 | 0.0632 | 7.47 | 19.9 | 0.0238 |
| read every entry of the units, with its attributes (entries) | 4.70 | 0.339 | 14.0 | 84.3 | 0.0557 |

Every difference is significant at p < 0.05 (Wilcoxon's signed-rank test on the paired ratios, and the 95% interval lies beyond 1 by more than 5%, the spread between separate runs).
<!-- portbench:end -->

## Friction met

What slowed the port, by number in the Cinch Patch Series' friction log
([friction.md](https://github.com/pehr-net/cinch-patch-series/blob/main/friction.md)). Nothing here was new to it.

- **13**: a reserved word used as a name is never called reserved. It was met with a function named `resolve`
  and with a parameter named `data`.
- **37**: a name with a digit after a hyphen, `is-32`, is refused without the rule being named.
- **38**: a `case` inside a `let` is refused by its layout. The `case` moved to a function of its own.
- **19**: the prover does not follow a loop's measure through a record's field, so the line table's loops pass
  the position they go on from as an argument.
- **118 and 120**: a name used again inside a `let` or a pattern can silently mean the outer one. The library
  uses no name again, which a text search checks.
