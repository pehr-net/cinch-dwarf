"""Judge this library by gimli on the same DWARF sections (README, "Conformance").

    judge.py TESTEE LOCATE REFERENCE WORK RESULT [lines]

builds conformance/samples with every C compiler here, in every DWARF version and format it writes,
takes the sections out of the linked programs, and compares the two programs' whole output: on each
sample, on the reference program's own sections, and on copies of the small samples with bytes
changed or cut off. Then it judges this library's reading of each sample by GNU readelf and by
llvm-dwarfdump, which share no code with gimli, and the source line it gives for every address of a
sample (LOCATE, testee-locate.cinch) by llvm-symbolizer. An answer that the reference program marks as not
gimli's is counted apart and in no judge's total. The counts go to RESULT. With `lines`
only line tables are asked about, and RESULT is not written. Exit 1 on any difference, or when too little
was compared.
"""
import datetime
import json
import os
import random
import re
import shutil
import struct
import subprocess
import sys
from collections import Counter
from itertools import zip_longest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEED, DAMAGED = 20261225, 300
SECTIONS = {'.debug_line': 'line', '.debug_abbrev': 'abbrev', '.debug_info': 'info', '.debug_str': 'str',
            '.debug_line_str': 'line_str', '.debug_str_offsets': 'str_offsets', '.debug_addr': 'addr'}
OWN = b' (not gimli)'   # as in reference/src/main.rs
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


def compare(ours, theirs, own, own_wrong):
    """The first line on which gimli and this library differ, or None. A line marked OWN is counted in
    `own`, by its refusal, and in `own_wrong` where this library's differs."""
    first = None
    for a, b in zip_longest(ours.splitlines(), theirs.splitlines(), fillvalue=b'(no more)'):
        if b.endswith(OWN):
            b = b.removesuffix(OWN)
            kind = b.split()[-1].decode()
            own[kind] += 1
            own_wrong[kind] += a != b
        elif a != b and first is None:
            first = a, b
    return first


def said(*command):
    """A dump tool's lines; a warning of it is a failure, since its answer is then in doubt."""
    r = subprocess.run(command, capture_output=True, text=True, errors='replace', timeout=600)
    if r.returncode or r.stderr.strip():
        sys.exit(f'{command[0]} on {command[-1]}: exit {r.returncode}: {r.stderr.strip()[:300]}')
    return r.stdout.splitlines()


def read_by_readelf(program):
    """Rows as (address, line, is_stmt), the line None where a sequence ends, and entries as
    (offset, depth, tag's name or None, how many attributes)."""
    rows, entries = [], []
    for ln in said('readelf', '--debug-dump=decodedline', program):
        if m := re.search(r'\s(\d+|-)\s+(0x[0-9a-f]+|0)(\[\d+\])?(\s+\d+)?(\s+x)?\s*$', ln):
            rows.append((int(m[2], 16), None, None) if m[1] == '-' else (int(m[2], 16), int(m[1]), bool(m[5])))
    for ln in said('readelf', '--debug-dump=info', program):
        if m := re.match(r'\s*<([0-9a-f]+)><([0-9a-f]+)>: Abbrev Number: (\d+)(?: \((\w+)\))?', ln):
            entries.append([int(m[2], 16), int(m[1], 16), m[4], 0])
        elif re.match(r'\s*<[0-9a-f]+>\s+DW_AT_', ln):
            entries[-1][3] += 1
    return rows, [tuple(e) for e in entries]


def read_by_llvm(tool, program):
    """Rows as (address, line, column, file, isa, discriminator, operation, flags), entries as
    (offset, depth, tag's name or None), and every name and low address the entries give."""
    rows, entries, referred = [], [], []
    for ln in said(tool, '--debug-line', program):
        if m := re.match(r'0x([0-9a-f]{16})' + r'\s+(\d+)' * 6 + r'((?:\s+\w+)*)\s*$', ln):
            rows.append((int(m[1], 16), *map(int, m.groups()[1:7]), frozenset(m[8].split())))
    for ln in said(tool, '--debug-info', program):
        if m := re.match(r'0x([0-9a-f]+): ( *)(DW_TAG_\w+|NULL)', ln):
            entries.append((int(m[1], 16), len(m[2]) // 2, None if m[3] == 'NULL' else m[3]))
        elif m := re.match(r'\s+DW_AT_name\s+\("(.*)"\)$', ln):
            referred.append(m[1])
        elif m := re.match(r'\s+DW_AT_low_pc\s+\(0x([0-9a-f]+)\)$', ln):
            referred.append(int(m[1], 16))
    return rows, entries, referred


def llvm_tool(name):
    return next((t for t in (name, *(f'{name}-{v}' for v in range(30, 13, -1))) if shutil.which(t)), None)


def addresses_of(text):
    """Every address our rows cover, and two on each side of every sequence."""
    asked, first = set(), None
    for address, *_, flags in read_by_us(text)[0]:
        first = address if first is None else first
        if 'end_sequence' in flags:
            asked |= set(range(max(first - 2, 0), address + 2))
            first = None
    return sorted(asked)


def located(locate, programs, samples, answers, folder):
    """The source line of every address of each sample, ours against llvm-symbolizer's. Returns the
    differences and the names of the samples that have one."""
    tool = llvm_tool('llvm-symbolizer')
    if not tool:
        return ['llvm-symbolizer is needed, for the search by address'], set(programs)
    print(f'{tool}:', next(ln.strip() for ln in said(tool, '--version') if re.search(r'\d+\.\d+', ln)))
    differ, told, asked_of, found, nowhere = [], set(), 0, 0, 0
    for name, program in programs.items():
        asked = addresses_of(answers[name])
        for part in SECTIONS.values():
            (folder / part).write_bytes(samples[name].get(part, b''))
        (folder / 'asked').write_bytes(struct.pack(f'<{len(asked)}Q', *asked))
        r = subprocess.run([locate, folder], capture_output=True, timeout=600)
        ours = r.stdout.decode().splitlines() if r.returncode == 0 else [f'exit {r.returncode}']
        r = subprocess.run([tool, f'--obj={program}', '--functions=none', '--no-inlines'], text=True, capture_output=True,
                           input=''.join(f'{a:#x}\n' for a in asked), timeout=600)
        theirs = r.stdout.split()
        if r.returncode or not len(ours) == len(theirs) == len(asked) or not asked:
            differ.append(f'{name}, lines: {len(asked)} addresses, ours {len(ours)}, {tool} {len(theirs)}, exit {r.returncode} {r.stderr[:200]}')
            told.add(name)
            continue
        for a, x, y in zip(asked, ours, theirs):
            # A table before version 5 may leave a path relative to a directory that only the unit names.
            same = y.startswith('??') if x == 'none' else x == y or not os.path.isabs(x) and y.endswith('/' + x)
            asked_of, found, nowhere = asked_of + 1, found + (x != 'none'), nowhere + (x == 'none')
            if not same:
                differ.append(f'{name}, line of {a:#x}: ours {x}, {tool} {y}')
                told.add(name)
    print(f'the source line of {asked_of} addresses asked of both: {found} have one and {nowhere} have none')
    if not found or not nowhere:
        differ.append('too little compared: addresses with a line and addresses without one are needed')
    return differ, told


FLAG_NAMES = ('is_stmt', 'basic_block', 'end_sequence', 'prologue_end', 'epilogue_begin')


def read_by_us(text):
    """Our program's rows as read_by_llvm gives them; its entries as (offset, depth, tag, attributes), and
    every name (attribute 3) and low address (17) the entries give, followed where they refer."""
    rows, entries, referred = [], [], []
    for ln in text.decode().splitlines():
        w = ln.split()
        if ln.startswith('row '):
            address, op, file, line, column = map(int, w[1:6])
            flags = frozenset(n for n, on in zip(FLAG_NAMES, w[6]) if on == '1')
            rows.append((address, line, column, file, int(w[7]), int(w[8]), op, flags))
        elif ln.startswith('entry '):
            entries.append([int(w[1]), int(w[2]), int(w[3]), 0])
        elif ln.startswith(' '):
            entries[-1][3] += 1
            if w[0] == '3':
                referred.append(bytes.fromhex(w[-1] if w[-1] not in ('=', 'text') else '').decode())
            elif w[0] == '17':
                referred.append(int(w[-1]))
    return rows, [tuple(e) for e in entries], referred


def independently(programs, answers, only_lines):
    """Our answers on the samples against the two dump tools'. The tools name a tag and we number it,
    so a name must always meet the same number. Returns the differences."""
    llvm = llvm_tool('llvm-dwarfdump')
    if not llvm or not shutil.which('readelf'):
        return ['readelf and llvm-dwarfdump are both needed, the second for columns, files and flags']
    for tool in ('readelf', llvm):
        print(f'{tool}:', next(ln.strip() for ln in said(tool, '--version') if re.search(r'\d+\.\d+', ln)))
    differ, numbers, tables, compared = [], {}, set(), {'rows': 0, 'entries': 0, 'names and addresses': 0}
    for name, program in programs.items():
        text = answers[name]
        rows, entries, referred = read_by_us(text)
        tables |= {int(ln.split()[2]) for ln in text.decode().splitlines() if ln.startswith('table ')}
        new = any(ln.startswith(b'unit ') and b'UnknownVersion' not in ln for ln in text.splitlines())
        theirs, tree = read_by_readelf(program)
        plain = [(r[0], None, None) if 'end_sequence' in r[7] else (r[0], r[1], 'is_stmt' in r[7]) for r in rows]
        asked = [('readelf', 'rows', plain, theirs)]
        if new:
            asked.append(('readelf', 'entries', [(e[0], e[1], e[3]) for e in entries], [(e[0], e[1], e[3]) for e in tree]))
            tags = [(e[2], t[2]) for e, t in zip(entries, tree)]
        else:
            tags = []
        theirs, tree, followed = read_by_llvm(llvm, program)
        asked.append((llvm, 'rows', rows, theirs))
        if new:
            asked.append((llvm, 'entries', [e[:2] for e in entries], [e[:2] for e in tree]))
            asked.append((llvm, 'names and addresses', referred, followed))
            tags += [(e[2], t[2]) for e, t in zip(entries, tree)]
        for tool, what, ours, others in asked:
            compared[what] += len(others)
            if not others or ours != others:
                pair = next(((a, b) for a, b in zip(ours, others) if a != b), (f'{len(ours)} {what}', f'{len(others)}'))
                differ.append(f'{name}, {what}: ours {pair[0]!r}, {tool} {pair[1]!r}')
        for number, tag in tags:
            if numbers.setdefault(tag, number) != number:
                differ.append(f'{name}: {tag} is tag {number} here and {numbers[tag]} elsewhere')
    if len(set(numbers.values())) != len(numbers):
        differ.append(f'two tag names have one number: {numbers}')
    print(f'against the two: {", ".join(f"{n} {what}" for what, n in compared.items())} compared, '
          f'tables of versions {sorted(tables)}, {len(numbers)} kinds of tag')
    if not tables & {2, 3} or not tables & {5} or not (all(compared.values()) or only_lines):
        differ.append('too little compared: a table of version 2 or 3, one of version 5, entries, names and addresses are needed')
    return differ


def main():
    testee, locate, reference, work, result, *only = sys.argv[1:]
    if only not in ([], ['lines']):
        sys.exit(__doc__)
    work = Path(work)
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    samples, programs, skipped = {}, {}, []
    for cc in [c for c in ('clang', 'gcc') if shutil.which(c)]:
        for flags in FLAGS:
            program = work / f'program-{len(samples)}'
            made = subprocess.run([cc, *flags.split(), '-o', program, HERE / 'samples/shapes.c'], capture_output=True)
            if made.returncode:
                skipped.append(f'{cc} {flags}')
            else:
                samples[f'{cc} {flags}'] = sections(program)
                programs[f'{cc} {flags}'] = program
    if len(samples) < 8:
        sys.exit(f'{len(samples)} samples built, fewer than 8; not built: {skipped}')
    questions = [(name, s, False) for name, s in samples.items()]
    questions.append(('the reference program', sections(Path(reference)), False))
    rng = random.Random(SEED)
    for name, whole in samples.items():
        for i in range(DAMAGED):
            s = dict(whole)
            part = 'line' if only else rng.choice(sorted(s))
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
    differ, lines, refusals, answers, own, own_wrong = [], 0, set(), {}, Counter(), Counter()
    for name, s, damaged in questions:
        for part in SECTIONS.values():
            (folder / part).write_bytes(s.get(part, b''))
        ours, theirs = ask(testee, folder), ask(reference, folder)
        if only:   # the reference says every table first, then every unit
            theirs = re.split(rb'^unit ', theirs, maxsplit=1, flags=re.M)[0]
        lines += sum(not ln.endswith(OWN) for ln in theirs.splitlines())
        if name in programs:
            answers[name] = ours
        if damaged:
            refusals |= {w.split(b'(')[0] for ln in theirs.splitlines() if not ln.endswith(OWN) for w in ln.split()[-1:] if w[:1].isupper()}
        if pair := compare(ours, theirs, own, own_wrong):
            differ.append(f'{name}: ours {pair[0]!r}, gimli {pair[1]!r}')
    print(f'{len(samples)} samples, the reference program and {len(samples) * DAMAGED} damaged copies: '
          f'{lines} lines of gimli\'s compared, {len(refusals)} kinds of refusal among them')
    print('refusals:', b', '.join(sorted(refusals)).decode())
    if skipped:
        print('not built here:', '; '.join(skipped))
    print(f'{len(differ)} differ from gimli')
    print(f'refused by this library\'s own rule, where gimli reads on, and in no total above: {own.total()} answers, '
          f'{own_wrong.total()} of them not refused so;', ', '.join(f'{n} {kind}' for kind, n in sorted(own.items())))
    wrong = independently(programs, answers, bool(only))
    print(f'{len(wrong)} differ from the dump tools')
    misplaced, strayed = located(locate, programs, samples, answers, folder)
    print(f'{len(misplaced)} differ from llvm-symbolizer')
    if not only:
        def count(bad, total):
            return {'passed': total - bad, 'total': total}
        told = [name for name, *_ in questions if any(d.startswith(name + ':') for d in differ)]
        apart = [name for name in programs if any(d.startswith((name + ',', name + ':')) for d in wrong)]
        Path(result).write_text(json.dumps({
            'suite': 'the DWARF sections of a C sample built every way the compilers here can, of a Rust program, and of damaged copies, read whole and held '
                     'against gimli 0.34.1, which this port follows; the undamaged samples also against GNU readelf, llvm-dwarfdump and llvm-symbolizer',
            **count(len(told), len(questions)), 'date': datetime.datetime.now(datetime.UTC).date().isoformat(),
            **({'port_commit': os.environ['PORT_COMMIT']} if os.environ.get('PORT_COMMIT') else {}),
            'sections': {'gimli, undamaged': count(sum(n in told for n, _, d in questions if not d), len(questions) - len(samples) * DAMAGED),
                         'gimli, damaged copies': count(sum(n in told for n, _, d in questions if d), len(samples) * DAMAGED),
                         'readelf and llvm-dwarfdump': count(len(apart) if apart or not wrong else len(programs), len(programs)),
                         'llvm-symbolizer, the line of every address': count(len(strayed), len(programs)),
                         'refused by this library\'s own rule, no judge asked, not in the total': count(own_wrong.total(), own.total())}}, indent=1) + '\n')
    differ += wrong + misplaced
    if own_wrong.total():
        differ.append(f'refusals of our own rule not made: {dict(+own_wrong)}')
    for d in differ[:20]:
        print('DIFFERS', d[:400])
    if differ or len(refusals) < 8:
        sys.exit(1)


main()
