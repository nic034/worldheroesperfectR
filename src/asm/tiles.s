| Trampolines : tuiles WH2 placées à +0x2000000 dans la C-ROM => bit 18 du n° de tuile (attr bit 6)
        .section .t,"ax"
t_d6a2:  move.w %d6,(%a2)
         swap %d6
         ori.w #0x40,%d6
         move.w %d6,(%a2)
         swap %d6
         rts
t_d7a2:  move.w %d7,(%a2)
         swap %d7
         ori.w #0x40,%d7
         move.w %d7,(%a2)
         rts
t_d1a0:  move.w %d1,(%a0)
         swap %d1
         ori.w #0x40,%d1
         move.w %d1,(%a0)
         swap %d1
         rts
t_d1a0n: move.w %d1,(%a0)
         swap %d1
         ori.w #0x40,%d1
         move.w %d1,(%a0)
         rts
