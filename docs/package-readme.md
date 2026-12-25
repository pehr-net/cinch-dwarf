# cinch-dwarf

Which source line a program's address came from, read from its DWARF debugging data by a library
written in Cinch. Linux, 64-bit.

```python
import cinch_dwarf

# The sections of a program, as bytes; taking them out of the file is up to you.
cinch_dwarf.find_line(debug_line, debug_line_str, debug_str, 0x401176, 8, 0)   # b"/src/shapes.c:17:43"
```

| Function | Gives |
| --- | --- |
| `find_line(line, line_str, str, address, address_size, big)` | `PATH:LINE:COLUMN`; empty when no line covers the address; an error with a code |
| `check_lines(line, address_size, big)` | 0 when every line table reads to its end, else a code from 1 to 23 |
| `check_units(info, abbrev, big)` | 0 when every unit reads to its last entry, else a code |

**`find_line` stops the calling program on a valid line table with very many rows**: from about 21,700 rows
on a 2 MiB stack and 87,200 on an 8 MiB one. Until that is fixed, refuse a `.debug_line` of more than
20,000 bytes, or call it on a thread whose stack is 128 times the section's size.

**`check_units` does too on very many abbreviations**, from about 18,600 on a 2 MiB stack, and is slow well before
that: refuse a `.debug_abbrev` of more than 80,000 bytes.

`address_size` is 8 for a 64-bit program, and `big` is 1 for big-endian data. The sections must be
those of a linked program, uncompressed. A path is relative when the table does not say which
directory the program was compiled in, as tables before version 5 do not. Line tables of versions 2
to 5 are read, and units of versions 4 and 5. Every call reads its sections again from the start, so
this suits a few addresses, not millions.

The Rust crate has the same functions and returns the same answers. The codes are listed at the top
of `cinch-dwarf.cinch`.

An independent port of the reading half of the Rust crate `gimli`, not affiliated with or endorsed by
its authors or the DWARF committee. Apache-2.0.
