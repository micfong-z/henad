#!/bin/sh
# Trunk's post_build hook, declared in Trunk.toml. Writes the size of the staged wasm file into the page's call to
# Trunk's initializer, which passes it to assets/loader.mjs as the total of the loading bar.
#
# Trunk measures the file before wasm-opt runs, and a release build ships a smaller file. Left alone, the bar stops
# short of 100% and then jumps. The hook fails the build when the page does not hold exactly one such call, for
# instance after a Trunk upgrade that changes the call's form.
set -eu

page="$TRUNK_STAGING_DIR/index.html"
call_pattern="__trunkInitializer\(init, *'[^']*', *[0-9]+"

calls="$(grep -oE "$call_pattern" "$page" || true)"
count="$(printf '%s\n' "$calls" | grep -c . || true)"
if [ "$count" -ne 1 ]; then
    echo "web_wasm_size.sh: $page holds $count calls to __trunkInitializer, expected 1" >&2
    exit 1
fi

wasm_path="$(printf '%s\n' "$calls" | sed -E "s/^[^']*'([^']*)'.*/\1/")"
wasm_file="$TRUNK_STAGING_DIR/${wasm_path##*/}"
wasm_size="$(wc -c < "$wasm_file" | tr -d ' ')"

sed -E "s/(__trunkInitializer\(init, *'[^']*', *)[0-9]+/\1$wasm_size/" "$page" > "$page.tmp"
mv "$page.tmp" "$page"
echo "web_wasm_size.sh: ${wasm_path##*/} is $wasm_size bytes"
