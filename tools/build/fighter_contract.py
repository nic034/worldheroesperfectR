"""Structural contract for a separate, *disabled* twentieth fighter state row.

This module handles only CPU-order table data and allocation/evidence records.
It neither reads a commercial game archive nor installs ROM hooks.  In
particular, a structurally valid row is not proof that its animation scripts,
class dispatch, collision data, portraits or gameplay are correct.  A future
integrator must supply original or otherwise authorized resources and verify
the reservation and qualification reports independently.  No API here enables
the new fighter or emits a modified program ROM.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import re
import struct
from typing import Mapping, Optional, Sequence, Union


NATIVE_FIGHTERS = 19
RESERVED_FIGHTER = 20
STATES_PER_FIGHTER = 0x180
NATIVE_STATE_COUNT = NATIVE_FIGHTERS * STATES_PER_FIGHTER
EXTENDED_STATE_COUNT = RESERVED_FIGHTER * STATES_PER_FIGHTER
CLASS_ROW_SIZE = STATES_PER_FIGHTER
POINTER_ROW_SIZE = STATES_PER_FIGHTER * 4
STATE_ROW_SIZE = CLASS_ROW_SIZE + POINTER_ROW_SIZE

# Selector zero is the normal combat window; selector one is the selector/title
# bank, deliberately excluded.  The five compact DM banks are selectors 2–6.
FIXED_WINDOW = 'fixed'
COMBAT_WINDOWS = (0, 2, 3, 4, 5, 6)
Window = Union[str, int]

# These are evidence categories, not fictional native table IDs or addresses.
RESOURCE_REQUIREMENTS = (
    'portrait_and_selection_assets', 'animation_and_sprite_assets',
    'palette_assets', 'body_collision_data', 'attack_collision_data',
    'attack_and_damage_allocation', 'input_commands', 'cpu_ai',
    'audio_assets_and_dispatch', 'name_victory_and_ending_assets',
)
DISPATCH_REQUIREMENTS = (
    'all_eight_state_reader_hooks', 'normal_combat', 'all_death_match_banks',
    'knockdown_getup_and_traps', 'both_controller_selection', 'cpu_opponent',
    'wins_losses_draws_and_endings', 'joins_continue_and_game_over',
    'attract_reset_and_save_handling', 'sprite_standard_and_c32_mapping',
    'program_allocation_audit', 'mame_regression_qualification',
)


def _integer(value, description):
    if type(value) is not int:
        raise ValueError(f'{description} must be an integer')
    return value


def _digest(value, description):
    if not isinstance(value, str) or re.fullmatch(r'[0-9a-f]{64}', value) is None:
        raise ValueError(f'{description} must be a lowercase SHA-256 digest')
    return value


def _window_bounds(window):
    if type(window) is str and window == FIXED_WINDOW:
        return 2, 0x100000  # address zero is never a script pointer
    if type(window) is int and window in COMBAT_WINDOWS:
        return 0x200000, 0x300000
    raise ValueError(f'not a combat program window: {window!r}')


def _interval(window, start, end):
    _integer(start, 'interval start')
    _integer(end, 'interval end')
    low, high = _window_bounds(window)
    if start & 1 or end & 1 or not low <= start < end <= high:
        raise ValueError(f'invalid word-aligned interval in {window!r}: {start:#x}..{end:#x}')


def fighter_state_index(fighter_id: int, state: int) -> int:
    """One-based fighter ID and relative state -> engine state index.

    Accepting ID 20 here defines its *reserved* index, not its availability in
    the selector.  IDs 0/21 and out-of-row states never alias existing fighters.
    """
    _integer(fighter_id, 'fighter ID')
    _integer(state, 'relative state')
    if not 1 <= fighter_id <= RESERVED_FIGHTER:
        raise ValueError('fighter ID outside native/reserved range')
    if not 0 <= state < STATES_PER_FIGHTER:
        raise ValueError('state outside fighter row')
    return (fighter_id - 1) * STATES_PER_FIGHTER + state


def route_state_index(index: int) -> tuple[str, int]:
    """Describe the intended two-table routing, without generating a hook.

    The native table uses the original global index; the separate extension
    uses a zero-based relative row index.  Both class and script readers must
    use the same routing before a reserved fighter can ever become selectable.
    """
    _integer(index, 'state index')
    if not 0 <= index < EXTENDED_STATE_COUNT:
        raise ValueError('state index outside native/reserved rows')
    if index < NATIVE_STATE_COUNT:
        return 'native', index
    return 'extension', index - NATIVE_STATE_COUNT


def _pointer_windows(pointer: int) -> tuple[Window, ...]:
    _integer(pointer, 'script pointer')
    if pointer <= 0 or pointer & 1:
        raise ValueError(f'invalid nonzero word-aligned script pointer {pointer:#x}')
    if pointer < 0x100000:
        return (FIXED_WINDOW,)
    if 0x200000 <= pointer < 0x300000:
        return COMBAT_WINDOWS
    raise ValueError(f'script pointer outside combat ROM windows: {pointer:#x}')


@dataclass(frozen=True)
class StateRow:
    """384 class bytes and 384 big-endian script pointers, not a ROM patch."""

    classes: Sequence[int]
    pointers: Sequence[int]

    def __post_init__(self):
        classes, pointers = tuple(self.classes), tuple(self.pointers)
        if len(classes) != STATES_PER_FIGHTER or len(pointers) != STATES_PER_FIGHTER:
            raise ValueError('exactly 384 classes and 384 script pointers required')
        for value in classes:
            _integer(value, 'class entry')
            if not 0 <= value < 64:
                raise ValueError('class entry outside audited native range 0–63')
        for pointer in pointers:
            _pointer_windows(pointer)
        # Normalize mutable caller input so validation cannot become stale.
        object.__setattr__(self, 'classes', bytes(classes))
        object.__setattr__(self, 'pointers', pointers)

    def class_bytes(self) -> bytes:
        return bytes(self.classes)

    def pointer_bytes(self) -> bytes:
        return struct.pack(f'>{STATES_PER_FIGHTER}I', *self.pointers)

    def encode(self) -> bytes:
        """Separate row payload; placement and reader hooks are not installed."""
        return self.class_bytes() + self.pointer_bytes()

    @classmethod
    def decode(cls, raw: bytes) -> StateRow:
        if not isinstance(raw, bytes) or len(raw) != STATE_ROW_SIZE:
            raise ValueError('expected exactly 1920 CPU-order state-row bytes')
        return cls(raw[:CLASS_ROW_SIZE],
                   struct.unpack(f'>{STATES_PER_FIGHTER}I', raw[CLASS_ROW_SIZE:]))


@dataclass(frozen=True)
class ScriptReservation:
    """Caller-declared independently audited script interval, end exclusive.

    `source_sha256` identifies the source CPU-order 1 MiB window, and
    `evidence_sha256` identifies the independent allocation audit.  Syntax and
    consistency are checked here; the interval's actual ownership/free-space
    proof is external, and must not be inferred from its fill bytes alone.
    """

    window: Window
    start: int
    end: int
    source_sha256: str
    evidence_sha256: str

    def __post_init__(self):
        _interval(self.window, self.start, self.end)
        _digest(self.source_sha256, 'source window')
        _digest(self.evidence_sha256, 'reservation audit')


@dataclass(frozen=True)
class ScriptPayload:
    """An explicitly owned complete script payload at its entry address.

    Payload hashes/lengths are validated, but the contents are *not* interpreted
    as a native animation program.  The future semantic script audit must
    establish commands, state transitions, frame lengths and image references.
    """

    window: Window
    address: int
    data: bytes
    sha256: str

    def __post_init__(self):
        if not isinstance(self.data, bytes):
            raise ValueError('script payload must be immutable bytes')
        _integer(self.address, 'script entry address')
        _interval(self.window, self.address, self.address + len(self.data))
        _digest(self.sha256, 'script payload')
        if hashlib.sha256(self.data).hexdigest() != self.sha256:
            raise ValueError('script payload SHA-256 mismatch')


def _disjoint(intervals, description):
    for window in (FIXED_WINDOW, *COMBAT_WINDOWS):
        ranges = sorted((start, end) for w, start, end in intervals if w == window)
        for (_, previous_end), (start, _) in zip(ranges, ranges[1:]):
            if start < previous_end:
                raise ValueError(f'overlapping {description} in window {window!r}')


def _missing_evidence(evidence, requirements, description):
    if not isinstance(evidence, Mapping):
        raise ValueError(f'{description} evidence must be a mapping')
    for category, fingerprint in evidence.items():
        if category not in requirements:
            raise ValueError(f'unknown {description} evidence category {category!r}')
        _digest(fingerprint, f'{description} evidence {category}')
    return tuple(category for category in requirements if category not in evidence)


@dataclass(frozen=True)
class ContractReport:
    fixed_entries: int
    banked_entries: int
    distinct_owned_payloads: int
    missing_resource_evidence: tuple[str, ...]
    missing_dispatch_evidence: tuple[str, ...]

    @property
    def all_evidence_referenced(self) -> bool:
        """Completeness of references only, not validation of report contents."""
        return not (self.missing_resource_evidence or self.missing_dispatch_evidence)

    @property
    def activation_allowed(self) -> bool:
        # Deliberately fail closed: no installed reader/selection hooks and no
        # runtime validation are provided by this structural contract.
        return False

    def require_all_evidence(self):
        if not self.all_evidence_referenced:
            missing = self.missing_resource_evidence + self.missing_dispatch_evidence
            raise ValueError('missing integration evidence: ' + ', '.join(missing))


def validate_state_contract(
    row: StateRow,
    reservations: Sequence[ScriptReservation],
    scripts: Sequence[ScriptPayload],
    source_window_sha256: Mapping[Window, str],
    *,
    resource_evidence: Optional[Mapping[str, str]] = None,
    dispatch_evidence: Optional[Mapping[str, str]] = None,
) -> ContractReport:
    """Validate complete script ownership and collect outstanding evidence.

    Every distinct pointer must start an explicitly supplied script of matching
    digest, wholly inside a nonoverlapping audited reservation.  Fixed scripts
    need one payload; banked scripts need explicit payloads at the same entry in
    selector 0 and *each* of selectors 2–6, with a matching source-window
    fingerprint and ownership audit in each window.  Repeated pointer entries
    may share an owned payload; pointing into the middle of one is rejected.

    Resource and dispatch evidence digests are references only.  Missing ones
    are enumerated by the report; even a complete set does not authorize
    activation.  This prevents a complete-length but unqualified row from
    bypassing the dormant selector gate.
    """
    if not isinstance(row, StateRow):
        raise ValueError('expected a validated separate StateRow')
    reservations, scripts = tuple(reservations), tuple(scripts)
    if not isinstance(source_window_sha256, Mapping):
        raise ValueError('source-window fingerprints must be a mapping')
    for window, fingerprint in source_window_sha256.items():
        _window_bounds(window)
        _digest(fingerprint, f'source window {window!r}')
    for reservation in reservations:
        if not isinstance(reservation, ScriptReservation):
            raise ValueError('expected explicit ScriptReservation records')
        if source_window_sha256.get(reservation.window) != reservation.source_sha256:
            raise ValueError(f'missing or mismatching source fingerprint for {reservation.window!r}')
    _disjoint([(r.window, r.start, r.end) for r in reservations], 'script reservations')

    required = {(window, pointer) for pointer in row.pointers
                for window in _pointer_windows(pointer)}
    owned = set()
    intervals = []
    for script in scripts:
        if not isinstance(script, ScriptPayload):
            raise ValueError('expected explicit ScriptPayload records')
        key = script.window, script.address
        if key in owned:
            raise ValueError(f'duplicate script entry {key!r}')
        end = script.address + len(script.data)
        if not any(r.window == script.window and r.start <= script.address < end <= r.end
                   for r in reservations):
            raise ValueError(f'script entry {key!r} is outside its audited reservation')
        owned.add(key)
        intervals.append((script.window, script.address, end))
    _disjoint(intervals, 'script payloads')
    if required - owned:
        missing = sorted((str(window), f'{pointer:#x}') for window, pointer in required - owned)
        raise ValueError(f'missing script ownership/coverage: {missing[:8]}')
    if owned - required:
        extra = sorted((str(window), f'{pointer:#x}') for window, pointer in owned - required)
        raise ValueError(f'unreferenced script payloads: {extra[:8]}')

    fixed = sum(pointer < 0x100000 for pointer in row.pointers)
    return ContractReport(
        fixed, STATES_PER_FIGHTER - fixed, len(owned),
        _missing_evidence({} if resource_evidence is None else resource_evidence,
                          RESOURCE_REQUIREMENTS, 'resource'),
        _missing_evidence({} if dispatch_evidence is None else dispatch_evidence,
                          DISPATCH_REQUIREMENTS, 'dispatch'),
    )
