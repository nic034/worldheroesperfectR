| MODE SELECT writes a tile followed by its attributes on the same VRAM port.
| Keep the original result in the caller's register and only translate the bus
| values. All operations in the replacement preserve the 68000 X flag.
        .section .text
        .global c32_d6a2,c32_d7a2,c32_d1a0,c32_d1a0n

        .macro write_tile source,port,swapback
        move.l  %d0,-(%sp)
        move.l  \source,%d0
        bsr.s   remap
        move.w  %d0,(\port)
        swap    %d0
        move.w  %d0,(\port)
        move.l  (%sp)+,%d0
        swap    \source
        ori.w   #0x40,\source
        .if \swapback
        swap    \source
        .endif
        rts
        .endm

c32_d6a2:  write_tile %d6,%a2,1
c32_d7a2:  write_tile %d7,%a2,0
c32_d1a0:  write_tile %d1,%a0,1
c32_d1a0n: write_tile %d1,%a0,0

| Input high word is the WH2 attribute, low word is the tile offset.
| Attribute tile-bank bits become 2, 3 or 1. Preserve palette, flip and
| animation flags, and map blank ranges to an aligned transparent run.
remap:
        swap    %d0
        andi.w  #0xff3f,%d0
        btst    #4,%d0
        bne.s   upper
        ori.w   #0x20,%d0
        swap    %d0
        tst.w   %d0
        bpl.s   lower
        swap    %d0
        ori.w   #0x10,%d0
        swap    %d0
        rts
lower:
        eori.w  #0x8000,%d0
        rts
upper:
        swap    %d0
        cmpi.w  #0x0400,%d0
        bcs.s   blank
        cmpi.w  #0x8000,%d0
        bcs.s   lower
blank:
        andi.w  #7,%d0
        ori.w   #0x8240,%d0
        rts
