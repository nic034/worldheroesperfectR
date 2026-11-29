#!/usr/bin/env bash
# Produit sous MAME les entrées capturées de WHP R à partir des archives originales préparées par prepare_inputs.py :
#   wh2_ms_ram.bin, wh2_ms_pal.bin, wh2_ms_vram.bin  (entrée du MODE SELECT de WH2, tools/mame/w6.lua)
#   c/wh2-c1..c6, c/dm-c9, c/dm-c10, c/title_palette.bin (trame et nouveau titre)
#   music/wh2_trk_1d|28|50|16.txt                     (musique des stages DM de WH2, tools/mame/wh2_music.lua)
# Usage : bash tools/build/prepare_captures.sh DOSSIER_DE_TRAVAIL [mame]
# Les listes logicielles de MAME (wh2, whp) doivent être trouvées : WHPR_HASHPATH=dossier « hash » de MAME si besoin.
# Le dossier doit contenir wh2.zip, whp.zip, neogeo.zip, aes.zip et wh2/057-c*.rom (sortie de prepare_inputs.py).
set -euo pipefail
work=$(cd "${1:?dossier de travail}" && pwd)
mame=${2:-mame}
root=$(cd "$(dirname "$0")/../.." && pwd)
title_png=$(realpath -m -- "${WHPR_TITLE_PNG:-$root/assets/approved_title.png}")
[[ -s "$title_png" ]] || { printf 'Visuel approuvé manquant : %s (WHPR_TITLE_PNG)\n' "$title_png" >&2; exit 1; }
hashpath=${WHPR_HASHPATH:-}
if [[ -z "$hashpath" && -d /usr/share/games/mame/hash ]]; then hashpath=/usr/share/games/mame/hash; fi
hashopt=(); [[ -n "$hashpath" ]] && hashopt=(-hashpath "$hashpath")
mamecmd=("$mame" "${hashopt[@]}" -video none -sound none -nothrottle -noautosave -skip_gameinfo -rompath "$work"
         -autoboot_script "$root/tools/mame/drive.lua")
tmp=$(mktemp -d "$work/.captures.XXXXXX")
trap 'rm -rf -- "$tmp"' EXIT

for f in wh2.zip whp.zip neogeo.zip aes.zip wh2/057-c1.rom; do
    [[ -e "$work/$f" ]] || { printf 'manquant : %s/%s (lancer prepare_inputs.py)\n' "$work" "$f" >&2; exit 1; }
done

printf 'MODE SELECT de WH2…\n'
(cd "$tmp" && WHPR_WORK_DIR="$work" DRIVE_SCRIPT="$root/tools/mame/w6.lua" \
    timeout 600 "${mamecmd[@]}" neogeo wh2 > "$tmp/w6.log" 2>&1) || true
grep -q "SNAP frame" "$tmp/w6.log" || { printf 'capture MODE SELECT absente (voir %s)\n' "$tmp/w6.log" >&2; trap - EXIT; exit 1; }

printf 'Logo de WHP (titre et démo)…\n'
mkdir -p "$tmp/logo"
(cd "$tmp" && OUT="$tmp/logo" DRIVE_SCRIPT="$root/tools/mame/logo_capture.lua" \
    timeout 600 "${mamecmd[@]}" aes -bios unibios40 -cart whp > "$tmp/logo.log" 2>&1) || true
for f in title_idx.png demo_idx.png demo_pal.bin; do
    [[ -s "$tmp/logo/$f" ]] || { printf 'capture du logo absente : %s\n' "$f" >&2; trap - EXIT; exit 1; }
done
python3 "$root/tools/art/logo_inputs.py" "$tmp/logo" "$tmp/art"

printf 'Musique Deathmatch de WH2 (4 pistes de 300 s)…\n'
mkdir -p "$work/music"
for t in 1d 28 50 16; do
    (cd "$tmp" && OUT="$work/music/wh2_trk_$t.txt" TRACK=$t DUR=300 DRIVE_SCRIPT="$root/tools/mame/wh2_music.lua" \
        timeout 900 "${mamecmd[@]}" neogeo wh2 > "$tmp/music_$t.log" 2>&1) || true
    [[ "$(tail -n 1 "$work/music/wh2_trk_$t.txt" 2>/dev/null)" == E ]] || {
        printf 'relevé musical incomplet : piste %s (voir %s)\n' "$t" "$tmp/music_$t.log" >&2; trap - EXIT; exit 1; }
done

printf 'Tuiles C…\n'
mkdir -p "$work/c"
python3 "$root/tools/art/pattern_perfect.py" "$work/wh2/" "$tmp/art/logo_iso.png" "$work/c/"
python3 "$root/tools/art/full_title.py" "$title_png" "$work/c/"
printf 'Captures prêtes dans %s\n' "$work"
