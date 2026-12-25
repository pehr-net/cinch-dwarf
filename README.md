# cinch-dwarf

Reading DWARF debugging data in Cinch: which source line, function and variable a program's machine
code came from. It ports the reading half of the Rust crate `gimli` 0.34.1 (gimli-rs/gimli at
0863a36ad, MIT OR Apache-2.0). It is one of the Cinch Ports.

**An independent port, owned by Pehr Anderson, in deference to the upstream authors.** It is not
affiliated with or endorsed by the gimli developers, the DWARF committee or the Cinch project. Where
this library and gimli disagree, the bug is ours until the DWARF specification says otherwise.

## Status

As of 2026-12-25 `dwarf/read` (numbers, strings and ranges) and `dwarf/line` (the line table) compile with
the pinned Cinch and pass their tests by hand. **The line table agrees with three other readers**: 419,245
lines of answers with gimli's, on 30 samples, a Rust program and 9,000 damaged copies, and 4,354 rows with GNU
readelf and llvm-dwarfdump, in tables of versions 2 to 5 (conformance/verdict-lines.txt). **Nothing else has
been compared, and no claim has been checked.** Written and never compiled: the abbreviation and unit readers, the
strings and addresses an entry refers to, the search for an address's source line, the functions for Rust and Python, and the claims to prove with the false
programs that must be refused. Do not depend on this library yet.

## Scope

| Part | What is read | State |
| --- | --- | --- |
| `.debug_line` | Tables of versions 2 to 5: header, directories and files, every row | Agrees with three other readers |
| | The row that covers an address | Written, never compiled |
| `.debug_abbrev`, `.debug_info` | Units of versions 4 and 5: headers, entries with their depth, every attribute form as its raw value | Written, never compiled |
| `.debug_str`, `.debug_line_str` | The names of a line table's files and directories | Written, never compiled |
| `.debug_str`, `.debug_line_str`, `.debug_str_offsets`, `.debug_addr` | The strings and addresses an entry refers to, numbered ones by the unit's own bases | Written, never compiled |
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
- **A split file (`.dwo`) of version 5 gets wrong strings.** Its strings are numbered from after a header
  whose size it does not state. gimli allows for that when told the file is split; `dwarf/refer` counts
  from 0.
- Finding the row that covers an address is ours; gimli leaves it to its callers.

## From Rust and Python

`cinch-dwarf.cinch` exports three functions: `find_line`, `check_lines` and `check_units`
([docs/package-readme.md](docs/package-readme.md)). Not built yet. The cases that must pass from both
languages are in `conformance/routes`: sections of one C program that GCC built, with the lines GNU
`readelf` and `addr2line` give for its addresses, and an input written by hand for each refusal code.

## Claims

Stated in port.json and **not checked yet**: every byte read is in bounds, nothing faults, every loop
ends, and no function has an effect or calls C. Each has false programs under `proofs/false` that the
prover must refuse. That an answer is right is tested, not proved, and no claim bounds time: units that
share one abbreviation table each read it again.

## Conformance

Run for line tables only (`conformance-lines`), with no differences. There is no official DWARF test suite that
we know of. The step `conformance` builds one C
file with every C compiler on the machine, in DWARF 2 to 5, 32-bit and 64-bit, at two optimisation
levels, and asks three judges about it:

- **gimli 0.34.1**: this library's whole reading of each program must equal gimli's, and so for a Rust
  program and for 300 damaged copies of each C sample, where the two must also refuse alike. This shows
  only that the port is faithful: it would repeat gimli's mistakes.
- **GNU readelf**, which shares no code with gimli: every row's address, line and statement flag, for
  tables of every version, and every entry's offset, depth, tag and number of attributes, for units of
  versions 4 and 5.
- **llvm-dwarfdump**, the only independent judge of columns, files and flags: every field of every row,
  and every entry's offset, depth and tag. Also every name (`DW_AT_name`) and low address (`DW_AT_low_pc`)
  with its reference followed, which judges the strings and addresses.

The verdict names both tools' versions, and the step fails without either.

The two dump tools are not asked about other attributes' values or damaged data. For damaged data gimli is
the only judge, and agreement there proves only agreement. Big-endian data and 4-byte addresses are not
reached.
