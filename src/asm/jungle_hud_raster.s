| Jungle-only native RAM raster classification threshold.
| Preserve all original IRQ instructions, and reset on every arena install.
        .text
        .global jungle_install_midpoint
jungle_install_midpoint:
        jsr     0x2f9d66
        cmpi.b  #0x18,0x3005(%a6)
        bne.s   .Ldone
        move.w  %sr,-(%sp)
        ori.w   #0x0700,%sr
        move.w  #0x0301,0x0532(%a6)
        move.l  #0x2f1a0,0x6a8e(%a6)
        move.w  #0x4ef9,0x6a8c(%a6)
        move.l  #0x2f1fa,0x6b0c(%a6)
        move.l  #0x2f2b0,0x6abc(%a6)
        move.w  #0x4ef9,0x6aba(%a6)
        | cmpi.l #$EAC6,D0 at $10EB18: replace low immediate word only.
        move.w  #0xe9cc,0x6b1c(%a6)
        move.w  (%sp)+,%sr
.Ldone:
        jmp     0x2fa864
