set -e
cd /home/claude/port
# Son : pilote Z80 étendu (ext.asm) + table WH2 -> M1/V4
( cd snd && z80asm -o ext.bin ext.asm && python3 -I build_snd.py )
# 68000 : aiguillage de la file son WH2 vers la file WHP
m68k-linux-gnu-as -m68000 -o snd68.o snd68.s && m68k-linux-gnu-ld -T snd68.ld -o snd68.elf snd68.o && m68k-linux-gnu-objcopy -O binary -j .s snd68.elf snd68.bin
m68k-linux-gnu-as -m68000 -o enter.o enter.s && m68k-linux-gnu-ld -T enter.ld -o enter.elf enter.o && m68k-linux-gnu-objcopy -O binary -j .e enter.elf enter.bin
E=$(m68k-linux-gnu-nm enter.elf | awk '/ ms_enter/{print $1}'); X=$(m68k-linux-gnu-nm enter.elf | awk '/ ms_exit/{print $1}')
m68k-linux-gnu-as -m68000 --defsym MS_ENTER=0x$E --defsym MS_EXIT=0x$X -o stub.o stub.s && m68k-linux-gnu-ld -T stub.ld -o stub.elf stub.o && m68k-linux-gnu-objcopy -O binary -j .c4 stub.elf c4.bin
python3 -I build_ms.py | tail -1
m68k-linux-gnu-as -m68000 --defsym DMPAL=0x2f7800 -o palhelp.o palhelp.s && m68k-linux-gnu-ld -T palhelp.ld -o palhelp.elf palhelp.o && m68k-linux-gnu-objcopy -O binary -j .p1 palhelp.elf p1h.bin && m68k-linux-gnu-objcopy -O binary -j .p2 palhelp.elf p2h.bin
python3 -I dm/build_dm.py
m68k-linux-gnu-as -m68000 $(cat dm/b2syms.txt) -o dmsw.o dmsw.s && m68k-linux-gnu-ld -T dmsw.ld -o dmsw.elf dmsw.o && m68k-linux-gnu-objcopy -O binary -j .sa dmsw.elf dmsw_a.bin && m68k-linux-gnu-objcopy -O binary -j .sb dmsw.elf dmsw_b.bin && m68k-linux-gnu-objcopy -O binary -j .sc dmsw.elf dmsw_c.bin && m68k-linux-gnu-nm dmsw.elf > dmsw.sym
FR=$(awk '/ sw_ini$/{print $1}' dmsw.sym); FR=$(printf '0x%x' $((0x$FR+6)))
m68k-linux-gnu-as -m68000 --defsym FIGHTRET=$FR $(cat dm/b2syms.txt) -o stg.o stg.s && m68k-linux-gnu-ld -T stg.ld -o stg.elf stg.o && m68k-linux-gnu-objcopy -O binary -j .c7 stg.elf c7.bin
python3 -I mkp.py
