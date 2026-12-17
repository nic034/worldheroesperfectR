"""Synthetic qualification model for the eight additional-fighter reader ABIs.

This is deliberately not an assembler, a patcher or an allocation proof.  It
models the original base-load boundary and the index arithmetic that follows
it, using addresses and *synthetic* tables only.  Three strategies are compared:

* Separate rows: keep the original D0 intact and select a biased extension
  base when the index belongs to the reserved fighter.  A real conditional
  helper adds instructions and cannot be called native-timing-neutral.
* Fragmented extension scripts: divide the reserved pointer row into
  power-of-two pages.  Bias the base for the selected page, retaining the
  original D0 and continuation.  This needs multiple qualified intervals and
  also adds native work if dispatched from a shared conditional helper.
* Combined tables: use a new base covering all 20 rows; an independently
  allocated, byte-identical native prefix could retain the original reader
  instruction forms.  No such allocation or hardware timing is proved here.

No strategy is installed in a ROM or authorizes activation.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from collections.abc import Mapping
from types import MappingProxyType

from fighter_contract import NATIVE_STATE_COUNT, EXTENDED_STATE_COUNT, StateRow


MASK32 = 0xFFFFFFFF
CCR_X, CCR_N, CCR_Z, CCR_V, CCR_C = (0x10, 0x08, 0x04, 0x02, 0x01)


@dataclass(frozen=True)
class ReaderABI:
    site: int
    table: str
    target: int                 # address register loaded by LEA/MOVEA.L
    index_mode: str

    @property
    def stride(self):
        return 1 if self.table == 'class' else 4

    @property
    def entry_units(self):
        return 4 if self.index_mode == 'prescaled_long' else 1

    @property
    def threshold(self):
        return NATIVE_STATE_COUNT * self.entry_units

    @property
    def upper_bound(self):
        return EXTENDED_STATE_COUNT * self.entry_units

    def state_index(self, d0):
        """Interpret the D0 that reaches this site, not a generic state index.

        Class ADDA.W ignores high D0 and sign-extends the low word.  Script
        ADDA.L uses the full long.  One unscaled family shifts only the low
        word, so accepting dirty high bits there would also be unsafe.
        """
        _unsigned(d0, MASK32, 'D0')
        units = d0 & 0xFFFF if self.index_mode == 'word_index' else d0
        if units >= self.upper_bound or units % self.entry_units:
            raise ValueError(f'out-of-range or misaligned index at {self.site:#x}')
        return units // self.entry_units


# D2C0 is ADDA.W D0,A1; D1C0 is ADDA.L D0,A0.  Do not normalize
# the original D0 inside a helper: later arithmetic observes it unchanged.
ABIS = (
    ReaderABI(0x153BA, 'class', 1, 'word_index'),
    ReaderABI(0x1548E, 'class', 1, 'word_index'),
    ReaderABI(0x153DA, 'script', 0, 'prescaled_long'),
    ReaderABI(0x154AE, 'script', 0, 'prescaled_long'),
    ReaderABI(0x160A6, 'script', 0, 'lsl_word'),
    ReaderABI(0x1614E, 'script', 0, 'lsl_word'),
    ReaderABI(0x16202, 'script', 0, 'add_long'),
    ReaderABI(0x16310, 'script', 0, 'add_long'),
)
ABI_BY_SITE = MappingProxyType({abi.site: abi for abi in ABIS})


def _unsigned(value, mask, label):
    if type(value) is not int or not 0 <= value <= mask:
        raise ValueError(f'invalid {label}')
    return value


@dataclass(frozen=True)
class Registers:
    """State at the original six-byte base-reader instruction (before it)."""
    d: tuple[int, ...]
    a: tuple[int, ...]
    ccr: int
    pc: int

    def __post_init__(self):
        d, a = tuple(self.d), tuple(self.a)
        if len(d) != 8 or len(a) != 8:
            raise ValueError('expected eight D registers and eight A registers')
        for value in d + a:
            _unsigned(value, MASK32, 'register')
        object.__setattr__(self, 'd', d)
        object.__setattr__(self, 'a', a)
        _unsigned(self.ccr, 0x1F, 'CCR')
        _unsigned(self.pc, MASK32, 'PC')
        if self.pc & 1:
            raise ValueError('unaligned PC')


def _range(base, size, label):
    _unsigned(base, MASK32, label)
    if base & 1 or not 2 <= base < base + size <= 0x100000:
        raise ValueError(f'{label} must be a word-aligned interval in fixed P1')
    return base, base + size


def _disjoint(intervals):
    ranges = sorted(intervals)
    if any(end > start for (_, end), (start, _) in zip(ranges, ranges[1:])):
        raise ValueError('overlapping state table intervals')


@dataclass(frozen=True)
class SeparateLayout:
    """Arithmetic-only addresses of native tables and separate extension rows.

    This checks interval shape and overlap, not ownership or occupancy.  Test
    addresses must not be interpreted as proposed free space in a real ROM.
    """
    native_class: int
    native_script: int
    extension_class: int
    extension_script: int

    def __post_init__(self):
        count = EXTENDED_STATE_COUNT - NATIVE_STATE_COUNT
        _disjoint((
            _range(self.native_class, NATIVE_STATE_COUNT, 'native class base'),
            _range(self.native_script, NATIVE_STATE_COUNT * 4, 'native script base'),
            _range(self.extension_class, count, 'extension class base'),
            _range(self.extension_script, count * 4, 'extension script base'),
        ))
        # A biased base is not dereferenced before the original ADDA.  Refuse
        # layouts relying on a 32-bit underflow/wrap to form that base.
        if (self.extension_class < NATIVE_STATE_COUNT or
                self.extension_script < NATIVE_STATE_COUNT * 4):
            raise ValueError('extension base bias would underflow')

    def base(self, abi, index):
        if abi.table == 'class':
            native, extension = self.native_class, self.extension_class
        else:
            native, extension = self.native_script, self.extension_script
        if index < NATIVE_STATE_COUNT:
            return native
        return extension - NATIVE_STATE_COUNT * abi.stride


@dataclass(frozen=True)
class FragmentedLayout:
    """Separate class row, paged script pointers; intervals, not ownership.

    Default: three pages of 128 pointers (512 bytes) rather than one 1,536
    byte pointer row.  A power-of-two page size dividing the extension's 384
    entries keeps the page selection simple; bases need not be consecutive or
    ordered by address.  No real free space is inferred from this layout.
    """
    native_class: int
    native_script: int
    extension_class: int
    script_pages: tuple[int, ...]
    page_entries: int = 128

    def __post_init__(self):
        count = EXTENDED_STATE_COUNT - NATIVE_STATE_COUNT
        size = self.page_entries
        if (type(size) is not int or not 1 <= size <= count or
                size & (size - 1) or count % size):
            raise ValueError('page entries must be a power of two dividing extension row')
        pages = tuple(self.script_pages)
        if len(pages) != count // size:
            raise ValueError('fragmented pointer row has wrong page count')
        _disjoint((
            _range(self.native_class, NATIVE_STATE_COUNT, 'native class base'),
            _range(self.native_script, NATIVE_STATE_COUNT * 4, 'native script base'),
            _range(self.extension_class, count, 'extension class base'),
            *(_range(base, size * 4, f'extension script page {page}')
              for page, base in enumerate(pages)),
        ))
        if (self.extension_class < NATIVE_STATE_COUNT or
                any(base < (NATIVE_STATE_COUNT + page * size) * 4
                    for page, base in enumerate(pages))):
            raise ValueError('extension base bias would underflow')
        object.__setattr__(self, 'script_pages', pages)

    def script_page(self, index):
        _unsigned(index, EXTENDED_STATE_COUNT - 1, 'state index')
        if index < NATIVE_STATE_COUNT:
            raise ValueError('native script index has no extension page')
        return divmod(index - NATIVE_STATE_COUNT, self.page_entries)

    def base(self, abi, index):
        if abi.table == 'class':
            if index < NATIVE_STATE_COUNT:
                return self.native_class
            return self.extension_class - NATIVE_STATE_COUNT
        if index < NATIVE_STATE_COUNT:
            return self.native_script
        page, _ = self.script_page(index)
        return self.script_pages[page] - (NATIVE_STATE_COUNT + page * self.page_entries) * 4

    def encode_state_row(self, row):
        """Return immutable, address-tagged class/page payloads, with no writes."""
        if not isinstance(row, StateRow):
            raise ValueError('expected validated StateRow')
        result = {self.extension_class: row.class_bytes()}
        pointers = row.pointer_bytes()
        size = self.page_entries * 4
        result.update((base, pointers[page * size:(page + 1) * size])
                      for page, base in enumerate(self.script_pages))
        return result

    def reconstruct_state_row(self, payloads):
        """Reassemble logical page order, rejecting any missing/extra interval."""
        if not isinstance(payloads, Mapping):
            raise ValueError('expected address-tagged payload mapping')
        required = {self.extension_class: EXTENDED_STATE_COUNT - NATIVE_STATE_COUNT}
        required.update((base, self.page_entries * 4) for base in self.script_pages)
        if (any(type(base) is not int for base in payloads) or
                set(payloads) != set(required)):
            raise ValueError('missing or extra extension payload addresses')
        for base, size in required.items():
            if not isinstance(payloads[base], bytes) or len(payloads[base]) != size:
                raise ValueError(f'wrong extension payload shape at {base:#x}')
        return StateRow.decode(payloads[self.extension_class] +
                               b''.join(payloads[base] for base in self.script_pages))


@dataclass(frozen=True)
class CombinedLayout:
    """Hypothetical full relocation: no per-index branch in the reader."""
    class_base: int
    script_base: int

    def __post_init__(self):
        _disjoint((_range(self.class_base, EXTENDED_STATE_COUNT, 'combined class base'),
                   _range(self.script_base, EXTENDED_STATE_COUNT * 4, 'combined script base')))

    def base(self, abi, index):
        return self.class_base if abi.table == 'class' else self.script_base


@dataclass(frozen=True)
class ReaderResult:
    state_index: int
    base_boundary: Registers
    address_d0: int             # D0 immediately before original ADDA
    address_ccr: int            # CCR immediately before original ADDA
    effective_address: int     # after ADDA; no data read or script executed


def _lsl_word_twice(value, ccr):
    low = value & 0xFFFF
    shifted = (low << 2) & 0xFFFF
    # For LSL.W #2 the last displaced bit is original bit 14. Logical
    # shifts clear V and update X/C/N/Z.  The high word of D0 survives.
    carry = bool(low & 0x4000)
    flags = ((CCR_X | CCR_C if carry else 0) |
             (CCR_N if shifted & 0x8000 else 0) |
             (CCR_Z if shifted == 0 else 0))
    return (value & 0xFFFF0000) | shifted, flags


def _double_long(value, ccr):
    result = (value * 2) & MASK32
    carry = value > 0x7FFFFFFF
    overflow = bool((value ^ result) & 0x80000000)
    flags = ((CCR_X | CCR_C if carry else 0) |
             (CCR_N if result & 0x80000000 else 0) |
             (CCR_Z if result == 0 else 0) |
             (CCR_V if overflow else 0))
    return result, flags


def evaluate_reader(layout, registers: Registers) -> ReaderResult:
    """Apply the required base-load postcondition and original index math.

    Models the entire register boundary, including untouched stack pointer and
    CCR, and the original ADD/LSL/ADDA index arithmetic.  It stops *at* the
    effective address before the table load.  Unrelated instructions within a
    continuation (for example LEA for a different register) and the caller's
    subsequent dispatch are intentionally outside this model.

    This is a specification for a future helper, not proof that generated
    machine code meets it: no helper or ROM bytes are produced.
    """
    if not isinstance(layout, (SeparateLayout, FragmentedLayout, CombinedLayout)):
        raise ValueError('expected explicit synthetic table layout')
    if not isinstance(registers, Registers) or registers.pc not in ABI_BY_SITE:
        raise ValueError('reader PC is not an audited base-load site')
    abi = ABI_BY_SITE[registers.pc]
    index = abi.state_index(registers.d[0])
    base = layout.base(abi, index)
    a = list(registers.a)
    a[abi.target] = base
    boundary = replace(registers, a=tuple(a), pc=abi.site + 6)

    d0, ccr = boundary.d[0], boundary.ccr
    if abi.index_mode == 'word_index':
        offset = d0 & 0xFFFF
        if offset & 0x8000:
            offset -= 0x10000
    elif abi.index_mode == 'lsl_word':
        d0, ccr = _lsl_word_twice(d0, ccr)
        offset = d0
    elif abi.index_mode == 'add_long':
        d0, ccr = _double_long(d0, ccr)
        d0, ccr = _double_long(d0, ccr)
        offset = d0
    else:  # pre-scaled long; no subsequent scaling
        offset = d0
    return ReaderResult(index, boundary, d0, ccr, (base + offset) & MASK32)


def qualification_boundary():
    """Explicitly separate model properties from unperformed qualification."""
    return {
        'separate_layout_native_base_unchanged': True,
        'separate_layout_native_timing_neutral': False,
        'fragmented_layout_native_timing_neutral': False,
        'fragmented_layout_ownership_proven': False,
        'combined_layout_original_instruction_forms_possible': True,
        'combined_layout_ownership_proven': False,
        'actual_helper_executed': False,
        'mame_timing_validated': False,
        'activation_allowed': False,
    }
