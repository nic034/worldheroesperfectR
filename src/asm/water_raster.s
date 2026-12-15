| Water ($15), selector 2. Cage ($1C) retains the non-paired handler.
        .text
        .equ RASTER_INSTALL,0x2f9d66
        .equ FLOOR_ENABLE_PAIRS,0x2f1c2
        .equ RASTER_INIT,0x2fa864
        .equ FLOOR_SKIP,0x10eaf0
        .equ SAW_RESUME,0x2ced0
        .global water_install,water_resume
water_install:
        jsr RASTER_INSTALL
        cmpi.b #0x15,0x3005(%a6)
        bne.s .Lnormal
        jmp FLOOR_ENABLE_PAIRS
.Lnormal:
        jmp RASTER_INIT
water_resume:
        cmpi.b #0x15,0x3005(%a6)
        bne.s .Lskip
        jmp SAW_RESUME
.Lskip:
        jmp FLOOR_SKIP
