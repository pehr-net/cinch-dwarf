#!/usr/bin/env python3
"""Write the long route inputs in conformance/routes, a million of DWARF's smallest items, and check their answers with GNU readelf.

    python3 conformance/long-routes.py

- long-line.bin: a line table of version 4 whose program is a million one-byte operations, each a
  row at the next address: line 1 up to 0x1000 + 999,999, line 2 at 0x1000 + 1,000,000.
- long-quiet.bin: one whose million one-byte operations give no row, before a single row at the end.
- long-flat.bin: a unit of version 4 with a million entries of one byte below its first.
- long-deep.bin: one with 500,000 entries, each inside the one before.
- long-abbrev.bin: the shapes of both.

Needs binutils (readelf, objcopy). Nothing is written until readelf agrees.
"""
import pathlib
import struct
import subprocess
import tempfile

HERE = pathlib.Path(__file__).resolve().parent / 'routes'
N = 1_000_000


def sized(body):
    return struct.pack('<I', len(body)) + body


def line_table(operations):
    tables = bytes([1, 1, 1, 0xfb, 14, 13, 0, 1, 1, 1, 1, 0, 0, 0, 1, 0, 0, 1]) + b'\0' + b'a.c\0\0\0\0' + b'\0'
    program = b'\0\x09\x02' + struct.pack('<Q', 0x1000) + operations + b'\x02\x01' + b'\0\x01\x01'
    return sized(struct.pack('<HI', 4, len(tables)) + tables + program)


def unit(entries):
    return sized(struct.pack('<HIB', 4, 0, 8) + entries)


ABBREV = bytes([1, 0x11, 1, 0, 0, 2, 0x24, 0, 0, 0, 3, 0x0b, 1, 0, 0, 0])
FILES = {
    'long-line.bin': line_table(b'\x20' * (N - 1) + b'\x21'),
    'long-quiet.bin': line_table(b'\x06' * N + b'\x01'),
    'long-flat.bin': unit(b'\x01' + b'\x02' * N + b'\0'),
    'long-deep.bin': unit(b'\x01' + b'\x03' * (N // 2) + b'\0' * (N // 2) + b'\0'),
    'long-abbrev.bin': ABBREV,
}


def readelf(what, sections):
    """readelf's lines on an object made of `sections`, {name: bytes}."""
    with tempfile.TemporaryDirectory(dir=HERE.parents[1] / 'scratch') as d:
        d = pathlib.Path(d)
        (d / 'empty').write_bytes(b'\0')
        add = []
        for i, (name, data) in enumerate(sections.items()):
            (d / str(i)).write_bytes(data)
            add += ['--add-section', f'{name}={d / str(i)}']
        subprocess.run(['objcopy', '-I', 'binary', '-O', 'elf64-x86-64', *add, d / 'empty', d / 'o'], check=True)
        out = subprocess.run(['readelf', '--wide', f'--debug-dump={what}', d / 'o'], capture_output=True, text=True, check=True)
        assert not out.stderr, out.stderr[:500]
        return out.stdout.splitlines()


rows = [x for x in readelf('rawline', {'.debug_line': FILES['long-line.bin']}) if 'Special opcode' in x]
assert len(rows) == N
assert rows[-2].split('to ', 1)[1].startswith(f'{0x1000 + N - 1:#x}') and rows[-2].endswith('to 1'), rows[-2]
assert rows[-1].split('to ', 1)[1].startswith(f'{0x1000 + N:#x}') and rows[-1].endswith('to 2'), rows[-1]
quiet = readelf('rawline', {'.debug_line': FILES['long-quiet.bin']})
assert sum('Set is_stmt' in x for x in quiet) == N and sum(x.endswith(' Copy') for x in quiet) == 1
for name, tag, count, deepest in (('long-flat.bin', 'DW_TAG_base_type', N, 1), ('long-deep.bin', 'DW_TAG_lexical_block', N // 2, N // 2)):
    found = [x for x in readelf('info', {'.debug_info': FILES[name], '.debug_abbrev': ABBREV}) if tag in x]
    assert len(found) == count and max(int(x.split('<')[1].split('>')[0]) for x in found) == deepest, (name, len(found), found[-1])
for name, data in FILES.items():
    (HERE / name).write_bytes(data)
    print(name, len(data))
