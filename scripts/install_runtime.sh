#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
dest="${1:-$root/.runtime}"
tag=avm-dev-11451d4a83c8-sdk-072352bac1c6
expected=64075ed80d74058a663defe008e5786c05bca86a2d32b19f18cb6a29c0ae8efa
if [[ "$(uname -s)" != Linux || "$(uname -m)" != x86_64 ]]; then
  echo 'AVM SDK 0.6.8 bundle requires Linux x86_64.' >&2
  exit 2
fi
mkdir -p "$dest"
dest="$(cd "$dest" && pwd)"
tmp="$(mktemp -d "$dest/.sdk068.XXXXXX")"
trap 'rm -rf -- "$tmp"' EXIT
curl -fLsS --retry 2 --max-time 180 \
  "https://github.com/gosh-sh/avm-sdk/releases/download/$tag/avm-sdk-linux-x86_64.tar.gz" \
  -o "$tmp/avm-sdk-linux-x86_64.tar.gz"
printf '%s  %s\n' "$expected" "$tmp/avm-sdk-linux-x86_64.tar.gz" | sha256sum -c -
tar --no-same-owner -xzf "$tmp/avm-sdk-linux-x86_64.tar.gz" -C "$tmp"
test -x "$tmp/avm-sdk-linux-x86_64/bin/avm-contract-build"
test -x "$tmp/avm-sdk-linux-x86_64/bin/avm-local-stand"
if [[ -e "$dest/avm-sdk-linux-x86_64" || -L "$dest/avm-sdk-linux-x86_64" ]]; then
  echo 'Choose a clean destination; existing SDK was not overwritten.' >&2
  exit 2
fi
mv -T -- "$tmp/avm-sdk-linux-x86_64" "$dest/avm-sdk-linux-x86_64"
echo "Verified AVM SDK 0.6.8: $dest/avm-sdk-linux-x86_64"
