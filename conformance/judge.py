"""Judge this library by gimli on the same DWARF sections (README, "Conformance").

    judge.py TESTEE REFERENCE WORK

builds conformance/samples with every C compiler here, in every DWARF version and format it writes,
takes the sections out of the linked programs, and compares the two programs' whole output: on each
sample, on the reference program's own sections, and on copies of the small samples with bytes
changed or cut off. Exit 1 on any difference, or when too little was compared.
"""
import random
import shutil
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEED, DAMAGED = 20261225, 300
SECTIONS = {'.debug_line': 'line', '.debug_abbrev': 'abbrev', '.debug_info': 'info'}
FLAGS = [f'-gdwarf-{v} {o}{w}' for v in (2, 3, 4, 5) for o in ('-O0', '-O2') for w in ('', ' -gdwarf64')]


def sections(path):
    """The debugging sections of a 64-bit little-endian ELF file, by the names the programs read."""
    b = path.read_bytes()
    if b[:6] != b'\x7fELF\x02\x01':
        sys.exit(f'{path}: not a 64-bit little-endian ELF file')
    at, = struct.unpack_from('<Q', b, 0x28)
    size, count, names = struct.unpack_from('<HHH', b, 0x3a)
    heads = [struct.unpack_from('<IIQQQQIIQQ', b, at + i * size) for i in range(count)]
    out = {}
    for h in heads:
        start = heads[names][4] + h[0]
        name = b[start:b.index(0, start)].decode()
        if name in SECTIONS:
            if h[2] & 0x800:
                sys.exit(f'{path}: {name} is compressed')
            out[SECTIONS[name]] = b[h[4]:h[4] + h[5]]
    return out


def ask(program, folder):
    r = subprocess.run([program, folder, 'little'], capture_output=True, timeout=600)
    return r.stdout if r.returncode == 0 else b'exit %d: ' % r.returncode + r.stderr[-300:]


def main():
    testee, reference, work = sys.argv[1:]
    work = Path(work)
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    samples, skipped = {}, []
    for cc in [c for c in ('clang', 'gcc') if shutil.which(c)]:
        for flags in FLAGS:
            program = work / 'program'
            made = subprocess.run([cc, *flags.split(), '-o', program, HERE / 'samples/shapes.c'], capture_output=True)
            if made.returncode:
                skipped.append(f'{cc} {flags}')
            else:
                samples[f'{cc} {flags}'] = sections(program)
    if len(samples) < 8:
        sys.exit(f'{len(samples)} samples built, fewer than 8; not built: {skipped}')
    questions = [(name, s, False) for name, s in samples.items()]
    questions.append(('the reference program', sections(Path(reference)), False))
    rng = random.Random(SEED)
    for name, whole in samples.items():
        for i in range(DAMAGED):
            s = dict(whole)
            part = rng.choice(sorted(s))
            b = bytearray(s[part])
            # Mostly near the front, where headers and shapes are.
            for _ in range(rng.choice((1, 1, 2, 5))):
                b[rng.randrange(min(len(b), rng.choice((16, 64, 256, 1 << 30))))] = rng.choice((0, 1, 2, 4, 5, 8, 127, 128, 255, rng.randrange(256)))
            if rng.random() < 0.2:
                del b[rng.randrange(len(b)):]
            s[part] = bytes(b)
            questions.append((f'{name}, damaged {i} in {part}', s, True))
    folder = work / 'sections'
    folder.mkdir()
    differ, lines, refusals = [], 0, set()
    for name, s, damaged in questions:
        for part in SECTIONS.values():
            (folder / part).write_bytes(s.get(part, b''))
        ours, theirs = ask(testee, folder), ask(reference, folder)
        lines += theirs.count(b'\n')
        if damaged:
            refusals |= {w.split(b'(')[0] for ln in theirs.splitlines() for w in ln.split()[-1:] if w[:1].isupper()}
        if ours != theirs:
            pair = next(((a, b) for a, b in zip(ours.splitlines(), theirs.splitlines()) if a != b), ('one ends early', ''))
            differ.append(f'{name}: ours {pair[0]!r}, gimli {pair[1]!r}')
    print(f'{len(samples)} samples, the reference program and {len(samples) * DAMAGED} damaged copies: '
          f'{lines} lines of gimli\'s compared, {len(refusals)} kinds of refusal among them')
    print('refusals:', b', '.join(sorted(refusals)).decode())
    if skipped:
        print('not built here:', '; '.join(skipped))
    print(f'{len(differ)} differ')
    for d in differ[:20]:
        print('DIFFERS', d[:400])
    if differ or len(refusals) < 8:
        sys.exit(1)


main()
