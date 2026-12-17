#!/usr/bin/env bash
set -euo pipefail

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
checkout="$root/BMW-XDFs"
url=https://github.com/mbalous/BMW-XDFs
revision=8f7830f4c5bb658432321bf0afcb135ea9d3eea8

if [[ ! -e "$checkout" && ! -L "$checkout" ]]; then
    git init --quiet --object-format=sha1 "$checkout"
    git -C "$checkout" remote add origin "$url"
fi

if [[ -L "$checkout" || ! -d "$checkout/.git" || $(git -C "$checkout" config --local --get remote.origin.url) != "$url" ]]; then
    printf 'Expected a BMW-XDFs checkout at %s\n' "$checkout" >&2
    exit 1
fi

changes=$(git -C "$checkout" -c core.autocrlf=false status --porcelain --untracked-files=all)
if [[ -n "$changes" ]]; then
    printf 'Save your local changes in %s before updating the checkout.\n' "$checkout" >&2
    exit 1
fi

if [[ $(git -C "$checkout" rev-parse --verify -q HEAD || true) != "$revision" ]]; then
    git -C "$checkout" fetch --no-tags --depth=1 --filter=blob:none origin "$revision"
fi

# Upstream groups three engines in one directory. These software IDs select S55.
git -C "$checkout" -c core.autocrlf=false sparse-checkout set --no-cone --stdin <<'EOF'
/F series N55 S55 N13/00001A84*
/F series N55 S55 N13/00005BA8*
EOF
git -C "$checkout" -c core.autocrlf=false checkout --detach --no-overwrite-ignore "$revision"
