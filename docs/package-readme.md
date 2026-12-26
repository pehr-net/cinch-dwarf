# cinch-dwarf

Which source line a program's address came from, read from its DWARF debugging data by a library
written in Cinch. Linux, 64-bit.

**Don't read units from files of people you don't trust, until this is repaired** (found 2026-12-26). A small
file can keep the reader of units, `check_units` from Rust and Python, busy for a very long time, in two ways:

- An entry of one byte may name a shape with very many attributes that take no bytes, and all of them are walked for
  each such entry.
- Each unit reads its whole abbreviation table again, however small the unit is.

By calculation, not measured: two sections of 1 MiB each can ask for some 500 billion steps, about 1,000,000 entries
times 500,000 attributes.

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

`address_size` is 8 for a 64-bit program, and `big` is 1 for big-endian data. The sections must be
those of a linked program, uncompressed. A path is relative when the table does not say which
directory the program was compiled in, as tables before version 5 do not. Line tables of versions 2
to 5 are read, and units of versions 4 and 5. Every call reads its sections again from the start, so
this suits a few addresses, not millions.

The Rust crate has the same functions and returns the same answers. The codes are listed at the top
of `cinch-dwarf.cinch`.

An independent port of the reading half of the Rust crate `gimli`, not affiliated with or endorsed by
its authors or the DWARF committee. Apache-2.0.
