| Compact stage selectors 5 and 6: $19, $1A and $1B.
| Each bank contains the same native resume handler as the qualified Saw
| bank at $2F86E0; see saw_raster.s. No change to other stage selectors.
        .equ RASTER_INSTALL,0x2f9d66
        .equ FLOOR_ENABLE_PAIRS,0x02f1c2
        .equ SAW_RESUME,0x02ced0

        .section .late_arena_install,"ax" | $2F85D6
        jsr RASTER_INSTALL
        jmp FLOOR_ENABLE_PAIRS

        .section .late_arena_install_hook,"ax" | $2F8E10
        jsr 0x2f85d6
        nop
        nop

        .section .late_arena_resume_hook,"ax" | $2F9FE6
        jmp SAW_RESUME
