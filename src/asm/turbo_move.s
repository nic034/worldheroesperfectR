        .equ SPEED,0x105f80-0x108000
        .equ MARKER,0xa5
        .text
        .global turbo_move,turbo_standard_step,turbo_native_step,turbo_scaled_step
        .equ turbo_native_step,0x9c58

| Hook the animation interpreter's movement call at $16088. The common
| physics entry stays available to traps, effects and other callers.
turbo_move:
        cmpi.b  #MARKER,SPEED(%a6)
        beq.s   .Lcheck
        | Inline $9c46 and the tail at $1608e. JMP, CMPI and the untaken
        | branch take the same 36 cycles as the original JSR and inner RTS.
.Lstandard:
        move.w  0x0c(%a5),%d0
        add.w   %d0,(%a5)
        add.w   0x10(%a5),%d0
        move.w  %d0,0x0c(%a5)
        move.w  0x0e(%a5),%d0
turbo_standard_step:
        add.w   %d0,2(%a5)
        add.w   0x12(%a5),%d0
        move.w  %d0,0x0e(%a5)
.Lfinish:
        move.w  0x10(%a5),%d0
        asr.w   #1,%d0
        add.w   %d0,(%a5)
        rts
.Lcheck:
        cmpi.b  #2,0x3004(%a6)
        bne.s   .Lstandard
        tst.b   0x4120(%a6)
        bne.s   .Lstandard
        cmpa.l  #0x100000,%a5
        beq.s   .Lplayer
        cmpa.l  #0x100100,%a5
        bne.s   .Lstandard
.Lplayer:
        | Death Match's water arena controls horizontal glide separately.
        cmpi.b  #0x15,0x3005(%a6)
        beq.s   .Lstandard
        move.l  %d1,-(%sp)
        move.w  0x60da(%a5),%d1
        sub.w   0x64(%a5),%d1
        subi.w  #9,%d1
        cmpi.w  #4,%d1
        bhi.s   .Lrestore_native
        cmpi.w  #2,%d1
        beq.s   .Lrestore_native

        | Reproduce the native Y update, then scale only the X displacement
        | of walk ($09/$0A) and dash ($0C/$0D). Preserve the velocity used by
        | the original acceleration update and the next animation frame.
        move.w  0x0c(%a5),%d0
        add.w   %d0,(%a5)
        add.w   0x10(%a5),%d0
        move.w  %d0,0x0c(%a5)
        move.w  0x0e(%a5),%d0
        move.w  %d0,%d1
        bpl.s   .Lpositive
        neg.w   %d1
        lsr.w   #3,%d1
        neg.w   %d1
        bra.s   .Lextra
.Lpositive:
        lsr.w   #3,%d1
.Lextra:
        add.w   %d0,%d1
turbo_scaled_step:
        add.w   %d1,2(%a5)
        move.l  (%sp)+,%d1
        add.w   0x12(%a5),%d0
        move.w  %d0,0x0e(%a5)
        bra.s   .Lfinish
.Lrestore_native:
        move.l  (%sp)+,%d1
        bra.w   .Lstandard
