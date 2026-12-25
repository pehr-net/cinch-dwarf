# cinch-dwarf

Reading DWARF debugging data in Cinch: which source line, function and variable a program's machine
code came from. It ports the reading half of the Rust crate `gimli` 0.34.1 (gimli-rs/gimli at
0863a36ad, MIT OR Apache-2.0). It is one of the Cinch Ports.

**An independent port, owned by Pehr Anderson, in deference to the upstream authors.** It is not
affiliated with or endorsed by the gimli developers, the DWARF committee or the Cinch project. Where
this library and gimli disagree, the bug is ours until the DWARF specification says otherwise.

## Status

**Known fault, found on 2026-12-25: `find-line` stops the calling program on a valid line table with very
many rows**, from Cinch, Rust and Python alike. It uses about 96 bytes of stack for each row of the table and
runs out: called from Python, a table of 21,676 rows was answered and one of 21,737 crashed on a 2 MiB
stack, and on an 8 MiB stack 87,165 were answered and 87,409 crashed. Large source files reach that. Until it is
fixed, refuse a `.debug_line` section of more than 20,000 bytes, since a row takes at least one byte, or call
`find_line` on a thread whose stack is 128 times the section's size. `dwarf/locate`'s `find-row`, which it
calls, has the same fault. `check-lines` read a table of a million rows without trouble.

As of 2026-12-25 the readers of line tables, abbreviations, units and the strings and addresses an entry
refers to compile with the pinned Cinch and pass their tests by hand. **What it reads
agrees with other readers** (conformance/verdict.txt): 2.8 million lines of answers with gimli's, on 30
builds of a sample, a Rust program and 9,000 damaged copies, and on the samples 4,354 rows, 3,272 entries and
926 names and addresses with GNU readelf and llvm-dwarfdump. **Its claims are
proved** (below), for the compiler and options proofs/result.json names. The search for an address's source line
is covered by those proofs, and for each of 20,678 addresses in the samples it gives the file, line and column that
llvm-symbolizer gives, or none where that gives none. **Called from Rust and from
Python**, installed as a wheel and as a crate, it gave the right answer on 41 of 41 cases and leaked nothing.

**Found on 2026-12-25: `find-line` runs out of stack on a long line table and stops the whole program**, up
to and including 60292c2, since `locate/scan` kept some stack for every row. A valid table of a million rows does it.
The loop has been rewritten; that version has not been built, run or proved again yet. `check-lines`, which reads
the same table without the search, was not affected.

## Scope

| Part | What is read | State |
| --- | --- | --- |
| `.debug_line` | Tables of versions 2 to 5: header, directories and files, every row | Agrees with three other readers |
| | The row that covers an address | Agrees with llvm-symbolizer, on the samples; crashes on very long tables (Status) |
| `.debug_abbrev`, `.debug_info` | Units of versions 4 and 5: headers, entries with their depth, every attribute form as its raw value | Agrees with three other readers |
| `.debug_str`, `.debug_line_str` | The names of a line table's files and directories | Agrees with three other readers |
| `.debug_str`, `.debug_line_str`, `.debug_str_offsets`, `.debug_addr` | The strings and addresses an entry refers to, numbered ones by the unit's own bases | Agrees with three other readers |
| 32-bit and 64-bit DWARF, either byte order, addresses of 1, 2, 4 and 8 bytes | | In the readers |
| Units of versions 2 and 3 | Nothing: refused by their version, though line tables of versions 2 and 3 are read (below) | Left out |
| Location and range lists, expressions evaluated, unwinding, `.debug_names`, split DWARF packages, `.debug_types`, writing | Nothing | Left out |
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
([docs/package-readme.md](docs/package-readme.md)). The wheel is 350 KB and the
crate 415 KB, neither published. The 41 cases that pass from both languages are in `conformance/routes`, with the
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
claim, and so is running out of stack. The proofs therefore do not exclude the crash of `find-line` described
under Status. Apart from that search, a file table with many columns is what we know to use the most stack.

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

## Speed

No speed has been measured yet. Nothing here says how this library compares with gimli or any other reader.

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
