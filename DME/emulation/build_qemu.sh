#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 1 ]]; then
    echo "Usage: bash $0 WORK_DIRECTORY" >&2
    exit 2
fi

board_dir=$(cd -- "$(dirname -- "$0")" && pwd)
mkdir -p -- "$1"
work_dir=$(cd -- "$1" && pwd)
exec 9>"$work_dir/.build.lock"
flock 9

version=10.2.2
sha256=784b296ff29c1417aa72323abcb2d2ea9ab9771724f577dcd785c3b04f21e176
archive="qemu-$version.tar.xz"
source_dir="$work_dir/qemu-$version"
build_dir="$work_dir/build"

cd -- "$work_dir"
if [[ ! -f $archive ]]; then
    curl --fail --location --retry 2 --output "$archive.partial" \
        "https://download.qemu.org/$archive"
    mv -- "$archive.partial" "$archive"
fi
sha256sum --check <<< "$sha256  $archive"
if [[ ! -d $source_dir ]]; then
    staging=$(mktemp -d -- "$work_dir/extract.XXXXXX")
    tar -xJf "$archive" -C "$staging"
    mv -- "$staging/qemu-$version" "$source_dir"
    rmdir -- "$staging"
fi

irq_patch="$board_dir/tricore-irq.patch"
patch_args=(--directory="$source_dir" --strip=1 --batch --forward)
if patch "${patch_args[@]}" --dry-run < "$irq_patch" > /dev/null; then
    patch "${patch_args[@]}" < "$irq_patch"
elif ! patch "${patch_args[@]}" --reverse --dry-run < "$irq_patch" > /dev/null; then
    echo "Cannot apply $irq_patch to $source_dir" >&2
    exit 1
fi

meson_file="$source_dir/hw/tricore/meson.build"
for file in mevd17_2g.c mevd17_pcp.c mevd17_pcp.h; do
    if ! cmp -s "$board_dir/$file" "$source_dir/hw/tricore/$file"; then
        cp -- "$board_dir/$file" "$source_dir/hw/tricore/$file"
    fi
done
for file in mevd17_2g.c mevd17_pcp.c; do
    meson_entry="tricore_ss.add(files('$file'))"
    if ! grep -Fxq "$meson_entry" "$meson_file"; then
        sed -i "/^hw_arch/i $meson_entry" "$meson_file"
    fi
done

mkdir -p -- "$build_dir"
cd -- "$build_dir"
if [[ ! -f build.ninja ]]; then
    "$source_dir/configure" --target-list=tricore-softmmu \
        --without-default-features --disable-fdt
fi
ninja -j "${JOBS:-4}" qemu-system-tricore
printf '%s\n' "$build_dir/qemu-system-tricore"
