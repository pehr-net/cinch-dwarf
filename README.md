# cinch-dwarf

Reading DWARF debugging data in Cinch: which source line, function and variable a program's machine
code came from. It ports the reading half of the Rust crate `gimli` 0.34.1 (gimli-rs/gimli at
0863a36ad, MIT OR Apache-2.0). It is one of the Cinch Ports.

**An independent port, owned by Pehr Anderson, in deference to the upstream authors.** It is not
affiliated with or endorsed by the gimli developers, the DWARF committee or the Cinch project. Where
this library and gimli disagree, the bug is ours until the DWARF specification says otherwise.

## Scope

| Part | What is read | State |
| --- | --- | --- |
| `.debug_line` | Tables of versions 2 to 5: header, directories and files, every row | Written, never compiled |
| `.debug_abbrev`, `.debug_info` | Units of versions 4 and 5: headers, entries with their depth, every attribute form as its raw value | Not written |
| `.debug_str`, `.debug_line_str`, `.debug_str_offsets`, `.debug_addr` | The strings and addresses the two above refer to | Not written |
| 32-bit and 64-bit DWARF, either byte order, addresses of 1, 2, 4 and 8 bytes | | In the readers |
| Units of versions 2 and 3, location and range lists, expressions evaluated, unwinding, `.debug_names`, split DWARF packages, `.debug_types`, writing | Nothing | Left out |
| Relocatable `.o` files | Nothing: their sections need relocations applied first | Left out |

The library takes sections as `Bytes`. Finding them in a file is the standard library's `data/elf`.

A line table's rows come one at a time, so a caller holds one row however many a few bytes expand to.

## Differences from gimli

- A file named by the instruction `DW_LNE_define_file` is read and not added to the header's files.

## Conformance

Not run yet. There is no official DWARF test suite that we know of, so the judges are other readers on
the same files: gimli 0.34.1 for every answer and every refusal, and `llvm-dwarfdump` and GNU
`readelf`, each written apart from gimli, for line rows, entries and attributes.
