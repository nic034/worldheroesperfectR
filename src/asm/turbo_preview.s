        .equ SPEED,0x105f80
        .equ MARKER,0xa5
        .equ P1_PORT,0x300000
        .equ P2_PORT,0x340000
        .text
        .global turbo_select,turbo_move,turbo_reset,turbo_native_step,turbo_scaled_step

| Candidate only: hold D as MODE SELECT closes to choose faster ground movement.
| MS_RUN is called with bank 1 mapped by the original selector.
turbo_select:
        jsr     MS_RUN
        clr.b   SPEED
        btst    #0,0x10b408
        beq.s   p2
        btst    #7,P1_PORT
        bne.s   p2
        bra.s   chosen
p2:     btst    #1,0x10b408
        beq.s   done
        btst    #7,P2_PORT
        bne.s   done
chosen: move.b  #MARKER,SPEED
done:   rts

turbo_reset:
        clr.b   SPEED
        jmp     0x91e0

| Continue through the original velocity update after writing X.
| A5 identifies the moving object; other sprites keep the native displacement.
turbo_move:
        cmpi.b  #MARKER,SPEED
        bne.s   .Lnormal
        cmpi.b  #2,0x10b004
        bne.s   .Lnormal
        tst.b   0x10c120
        bne.s   .Lnormal
        cmpa.l  #0x100000,%a5
        beq.s   player
        cmpa.l  #0x100100,%a5
        bne.s   .Lnormal
player:
        tst.b   0x105f00
        beq.s   pose
        cmpi.b  #0x15,0x10b005
        beq.s   .Lnormal
pose:
        move.l  %d1,-(%sp)
        move.w  0x60da(%a5),%d1
        sub.w   0x64(%a5),%d1
        subi.w  #9,%d1
        cmpi.w  #1,%d1
        bhi.s   restore_native
        move.w  %d0,%d1
        bpl.s   positive
        neg.w   %d1
        lsr.w   #3,%d1
        neg.w   %d1
        bra.s   extra
positive:
        lsr.w   #3,%d1
extra:  add.w   %d0,%d1
turbo_scaled_step:
        add.w   %d1,2(%a5)
        move.l  (%sp)+,%d1
        bra.s   velocity_update
restore_native:
        move.l  (%sp)+,%d1
.Lnormal:
turbo_native_step:
        add.w   %d0,2(%a5)
velocity_update:
        add.w   0x12(%a5),%d0
        jmp     0x9c60
