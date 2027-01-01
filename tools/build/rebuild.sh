#!/usr/bin/env bash
set -euo pipefail

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)
build="$root/tools/build"
asm="$root/src/asm"

if [[ ${1:-} == --help || ${1:-} == -h ]]; then
    printf 'Usage : bash %s [--check] [dossier_de_travail] [dossier_de_sortie]\n' "${BASH_SOURCE[0]}"
    exit 0
fi

check_only=false
if [[ ${1:-} == --check ]]; then
    check_only=true
    shift
fi
if (( $# > 2 )); then
    printf 'Arguments inattendus. Voir --help.\n' >&2
    exit 2
fi

export WHPR_WORK_DIR
WHPR_WORK_DIR=$(realpath -m -- "${1:-$root/work}")
output=$(realpath -m -- "${2:-$root/build}")
export PYTHONPATH="$root/tools/analyse:$build/dm${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONDONTWRITEBYTECODE=1
export PYTHONOPTIMIZE=0

python3 "$build/check_build.py" inputs "$root/hash/neogeo.xml" "$WHPR_WORK_DIR"
if "$check_only"; then
    exit 0
fi

mkdir -p -- "$output"
scratch=$(mktemp -d -- "$output/.whpr.XXXXXXXX")
trap 'rm -rf -- "$scratch"' EXIT
cd -- "$scratch"
export WHPR_BUILD_DIR="$scratch"
mkdir dm c

assemble() {
    local name=$1
    shift
    m68k-linux-gnu-as -m68000 -I "$scratch" "$@" -o "$name.o" "$asm/$name.s"
    m68k-linux-gnu-ld -T "$asm/$name.ld" -o "$name.elf" "$name.o"
}

section() {
    m68k-linux-gnu-objcopy -O binary -j "$2" "$1.elf" "$3"
}

z80asm -I "$root/src/z80" -o ext.bin "$root/src/z80/ext.asm"
z80asm -I "$root/src/z80" -o rp.bin "$root/src/z80/rp.asm"
python3 "$build/build_snd.py"
python3 "$root/tools/analyse/mkimg.py" --whp-zip
python3 "$build/gen_env.py"

assemble snd68
section snd68 .s snd68.bin
section snd68 .ms_cursor mode_cursor.bin
assemble enter -I "$WHPR_WORK_DIR"
section enter .e enter.bin
# 0x231000-0x23FFFF réservés au contexte, puis commence le code relogé.
context_size=$(wc -c < enter.bin)
if (( context_size > 0xf000 )); then
    printf 'Contexte MODE SELECT trop grand pour la banque 1 (0xf000 octets disponibles).\n' >&2
    exit 1
fi
m68k-linux-gnu-nm enter.elf > enter.sym
ms_run=$(awk '$3 == "ms_run" {print "0x" $1; found = 1} END {if (!found) exit 1}' enter.sym)
assemble title -I "$WHPR_WORK_DIR/c"
section title .c5 c5.bin
section title .c6 c6.bin
section title .logo title_logo.bin
assemble tiles
section tiles .t tiles.bin
python3 "$build/build_ms.py"

assemble palhelp --defsym DMPAL=0x2f7800
section palhelp .p1 p1h.bin
section palhelp .p2 p2h.bin
m68k-linux-gnu-nm palhelp.elf > palhelp.sym
assemble dmsw
for part in a b c d; do
    section dmsw ".s$part" "dmsw_$part.bin"
done
m68k-linux-gnu-nm dmsw.elf > dmsw.sym
python3 "$build/dm/build_dm.py"

read -r -a symbols < dm/b2syms.txt
assemble stub --defsym "MS_RUN=$ms_run" "${symbols[@]}"
section stub .c4 c4.bin
assemble stg --defsym FIGHTRET=0x10028 "${symbols[@]}"
section stg .c7 c7.bin
# Check the independently reviewed fixed helper encoding at image generation.
m68k-linux-gnu-as -m68000 -o dm_cpu_recovery.o "$asm/dm_cpu_recovery.s"
m68k-linux-gnu-objcopy -O binary -j .text dm_cpu_recovery.o dm_cpu_recovery.bin
python3 "$build/mkp.py"
python3 "$build/check_build.py" archive "$root/hash/neogeo.xml" whpdm.zip
# Le banc graphique doit reconnaître l'écriture du sol déplacée en ROM.
# L'empreinte lie la carte de symboles au ZIP exact, même après une reconstruction.
python3 - <<'PYMAP'
import hashlib
import json
from pathlib import Path
symbols = dict(token.split("=", 1) for token in Path("dm/b2syms.txt").read_text().split()
               if "=" in token)
pc = int(symbols["B2_RSLOW_WRITE"], 0)
assert 0x2f8800 <= pc < 0x2fa000 and pc % 2 == 0
Path("whpdm-raster.json").write_text(json.dumps({
    "sha256": hashlib.sha256(Path("whpdm.zip").read_bytes()).hexdigest(),
    "B2_RSLOW_WRITE": pc,
}, indent=2) + "\n")
PYMAP
mv -fT -- whpdm-raster.json "$output/whpdm-raster.json"
mv -fT -- whpdm.zip "$output/whpdm.zip"
printf 'Construit : %s\n' "$output/whpdm.zip"
