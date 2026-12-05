SECTIONS {
  .c5 0x4d7b8 : { *(.c5) }
  .c6 0x4d802 : { *(.c6) }
  .logo 0x230200 : { *(.logo) }
  ASSERT(SIZEOF(.c5) <= 0x4a, "title fixed hook overlaps exit hook")
  ASSERT(SIZEOF(.logo) <= 0xe00, "title routine exceeds reserved bank window")
}
