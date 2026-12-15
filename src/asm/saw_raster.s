| Arena $16 in selector 3 of the compact IPS kit.
        .equ RASTER_INSTALL,0x2f9d66
        .equ SAW_BANK_ORIGIN,0x2f85d6
        .equ FLOOR_ENABLE_PAIRS,0x2f1c2
        .equ FOREGROUND_COPY,0x2f8302
        .equ RESUME_DECODE,0x2f9ec2
        .equ FLOOR_WRITE_RESTORE,0x2f9fba
        .equ FLOOR_SKIP,0x10eaf0

        .section .saw_compressed,"ax"  | fixed P1, $2CED0
saw_resume:
        move.l  10(%sp),%d0
        subi.l  #0xc52c,%d0
        cmpi.l  #0xc57a-0xc52c,%d0
        bcc.s   .Lother
        lea     .Lmap_offset(%pc),%a0
        move.l  %d1,-(%sp)
        move.w  6(%sp),%d1              | D0 saved at IRQ entry
        jsr     RESUME_DECODE
        move.l  (%sp)+,%d1
        addq.l  #1,%d0
        beq.s   .Lother
        subq.l  #1,%d0
saw_write:
        | The native writer can also enter the fallback during blanking.
        cmpi.w  #0xf800,0x3c0006
        bcc.s   .Lskip
        jmp     FLOOR_WRITE_RESTORE
.Lother:
        jmp     saw_native_resume
.Lskip:
        jmp     FLOOR_SKIP
.Lmap_offset:
        .word   .Lmap-.
        | Native compressed column restore kinds from b2code.s.
.Lmap:
        .word   0x1123,0x3333,0x3333,0x3333,0x3344
        .word   0x5553,0x0333,0x3344,0x5530,0x3330

        .section .saw_native,"ax"      | selector 3, $2F86E0
saw_native_resume:
        move.l  10(%sp),%d0
        cmpi.l  #0x10000,%d0
        bcc.w   .Lskip_native
        | The post-upload HUD code sets up its own VRAM address. Its
        | credits writers mask IRQs before they touch VRAM.
        subi.w  #0xe7aa,%d0
        cmpi.w  #0xe9da-0xe7aa,%d0
        bcs.s   .Lfresh_address
        subi.w  #0xf9e0-0xe7aa,%d0
        cmpi.w  #0xfa16-0xf9e0,%d0
        bcs.s   .Lfresh_address
        subi.w  #0xc39a-0xf9e0,%d0
        cmpi.w  #0xc57a-0xc39a,%d0
        bcc.s   .Lsetup
        | At the SCB1 returns, D2 has advanced by A1 to the next column.
        | The clear-tail calls can still use the end of the old column.
        movea.l 10(%sp),%a0
        cmpi.w  #0x4e75,(%a0)
        bne.s   .Lsetup
        cmpi.w  #0xd449,-2(%a0)         | add.w A1,D2 before the RTS
        beq.s   .Lcolumn_end
.Lsetup:
        cmpi.w  #0xc29c-0xc39a,%d0
        beq.s   .Lcolumn_end
        cmpi.w  #0xc2ba-0xc39a,%d0
        beq.s   .Lcolumn_end
        cmpi.w  #0xc2d4-0xc39a,%d0
        beq.s   .Lfresh_address
        cmpi.w  #0xbe6a-0xc39a,%d0
        beq.s   .Lfresh_address
        subi.w  #0xbca0-0xc39a,%d0
        cmpi.w  #0xbcaa-0xbca0,%d0
        bcs.s   .Lsaved_d0
        subi.w  #0xbec0-0xbca0,%d0
        cmpi.w  #0xbee4-0xbec0,%d0
        bcs.s   .Lsaved_d0
        subi.w  #0xbeee-0xbec0,%d0
        cmpi.w  #0xbf2a-0xbeee,%d0
        bcc.s   .Lskip_native
        moveq   #0,%d0
        move.w  14(%sp),%d0            | SCB3 address pushed by the native writer
        bra.s   .Lwrite_native
.Lsaved_d0:
        moveq   #0,%d0
        move.w  2(%sp),%d0             | SCB4 address was set from D0
        bra.s   .Lwrite_native
.Lfresh_address:
        moveq   #-2,%d0
        bra.s   .Lwrite_native
.Lcolumn_end:
        moveq   #1,%d0
        add.w   %d3,%d0
        add.w   %d0,%d0
        add.w   %d2,%d0
        sub.w   %a1,%d0
.Lwrite_native:
        jmp     saw_write
.Lskip_native:
        jmp     FLOOR_SKIP

        .section .saw_bank,"ax"        | selector 3, $2F85D6
saw_floor_install:
        .word   0x6100,RASTER_INSTALL-(SAW_BANK_ORIGIN+2) | bsr.w RASTER_INSTALL
        jmp     FLOOR_ENABLE_PAIRS
saw_foreground_copy:
        | Reserve four NTSC scanlines before active display. Adding $800
        | folds the bottom border and the top border into one comparison.
        move.w  0x3c0006,%d0
        addi.w  #0x0800,%d0
        cmpi.w  #0x8e00,%d0
        bcc.s   .Llate
        jmp     FOREGROUND_COPY
.Llate:
        rts

        .section .saw_install_hook,"ax" | selector 3, $2F8E10
        jsr     saw_floor_install
        nop
        nop

        .section .saw_foreground_hook,"ax" | selector 3, $2F92D0 and $2F9310
        jsr     saw_foreground_copy

        .section .saw_resume_hook,"ax" | selector 3, $2F9FE6
        jmp     saw_resume
