"""pyelftools' side of compare.cinch: the same two sums as competitors/src/lib.rs, over the public
calls a Python program makes. Every pass starts from a new DWARFInfo, since one keeps what it has read.
"""
import io
from pathlib import Path

from elftools.dwarf.dwarfinfo import DebugSectionDescriptor, DwarfConfig, DWARFInfo

SECTIONS = {'info': 'info', 'abbrev': 'abbrev', 'line_all': 'line', 'str': 'str', 'line_str': 'line_str', 'str_offsets': 'str_offsets', 'addr': 'addr'}
OTHERS = ('aranges', 'frame', 'loc', 'ranges', 'pubtypes', 'pubnames', 'loclists', 'rnglists', 'sup', 'types')


def work(folder):
    return {name: (Path(folder) / file).read_bytes() for file, name in SECTIONS.items()}


def reader(w):
    given = {f'debug_{name}_sec': DebugSectionDescriptor(io.BytesIO(b), f'.debug_{name}', 0, len(b), 0) if b else None
             for name, b in w.items()}
    return DWARFInfo(config=DwarfConfig(little_endian=True, machine_arch='x64', default_address_size=8),
                     eh_frame_sec=None, gnu_debugaltlink_sec=None, **{f'debug_{n}_sec': None for n in OTHERS}, **given)


def lines(w):
    total, d = 0, reader(w)
    for unit in d.iter_CUs():
        for entry in d.line_program_for_CU(unit).get_entries():
            if entry.state is not None:
                total += 1 + entry.state.line
    return total


def entries(w):
    total = 0
    for unit in reader(w).iter_CUs():
        for die in unit.iter_DIEs():
            if not die.is_null():
                total += die.offset + len(die.attributes)
    return total
