        .equ SPEED,0x105f80
        .equ SPEED_MENU,0x105f81
        .equ WORK_RAM,0x108000
        .equ MARKER,0xa5
        .equ P1_PORT,0x300000
        .equ P2_PORT,0x340000
        .text
        .global turbo_select,turbo_move,turbo_reset,turbo_native_step,turbo_scaled_step

        .equ SPEED_ROW,0x71f6
        .equ SPEED_WIDTH,10
        .equ SPEED_ROWS,2
        .equ SPEED_BYTES,SPEED_WIDTH*SPEED_ROWS*2
        .equ NEXT_ROW,1-SPEED_WIDTH*32
        .global turbo_menu_ready,turbo_menu_done

| The fighter IDs have already been written, and the original PLAYER SELECT
| remains on screen. Resume at the native fade with its expected registers.
turbo_select:
        clr.b   (SPEED-WORK_RAM)(%a6)
        movem.l %d0-%d7/%a0-%a3,-(%sp)
        move.b  0x3408(%a6),%d4
        andi.b  #3,%d4
        beq.w   .Lreturn
        move.b  #1,(SPEED_MENU-WORK_RAM)(%a6)
        lea     0x3c0000,%a0
        lea     -SPEED_BYTES(%sp),%sp
        movea.l %sp,%a3
        moveq   #0,%d7
        bsr.w   .Lframe
        move.w  %sr,-(%sp)
        ori.w   #0x0700,%sr
        movea.l %a3,%a2
        move.w  #SPEED_ROW,%d0
        moveq   #SPEED_ROWS-1,%d5
.Lsave_row:
        moveq   #SPEED_WIDTH-1,%d1
.Lsave_cell:
        move.w  %d0,(%a0)
        nop
        move.w  2(%a0),(%a2)+
        addi.w  #32,%d0
        dbra    %d1,.Lsave_cell
        addi.w  #NEXT_ROW,%d0
        dbra    %d5,.Lsave_row
        move.w  (%sp)+,%sr
        bsr.w   .Ldraw
        bsr.w   .Linput
        move.b  %d2,%d6
turbo_menu_ready:
.Lpoll:
        bsr.w   .Lframe
        move.b  0x3408(%a6),%d2
        andi.b  #3,%d2
        cmp.b   %d4,%d2
        bne.s   .Lreselect
        bsr.w   .Linput
        move.b  %d6,%d3
        eor.b   %d2,%d3
        move.b  %d2,%d6
        and.b   %d2,%d3
        move.b  %d3,%d2
        andi.b  #3,%d2
        subq.b  #1,%d2
        cmpi.b  #2,%d2
        bcc.s   .Lconfirm
        cmp.b   %d7,%d2
        beq.s   .Lconfirm
        move.b  %d2,%d7
        bsr.w   .Ldraw
.Lconfirm:
        btst    #4,%d3
        beq.s   .Lpoll
        tst.b   %d7
        beq.s   .Lrestore
        move.b  #MARKER,(SPEED-WORK_RAM)(%a6)
        bra.s   .Lrestore
.Lreselect:
        moveq   #-1,%d7
.Lrestore:
        move.w  %sr,-(%sp)
        ori.w   #0x0700,%sr
        movea.l %a3,%a2
        move.w  #SPEED_ROW,%d0
        moveq   #SPEED_ROWS-1,%d5
.Lrestore_row:
        moveq   #SPEED_WIDTH-1,%d1
.Lrestore_cell:
        move.w  %d0,(%a0)
        nop
        move.w  (%a2)+,2(%a0)
        addi.w  #32,%d0
        dbra    %d1,.Lrestore_cell
        addi.w  #NEXT_ROW,%d0
        dbra    %d5,.Lrestore_row
        move.w  (%sp)+,%sr
turbo_menu_done:
        clr.b   (SPEED_MENU-WORK_RAM)(%a6)
        lea     SPEED_BYTES(%sp),%sp
        tst.b   %d7
        bmi.s   .Lrestart
.Lreturn:
        movem.l (%sp)+,%d0-%d7/%a0-%a3
        move.w  #0x85,%d0
        moveq   #8,%d1
        rts
.Lrestart:
        | Drop this hook's return address and take PLAYER SELECT's join path.
        movem.l (%sp)+,%d0-%d7/%a0-%a3
        addq.l  #4,%sp
        jmp     0x1d96e

.Lframe:
        move.b  %d0,0x300001
1:      cmpi.w  #0xf800,6(%a0)
        bcc.s   1b
2:      cmpi.w  #0xf800,6(%a0)
        bcs.s   2b
        rts
.Linput:
        | J1 controls a shared versus choice. A solo J2 uses the J2 port.
        btst    #0,%d4
        beq.s   3f
        move.b  P1_PORT,%d2
        bra.s   4f
3:      move.b  P2_PORT,%d2
4:      not.b   %d2
        rts
.Ldraw:
        move.w  %sr,-(%sp)
        ori.w   #0x0700,%sr
        lea     .Lstandard(%pc),%a1
        tst.b   %d7
        beq.s   5f
        lea     .Lturbo(%pc),%a1
5:      move.w  #SPEED_ROW,%d0
        moveq   #SPEED_ROWS-1,%d5
.Ldraw_row:
        moveq   #SPEED_WIDTH-1,%d1
.Ldraw_cell:
        move.w  %d0,(%a0)
        moveq   #0,%d2
        move.b  (%a1)+,%d2
        move.w  %d2,2(%a0)
        addi.w  #32,%d0
        dbra    %d1,.Ldraw_cell
        addi.w  #NEXT_ROW,%d0
        dbra    %d5,.Ldraw_row
        move.w  (%sp)+,%sr
        rts
.Lstandard:
        .ascii  ">STANDARD<", "  TURBO   "
        .if     (. - .Lstandard) != SPEED_BYTES/2
        .error  "Incorrect Standard panel dimensions"
        .endif
.Lturbo:
        .ascii  " STANDARD ", " >TURBO<  "
        .if     (. - .Lturbo) != SPEED_BYTES/2
        .error  "Incorrect Turbo panel dimensions"
        .endif
        .even

turbo_reset:
        clr.w   SPEED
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
