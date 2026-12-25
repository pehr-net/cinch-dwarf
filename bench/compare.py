#!/usr/bin/env python3
"""Run compare.cinch's executable, report each library's median per case, and write the record.

The program times cinch-dwarf, gimli and pyelftools in its own process, each around
one call per case and round (compare.cinch). This launches it 10 times, the method's independent unit
(cinch-ports portbench/README.md, "Integrity"), drops each launch's first round as warm-up, and prints
every library's median time per case and its ratio to cinch-dwarf's. The libraries must give the same
answer, or the run fails. cinch-semver's bench/compare.py, adapted.

With --record, it also writes the run's record (cinch-ports' portbench/README.md): the context and
every measured round of every library. bench/record.py is a copy of cinch-ports' portbench/record.py;
its portbench/render.py makes the report and the README's speed section from the record.

Usage: compare.py COMPARE_EXE SITE FOLDER [--launches N] [--rounds N] [--record PATH --machine NAME [--host NAME]
                                    --compiler-tree DIR [--patches DIR] [--port-commit C] --opt N --lto KIND]
"""

import argparse
import os
import statistics
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))  # python3 -I leaves the script's own directory off the path
import record  # noqa: E402 - bench/record.py, beside this file

OURS = "cinch-dwarf"
WARMUP = 1
# Separate launches of the program are the method's independent unit (cinch-ports
# portbench/README.md, "Integrity").
LAUNCHES = 10
# Every library checks each read against the section's end, and refuses data that is not DWARF.
# What else each checks is in bench/checks.json, which record.py copies into the record.
INPUTS = {case: {name: "verified" for name in (OURS, "gimli", "pyelftools")} for case in ("lines", "entries")}
INPUTS["attributes"] = {name: "verified" for name in (OURS, "gimli")}  # pyelftools has no call for it


def implementations():
    crates = HERE.parent / "routes" / "crates"
    # pyelftools is run from its source at upstream.json's pin, so no installed distribution says its version.
    pins = record.upstreams(HERE.parent / "upstream.json")
    return {
        OURS: {"role": "cinch", "package": OURS, "version": None, "build": {"opt_level": 2, "lto": "thin"}},
        "gimli": {"role": "rust", "package": "gimli", "version": record.crate_version(crates / "Cargo.lock", "gimli"),
                  "build": record.cargo_profile(crates / "Cargo.toml"),
                  "via": "cinch-bindings' crates route, one call a case: the loops are Rust (competitors/src/lib.rs)"},
        "pyelftools": {"role": "python", "package": "pyelftools", "version": pins["pyelftools"]["tag"].removeprefix("v"),
                       "via": "cinch-bindings' pypi route, one call a case: the loops are Python (bench/pyreader.py)"},
    }


def launch(exe, folder, env, rounds, n):
    """The measured samples of one launch of the program, numbered `n`, each named as
    portbench's record.py takes them, and the answers each case gave."""
    env = {**env, **({"PORTBENCH_ROUNDS": str(rounds)} if rounds else {})}
    out = subprocess.run([exe, folder], capture_output=True, text=True, check=False, env=env)
    if out.returncode:
        sys.exit(f"{exe} exited {out.returncode}: {out.stderr.strip()[-400:]}\n{out.stdout[-400:]}")
    answers, counts, samples = {}, {}, []
    for line in out.stdout.splitlines():
        case, name, ns, thread, process, cpu0, cpu1, answer = line.split()
        answers.setdefault(case, set()).add(int(answer))
        rnd = counts.get((case, name), 0) - WARMUP
        counts[(case, name)] = rnd + WARMUP + 1
        if rnd >= 0:  # each launch's first round warms up
            samples.append({"case": case, "implementation": name, "round": rnd, "ns": int(ns),
                            "answer": int(answer), "cpu_time": int(thread), "process_cpu_time": int(process),
                            "cpus": (int(cpu0), int(cpu1)), "launch": n})
    wrong = {c: a for c, a in answers.items() if len(a) != 1}
    if wrong:
        sys.exit(f"the libraries disagree: {wrong}\n{out.stdout}")
    return samples, answers


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("exe")
    ap.add_argument("site", help="the directories Python imports from, a colon between")
    ap.add_argument("folder", help="the sections bench/input.py wrote")
    ap.add_argument("--input", help="what they are, as it printed")
    ap.add_argument("--record", type=Path, help="write the run's record here")
    ap.add_argument("--machine", help="the VM's name")
    ap.add_argument("--host", help="the physical machine the VM runs on, which the VM cannot see")
    ap.add_argument("--launches", type=int, default=LAUNCHES, help=f"times the program is launched (default {LAUNCHES})")
    ap.add_argument("--rounds", type=int, help="rounds per launch, the warm-up included (default: compare.cinch's 21)")
    ap.add_argument("--compiler-tree", help="the Stage 3 tree compare.cinch was built with")
    ap.add_argument("--patches", help="the directory of patches that tree was built with")
    ap.add_argument("--port-commit", help="the port's commit, as the workstation read it")
    ap.add_argument("--opt", type=int, default=2)
    ap.add_argument("--lto", default="thin")
    args = ap.parse_args()
    if args.record:
        ctx = record.context(
            OURS, args.machine, args.exe, record.compiler(args.compiler_tree, args.patches),
            {"opt": args.opt, "lto": args.lto, "driver": "cinch-project"}, implementations(), WARMUP,
            "portbench's clocks (clocks.rs) around one call: CLOCK_MONOTONIC as real_time, the calling "
            "thread's CPU time as cpu_time, the process's as process_cpu_time",
            port_commit=args.port_commit, host=args.host,
            upstreams=record.upstreams(HERE.parent / "upstream.json"),
            notes=f"Input: {args.input}, from a Rust program (conformance/reference). lines: every row, its line number "
                  "summed. entries: every entry with all its attributes. pyelftools does more in both: it goes from a unit "
                  "to its table, keeps what it reads, and reads the text an attribute refers to.")
    env = dict(os.environ, PYTHONPATH=args.site)  # for the route's embedded CPython
    samples, answers = [], {}
    for n in range(args.launches):
        got, ans = launch(args.exe, args.folder, env, args.rounds, n)
        samples += got
        for c, a in ans.items():
            answers.setdefault(c, set()).update(a)
    wrong = {c: a for c, a in answers.items() if len(a) != 1}
    if wrong:
        sys.exit(f"the launches disagree: {wrong}")
    print(f"{'case':16} {'library':15} {'median ms':>10} {'x ' + OURS:>17}  answer")
    for case in answers:
        names = dict.fromkeys(s["implementation"] for s in samples if s["case"] == case)
        medians = {n: statistics.median(s["ns"] / 1e6 for s in samples
                                        if s["case"] == case and s["implementation"] == n) for n in names}
        for name, ms in medians.items():
            print(f"{case:16} {name:15} {ms:10.2f} {ms / medians[OURS]:17.2f}  {next(iter(answers[case]))}", flush=True)
    if args.record:
        rounds = 1 + max(s["round"] for s in samples)
        record.write(args.record, ctx, samples, rounds, INPUTS)
        print(f"record: {args.record}", flush=True)


if __name__ == "__main__":
    main()
