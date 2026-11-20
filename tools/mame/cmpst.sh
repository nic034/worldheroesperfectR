#!/bin/bash
# $1 = stage WH2 (hex sans 0x), $2 = stage WHP
export PATH=$PATH:/usr/games; cd /home/claude
GAME=whp S=$2 T=2600 TAG=whp$1 DRIVE_SCRIPT=scripts/stg.lua timeout -s KILL 300 mame aes -bios unibios40 -cart whpdm -hashpath /home/claude/hash -rompath /home/claude/roms_aes -video none -sound none -nothrottle -autoboot_script scripts/drive.lua 2>&1 | grep "^f" > work/st_whp$1.txt &
GAME=wh2 S=0 T=2050 TAG=wh2$1 DRIVE_SCRIPT=scripts/stg.lua timeout -s KILL 300 mame neogeo wh2 -rompath /tmp/w2s$1 -video none -sound none -nothrottle -autoboot_script scripts/drive.lua 2>&1 | grep "^f" > work/st_wh2$1.txt &
wait
python3 - $1 <<'PY'
import sys
from PIL import Image
s=sys.argv[1]
ims=[Image.open(f'/home/claude/snap/st_whp{s}_{i}.png') for i in range(6)]+[Image.open(f'/home/claude/snap/st_wh2{s}_{i}.png') for i in range(6)]
w,h=ims[0].size
G=Image.new('RGB',(w*6,h*2))
for i,im in enumerate(ims): G.paste(im,((i%6)*w,(i//6)*h))
G.resize((w*3,h),Image.LANCZOS).save(f'/tmp/cmp_{s}.png')
PY
echo "WHP:"; grep -c "" work/st_whp$1.txt; grep "6050 09" work/st_whp$1.txt | head -4
echo "WH2:"; grep "6050 04" work/st_wh2$1.txt | head -4
