#!/bin/bash
# Preview GN settings by default. Build only in a new, dedicated directory.
set -eu
revision=ee5e2fa6b9f1e76853dbb0e88f866bbbca58ee78
export GN_DEFINES='is_official_build=true angle_enable_wgpu=true symbol_level=0'
export GN_OUT_CONFIGS=Release_GN_arm64

if [[ $# == 2 && $1 == --build && $2 == /* && $2 != *[[:space:]]* ]]; then
    [[ $(uname -sm) == "Darwin arm64" ]] || { echo "Requires macOS arm64" >&2; exit 1; }
    mkdir "$2"
    work=$2
elif [[ $# == 0 ]]; then
    work=$(mktemp -d)
    trap 'rm -rf "$work"' EXIT
else
    echo "Usage: $0 [--build /absolute/new-directory]" >&2
    exit 2
fi
cd "$work"
fetch_tool() {
    curl -fsSL --retry 2 "https://raw.githubusercontent.com/chromiumembedded/cef/$revision/tools/$1" -o "${1##*/}"
    printf '%s  %s\n' "$2" "${1##*/}" | shasum -a 256 -c -
}
fetch_tool gn_args.py ab94e3b3c214198b396c8b4858b5d5e9cb42be956bbc294d651dd86eac44df6e
fetch_tool automate/automate-git.py 94d3ddd1e0d35482132f45dc101a593c9371b6eb2d8ff4af6cfe2734d2e48c6a
python3 gn_args.py mac > preview.txt
for setting in 'out/Release_GN_arm64:' 'angle_enable_wgpu=true' 'is_debug=false' 'target_cpu="arm64"'; do
    grep -Fx "$setting" preview.txt
done
[[ $# == 2 ]] || exit 0

# The pinned CEF compatibility file selects Chromium 156.0.8078.149.
python3 automate-git.py --download-dir="$PWD" --branch=8078 --checkout="$revision" \
    --arm64-build --no-debug-build --no-chromium-history --force-build \
    --no-distrib-symbols --no-distrib-docs --no-distrib-archive
grep -Fx 'angle_enable_wgpu=true' chromium/src/out/Release_GN_arm64/args.gn
