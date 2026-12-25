# cinch-dwarf

Reading DWARF debugging data in Cinch: which source line, function and variable a program's machine
code came from. It ports the reading half of the Rust crate `gimli` 0.34.1 (gimli-rs/gimli at
0863a36ad, MIT OR Apache-2.0). It is one of the Cinch Ports.

**An independent port, owned by Pehr Anderson, in deference to the upstream authors.** It is not
affiliated with or endorsed by the gimli developers, the DWARF committee or the Cinch project. Where
this library and gimli disagree, the bug is ours until the DWARF specification says otherwise.

## Status

As of 2026-12-25 **nothing here has been compiled, tested or proved.** The line table, abbreviation
and unit readers are written, with tests by hand and a comparison with gimli. Until a build has
passed, do not depend on this library.

## Scope

| Part | What is read | State |
| --- | --- | --- |
| `.debug_line` | Tables of versions 2 to 5: header, directories and files, every row | Written, never compiled |
| `.debug_abbrev`, `.debug_info` | Units of versions 4 and 5: headers, entries with their depth, every attribute form as its raw value | Written, never compiled |
| `.debug_str`, `.debug_line_str`, `.debug_str_offsets`, `.debug_addr` | The strings and addresses the two above refer to | Not written |
| 32-bit and 64-bit DWARF, either byte order, addresses of 1, 2, 4 and 8 bytes | | In the readers |
| Units of versions 2 and 3 | Nothing: refused by their version | Left out |
| Location and range lists, expressions evaluated, unwinding, `.debug_names`, split DWARF packages, `.debug_types`, writing | Nothing | Left out |
| Relocatable `.o` files | Nothing: their sections need relocations applied first | Left out |

The library takes sections as `Bytes`. Finding them in a file is the standard library's `data/elf`.

A line table's rows come one at a time, so a caller holds one row however many a few bytes expand to.

Tables of versions 2 and 3 are read though units of those versions are not, because assemblers write
them beside newer units.

Every module follows gimli's source, its error names included ([NOTICE](NOTICE)); upstream.json maps
each to its file. The DWARF standard was consulted through gimli and through no copied text or table.

## Differences from gimli

- Units of versions 2 and 3 are refused with `UnknownVersion`.
- A file named by the instruction `DW_LNE_define_file` is read and not added to the header's files.

## Conformance

Not run yet. There is no official DWARF test suite that we know of, so gimli 0.34.1 is the judge. The
step `conformance` builds one C file with every C compiler on the machine, in DWARF 2 to 5, 32-bit and
64-bit, at two optimisation levels, and compares this library's whole reading of each program with
gimli's. It does the same for a Rust program, and for 300 damaged copies of each C sample, where the
two must also refuse alike.

gimli can show only that this library is faithful to it: this is a port, and would repeat gimli's
mistakes. An independent check, against GNU `readelf` and `llvm-dwarfdump`, is not written yet, so
nothing here claims that an answer is right by the standard. For damaged data gimli is the only judge,
and agreement there proves only agreement. Big-endian data and 4-byte addresses are not reached.
