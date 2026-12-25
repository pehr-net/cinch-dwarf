# Ask this library, built by Stage 3, and gimli what the same sections hold, and compare, then judge
# the samples by GNU readelf, llvm-dwarfdump and llvm-symbolizer (conformance/judge.py); the verdict is printed and
# brought back (port.json, steps "conformance" and "conformance-lines"). Arguments: `lines` for the
# line tables alone, and the optimisation level (2).
set -eo pipefail
at="$PORT_CACHE/conformance"; mkdir -p "$at"
testee=testee verdict=verdict.txt only=()
if [ "${1:-}" = lines ]; then testee=testee-lines verdict=verdict-lines.txt only=(lines); shift; fi
for entry in $testee testee-locate; do
  CINCH_SHARED_CACHE="$CINCH_STAGE3_CACHE" "$CINCH_PROJECT" --stage "$CINCH_STAGE3" --root . \
    --out "$PORT_CACHE/programs" --opt "${1:-2}" $entry.cinch 2>&1 | tail -3
done
CARGO_PROFILE_RELEASE_DEBUG=2 CARGO_TARGET_DIR="$at/target" cargo build --release --locked --offline --quiet \
  --manifest-path conformance/reference/Cargo.toml
PYTHONDONTWRITEBYTECODE=1 python3 conformance/judge.py "$PORT_CACHE/programs/$testee" "$PORT_CACHE/programs/testee-locate" \
  "$at/target/release/reference" "$at/work" "$PORT_OUT/result.json" "${only[@]}" | tee "$PORT_OUT/$verdict"
