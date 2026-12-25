# The upstreams conformance judges by and compare.cinch is timed beside, each at upstream.json's commit;
# runs none of them (port.json, step "fetch", in the fetch sandbox).
set -e
python3 -I -c '
import json
for k, u in json.load(open("upstream.json"))["upstreams"].items():
    print(k, u["repo"], u["commit"])' | while read -r name repo commit; do
  dir="$PORT_SRC/$name"
  if [ "$(git -C "$dir" rev-parse HEAD 2>/dev/null)" != "$commit" ]; then
    rm -rf "$dir"; git init -q "$dir"
    git -C "$dir" fetch -q --depth 1 "$repo" "$commit"
    git -C "$dir" -c advice.detachedHead=false checkout -q FETCH_HEAD
  fi
  git -C "$dir" log -1 --format="$name %H %cs"
done
for manifest in conformance/reference routes/crates; do cargo fetch --locked --quiet --manifest-path $manifest/Cargo.toml 2>&1; done
