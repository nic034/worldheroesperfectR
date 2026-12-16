| Stage-local early raster classification for Exploding Spike ($17).
| The stage-local RAM busy result retains D0=PC via TST.L D0, exactly
| the same instruction length/time and busy Z result as MOVEQ #1,D0.
| B2_VBL branches on Z and reloads D0 if it needs the interrupted PC.
        .section .spike_class,"ax"
        .global spike_classify
spike_classify:
        subi.l  #0xbba2,%d0
        cmpi.l  #0x6e,%d0
        bcs.w   .Lfast_shim             | native fast SCB2/SCB3 writer
        subi.l  #0x7f8,%d0
        bmi.s   .Lnegative            | skip positive-map test on negative PCs
        cmpi.l  #0xe0,%d0
        bcs.w   .Lcompressed_shim     | native compressed SCB1 map
        bra.w   .Lhigh_shim           | native high positive lookup
.Lnegative:
        | Native negative PC path, unchanged accepted range.
        | A valid 24-bit PC below $C39A yields a negative long with high
        | word FFFF. The low word after SUBI is PC-$99DE, modulo $10000.
        subi.w  #0xd644,%d0
        cmpi.w  #0x008a,%d0
        bcs.w   .Lold_safe_shim             | native no-restore path
        | Only previously skipped negative PCs can reach the new ranges.
        subi.w  #0xbf54-0x99de,%d0
        cmpi.w  #0xbf96-0xbf54,%d0
        bcs.s   .Lsafe
        subi.w  #0xc08e-0xbf54,%d0
        cmpi.w  #0xc0ac-0xc08e,%d0
        bcs.s   .Lsafe
        jmp     0x10eaf0             | original skip epilogue
.Lsafe:
        moveq   #-2,%d0
        bra.w   native_write             | native checked write, no restore

        .section .spike_install,"ax"
        .global spike_install
spike_install:
        cmpi.b  #0x17,0x3005(%a6)
        bne.s   .Ldone
        move.w  %sr,-(%sp)
        ori.w   #0x0700,%sr
        move.l  #spike_classify,0x6b0c(%a6)
        move.w  #0x4a80,0x6b3a(%a6)
        move.w  (%sp)+,%sr
.Ldone:
        jmp     0x2fa864

| Preserve original native continuation timing in verified code/lookup gaps:
| .spike_shim3: b2code.s .org $100 after branch at $2F88F4;
| .spike_shim1/.spike_shim2: .org .Lcpu_getup_slot+$40 after RTS;
| .spike_shim4: generated 32-byte .fire_lookup reservation after RTS $2FAA32.
| Native palette D7 and all existing assets/allocations remain unchanged.
        .section .spike_shim1,"ax"
.Lfast_shim:
        nop
        bra.w   native_fast

        .section .spike_shim2,"ax"
.Lcompressed_shim:
        exg     %d0,%d0
        bra.w   native_compressed

        .section .spike_shim3,"ax"
| D0 and flags are overwritten by the native MOVEQ #-2 immediately after
| this pad. RTE restores the original interrupted SR (including X).
.Lold_safe_shim:
        lsl.l   #8,%d0
        lsl.l   #3,%d0
        bra.w   native_safe

        .section .spike_shim4,"ax"
.Lhigh_shim:
        nop
        bra.w   native_high

| Enter through the native bank-4 installer prefix. A shorter BSR replaces
| the original absolute JSR, making room for the wide conditional branch.
| The Jungle path falls straight through into its byte-identical existing
| stage-18 handler setup; its final tail JMP is unchanged.
        .section .spike_prefix,"ax"
        .global spike_prefix
spike_prefix:
        bsr.w   native_install
        cmpi.b  #0x18,0x3005(%a6)
        bne.w   spike_install
