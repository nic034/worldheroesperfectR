SECTIONS {
  .c7 0x4d5cc : { *(.c7) }
  ASSERT(st_hook == 0x4d5ce, "stage hook moved")
  ASSERT(ADDR(.c7) + SIZEOF(.c7) <= 0x4d60e, "stage hook overlaps WHP damage code")
}
