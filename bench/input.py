"""The sections compare.cinch reads, taken from a program built with debugging information.

    input.py PROGRAM FOLDER

Units of 4 to 64 KB of the program's .debug_info, in order, until 128 KB are taken, with the line table
each names, one after another in `line`; the other sections whole. `line_all` is .debug_line as it was, for
a reader that goes from a unit to its table. pyelftools finds the sections and the units. Prints what was taken.
"""
import struct
import sys
from pathlib import Path

from elftools.elf.elffile import ELFFile

LEAST, MOST, ENOUGH = 4 << 10, 64 << 10, 128 << 10


def main(program, folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    with open(program, 'rb') as f:
        elf = ELFFile(f)
        held = {n: s.data() if (s := elf.get_section_by_name(f'.debug_{n}')) else b'' for n in ('info', 'abbrev', 'line', 'str', 'line_str', 'str_offsets', 'addr')}
        info, line, versions, units = b'', b'', set(), 0
        for unit in elf.get_dwarf_info().iter_CUs():
            size = unit.size
            table = unit.get_top_DIE().attributes.get('DW_AT_stmt_list')
            if not LEAST <= size <= MOST or unit['version'] not in (4, 5) or unit.structs.dwarf_format != 32 or table is None:
                continue
            info += held['info'][unit.cu_offset:unit.cu_offset + size]
            length, = struct.unpack_from('<I', held['line'], table.value)
            line += held['line'][table.value:table.value + 4 + length]
            versions.add(unit['version'])
            units += 1
            if len(info) >= ENOUGH:
                break
    if len(info) < ENOUGH:
        sys.exit(f'{program}: only {len(info)} bytes of units of the size wanted')
    held['line_all'] = held['line']
    held['info'], held['line'] = info, line
    for name, b in held.items():
        (folder / name).write_bytes(b)
    print(f'{units} units of DWARF {" and ".join(map(str, sorted(versions)))}, {len(info):,} bytes, and their line tables, {len(line):,} bytes')


main(*sys.argv[1:])
