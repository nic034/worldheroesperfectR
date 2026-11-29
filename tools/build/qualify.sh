#!/usr/bin/env bash
# Qualification depuis un dossier work préparé. Ne réutilise jamais un ancien ZIP ou verdict.
set -euo pipefail
if [[ $# -lt 2 || $# -gt 3 || ${1:-} == --help ]]; then
    echo 'Usage: bash tools/build/qualify.sh WORK NOUVEAU_DOSSIER_SORTIE [mame]'
    exit 2
fi
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd -P)
work=$(cd "$1" && pwd -P)
out=$(realpath -m -- "$2")
mame=${3:-mame}
mkdir -- "$out"
mkdir -- "$out/logs"
printf 'INCOMPLETE\n' > "$out/STATUS"
stage=preflight
trap 'rc=$?; if (( rc != 0 )); then printf "FAILED: %s (exit %s)\n" "$stage" "$rc" > "$out/STATUS"; fi' EXIT
command -v "$mame" >/dev/null
"$mame" -version | tee "$out/logs/mame-version.txt"
git -C "$root" rev-parse HEAD > "$out/SOURCE_COMMIT" 2>/dev/null || printf 'unknown\n' > "$out/SOURCE_COMMIT"
bash "$root/tools/build/rebuild.sh" --check "$work" 2>&1 | tee "$out/logs/preflight.log"
stage=build
bash "$root/tools/build/rebuild.sh" "$work" "$out/candidate" 2>&1 | tee "$out/logs/build.log"
stage=mame
python3 "$root/tools/mame/test_modes.py" --all --mame "$mame" \
    --rompath "$out/candidate;$work" --output "$out/logs/mame-tests" \
    --timeout "${WHPR_TIMEOUT:-120}" 2>&1 | tee "$out/logs/mame-summary.log"
stage=manifest
python3 "$root/tools/build/mkips.py" xml "$out/candidate/whpdm.zip" "$out/candidate/neogeo.xml"
(cd "$out/candidate" && sha256sum whpdm.zip whpdm-raster.json neogeo.xml > SHA256SUMS)
printf 'PASS: build and 38 automated MAME scenarios; visual and physical checks excluded\n' > "$out/STATUS"
cat "$out/STATUS"
