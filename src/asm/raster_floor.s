| Replacement for the floor-table loop in WH2 $20941A-$20948B.
| Entry D0 = unsigned camera step, A0 = output, D6 = origin. The old loop
| emits origin - (floor(line * step / 64) * 128) as a word. Accumulating
| 2 * step and masking with $FF80 gives the same word, including wraparound.
        .text
        move.w  %d0,%d3
        add.w   %d3,%d3
        divs.w  #64,%d0
        move.w  %d0,%d1
        move.l  %d0,%d2
        moveq   #0,%d0
        swap    %d2
        move.w  %d6,(%a0)+
        moveq   #78,%d4
.Lrow:
        add.w   %d3,%d0
        move.w  %d0,%d5
        andi.w  #0xff80,%d5
        move.w  %d6,%d7
        sub.w   %d5,%d7
        tst.b   0x050c(%a6)
        beq.s   .Lstore
        move.w  %d7,-(%sp)
        move.w  0x0514(%a6),%d5
        move.b  (%a1,%d5.w),%d5
        ext.w   %d5
        asr.w   #1,%d5
        asl.w   #7,%d5
        move.w  %d5,%d7
        addq.w  #1,0x0514(%a6)
        move.w  0x051c(%a6),%d5
        add.w   0x051e(%a6),%d5
        andi.w  #63,%d5
        move.b  (%a2,%d5.w),%d5
        ext.w   %d5
        asr.w   #1,%d5
        asl.w   #7,%d5
        add.w   %d7,%d5
        addq.w  #1,0x051c(%a6)
        move.w  (%sp)+,%d7
        muls.w  0x0514(%a6),%d5
        asr.l   #6,%d5
        add.w   %d5,%d7
.Lstore:
        move.w  %d7,(%a0)+
        dbra    %d4,.Lrow
        | Restore the original remainder registers before the caller resumes.
        move.w  %d2,%d3
        move.w  %d0,%d2
        lsr.w   #1,%d2
        andi.w  #63,%d2
