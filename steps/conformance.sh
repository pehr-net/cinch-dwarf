# Ask this library, built by Stage 3, and gimli what the same sections hold, and compare
# (conformance/judge.py); the verdict is printed and brought back (port.json, step "conformance").
# Argument: the optimisation level (2).
set -eo pipefail
at="$PORT_CACHE/conformance"; mkdir -p "$at"
CINCH_SHARED_CACHE="$CINCH_STAGE3_CACHE" "$CINCH_PROJECT" --stage "$CINCH_STAGE3" --root . \
  --out "$PORT_CACHE/programs" --opt "${1:-2}" testee.cinch 2>&1 | tail -3
CARGO_PROFILE_RELEASE_DEBUG=2 CARGO_TARGET_DIR="$at/target" cargo build --release --locked --offline --quiet \
  --manifest-path conformance/reference/Cargo.toml
PYTHONDONTWRITEBYTECODE=1 python3 conformance/judge.py "$PORT_CACHE/programs/testee" \
  "$at/target/release/reference" "$at/work" | tee "$PORT_OUT/verdict.txt"
