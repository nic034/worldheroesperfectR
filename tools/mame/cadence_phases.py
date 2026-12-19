"""Validate the optional read-only raster phase trace against cadence.csv."""
import csv
from collections import Counter, defaultdict
from statistics import median


def read_rows(path):
    with path.open(newline='', encoding='ascii') as stream:
        return list(csv.DictReader(stream))


def analyze(cadence_path, phase_path):
    cadence = read_rows(cadence_path)
    events = read_rows(phase_path)
    groups = defaultdict(list)
    for event in events:
        groups[(int(event['segment']), int(event['frame']))].append(event)
    pending = None
    last_id = 0
    previous_segment = None
    elapsed = 0
    intervals = []
    missed_context = Counter()
    ack_context = Counter()
    missed_ack_context = Counter()
    latency_by_pc = defaultdict(list)
    missed_latency_by_pc = defaultdict(list)
    update_intervals = []
    last_update = None
    seen = set()
    for row in cadence:
        key = (int(row['segment']), int(row['frame']))
        if key in seen:
            raise ValueError('duplicate cadence frame')
        seen.add(key)
        if key[0] != previous_segment:
            pending, last_update = None, None
            previous_segment = key[0]
        period = int(row['period_cycles'])
        if period <= 0:
            raise ValueError('invalid phase period')
        frame_events = groups.pop(key, [])
        offsets = [int(event['cycle']) for event in frame_events]
        if offsets != sorted(offsets) or any(t < 0 or t > period for t in offsets):
            raise ValueError('phase events out of order or outside their frame')
        counts = Counter(event['event'] for event in frame_events)
        if any(kind not in ('raster_ack', 'floor_write', 'video_ack', 'update') for kind in counts):
            raise ValueError('unknown phase event')
        for kind, field in (('raster_ack', 'raster_irqs'), ('video_ack', 'video_irqs'), ('update', 'updates')):
            if counts[kind] != int(row[field]):
                raise ValueError(f'phase {kind} disagrees with cadence at {key}')
        updates = [int(e['cycle']) for e in frame_events if e['event'] == 'update']
        if (updates[-1] if updates else -1) != int(row['update_offset_cycles']):
            raise ValueError('phase update offset disagrees with cadence')
        video = [e['interrupted_pc'] for e in frame_events if e['event'] == 'video_ack']
        if (video[-1] if video else '0') != row['interrupted_pc']:
            raise ValueError('phase interrupted PC disagrees with cadence')
        missed = not updates
        if missed:
            missed_context[f"{row['state']}/{row['opponent_state']}"] += 1
        frame_latency = []
        qualified_acks = 0
        for event, offset in zip(frame_events, offsets):
            kind, irq_id, pc = event['event'], int(event['irq_id']), int(event['pc'], 16)
            now = elapsed + offset
            if kind == 'raster_ack':
                if irq_id <= last_id:
                    raise ValueError('non-monotonic raster IRQ identity')
                last_id = irq_id
                pending = None
                if pc == 0x10ea80:
                    qualified_acks += 1
                    interrupted = event['interrupted_pc']
                    ack_context[interrupted] += 1
                    if missed:
                        missed_ack_context[interrupted] += 1
                    pending = (irq_id, now, interrupted, missed)
            elif kind == 'floor_write':
                if not pending or pending[0] != irq_id:
                    raise ValueError('floor write lacks a unique preceding qualified IRQ')
                if not (0x10ea80 <= pc < 0x10eb40 or 0x2f8800 <= pc < 0x2fa000 or pc == 0x2f2c0):
                    raise ValueError('floor write outside recognized handler')
                latency = now - pending[1]
                if latency < 0 or latency > period:
                    raise ValueError('implausible ACK-to-write interval')
                frame_latency.append(latency)
                latency_by_pc[pending[2]].append(latency)
                if pending[3]:
                    missed_latency_by_pc[pending[2]].append(latency)
                pending = None
            elif kind == 'update':
                if pc != 0xe7b2 or irq_id != 0:
                    raise ValueError('invalid native update marker')
                if last_update is not None:
                    update_intervals.append(now - last_update)
                last_update = now
            elif kind == 'video_ack' and (pc != 0x9250 or irq_id != 0):
                raise ValueError('invalid VBlank acknowledgement marker')
        intervals.append({
            'frame': key[1], 'missed': missed, 'raster_acks': counts['raster_ack'],
            'qualified_acks': qualified_acks, 'floor_writes': counts['floor_write'],
            'ack_to_write_cycles_sum': sum(frame_latency),
            'ack_to_write_cycles_max': max(frame_latency, default=0),
        })
        elapsed += period
    if groups or not cadence:
        raise ValueError('phase event outside sampled cadence frames or empty cadence')

    def describe(samples):
        if not samples:
            return None
        return {
            'frames': len(samples),
            'raster_acks': sum(s['raster_acks'] for s in samples),
            'qualified_acks': sum(s['qualified_acks'] for s in samples),
            'floor_writes': sum(s['floor_writes'] for s in samples),
            'median_partial_irq_cycles_per_frame': median(s['ack_to_write_cycles_sum'] for s in samples),
            'max_partial_irq_cycles_per_frame': max(s['ack_to_write_cycles_sum'] for s in samples),
            'max_single_ack_to_write_cycles': max(s['ack_to_write_cycles_max'] for s in samples),
        }

    def top_latency(samples):
        ranked = sorted(samples.items(), key=lambda item: (-sum(item[1]), item[0]))[:10]
        return [{'pc': pc, 'writes': len(values), 'cycles_sum': sum(values),
                 'median_cycles': median(values), 'max_cycles': max(values)}
                for pc, values in ranked]

    return {
        'event_count': len(events), 'frames': len(cadence),
        'updated': describe([s for s in intervals if not s['missed']]),
        'missed': describe([s for s in intervals if s['missed']]),
        'missed_state_pairs': dict(missed_context),
        'qualified_ack_interrupted_pc_top10': dict(ack_context.most_common(10)),
        'missed_qualified_ack_interrupted_pc_top10': dict(missed_ack_context.most_common(10)),
        'qualified_ack_to_floor_write_top10_by_cycles': top_latency(latency_by_pc),
        'missed_ack_frame_to_floor_write_top10_by_cycles': top_latency(missed_latency_by_pc),
        'max_update_interval_cycles': max(update_intervals, default=None),
        'note': 'ACK-to-floor-write cycles are partial intervals, not full IRQ CPU occupancy; '
                'a cross-frame interval is charged to its write frame.',
    }
