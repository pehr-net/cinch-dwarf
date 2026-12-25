# Any entry file of the tree, built by Stage 3 at --opt 2 and run. The entry is the first argument
# (port.json, step "entry").
set -eo pipefail
CINCH_SHARED_CACHE="$CINCH_STAGE3_CACHE" "$CINCH_PROJECT" --stage "$CINCH_STAGE3" --root . \
  --out "$PORT_CACHE/programs" --opt 2 "$1" --run 2>&1 | tail -60
