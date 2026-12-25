# The comparison (README, "Speed"): compare.cinch built by Stage 3 at --opt 2 with its crates and pypi
# imports bridged from routes/crates (cinch-bindings' project/README.md, "Calling Rust and Python"),
# pyelftools from the fetched source, run on sections of the program conformance/reference builds
# (bench/input.py) under bench/compare.py, which writes the run's record to PORT_OUT for the driver to
# bring back into bench/results/ (port.json, step "compare"). Arguments go to compare.py:
# `--launches N` and `--rounds N` make a shorter trial.
set -eo pipefail
export PYTHONDONTWRITEBYTECODE=1
at="$PORT_CACHE/conformance"; mkdir -p "$at"
CARGO_PROFILE_RELEASE_DEBUG=2 CARGO_TARGET_DIR="$at/target" cargo build --release --locked --offline --quiet \
  --manifest-path conformance/reference/Cargo.toml
input=$(PYTHONPATH="$PORT_SRC/pyelftools" python3 bench/input.py "$at/target/release/reference" "$PORT_CACHE/compare")
echo "$input"
out="$PORT_CACHE/programs"
CINCH_SHARED_CACHE="$CINCH_STAGE3_CACHE" "$CINCH_PROJECT" --stage "$CINCH_STAGE3" --root . \
  --out "$out" --opt 2 --route imports --crates routes/crates compare.cinch 2>&1 | tail -20
python3 -I bench/compare.py "$out/compare" "$PORT_SRC/pyelftools:$PWD/bench" "$PORT_CACHE/compare" --input "$input" --record "$PORT_OUT/record.json" \
  --machine "$PORT_MACHINE" ${PORT_HOST:+--host "$PORT_HOST"} --compiler-tree "$CINCH_STAGE3_TREE" --patches "$CINCH_PATCHES" \
  --port-commit "$PORT_COMMIT" --opt 2 --lto thin "$@"
