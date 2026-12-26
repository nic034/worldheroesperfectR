#!/usr/bin/env python3
"""Run and compare complete Death Match decor/floor matrices on compact IPS sets.

Default: all eight arenas × AES/MVS × Standard/Turbo, start frame 2300.
A complete measured failure is retained, not retried or erased. Comparison
allows an already-failing baseline only when it does not worsen; it never
allows a missing/incomplete case. Strict release also requires the full grid,
clean candidate assertions and unchanged image/VRAM checkpoints. No ROM data
is written to the report.
"""

import argparse
import concurrent.futures
import hashlib
import itertools
import json
from pathlib import Path
import re
import shutil
import subprocess
import time
from zipfile import ZipFile

import test_modes as tm

PROFILES = {'aes': 'unibios40', 'neogeo': 'euro'}
SPEEDS = ('standard', 'turbo')
STAGES = tuple(f'{stage:02x}' for stage in range(0x15, 0x1d))
MARKER_FIELDS = {
    'RASTER': ('samples', 'skipped', 'error_gt2', 'max_px', 'bad_frames_gt8',
               'a6_ne_108000', 'outside_table', 'outside_table_writes'),
    'RASTER_VRAM': ('next_address', 'next_data', 'bad_resumes'),
    'RASTER_TIMING': ('timer_reload', 'max_ack_to_write'),
    'RASTER_COVERAGE': ('measured_frames', 'unmeasured_samples'),
    'RASTER_PAIRED': ('rows',),  # Omitted by the observer when there are no paired rows.
    'RASTER_PALETTE': ('reserved_attr_writes',),
}
REQUIRED_MARKERS = set(MARKER_FIELDS) - {'RASTER_PAIRED'}
DECOR_FIELDS = ('active', 'speed_frames', 'foreground', 'traps', 'offscreen', 'pool', 'raster_lines', 'cage')
FLOOR_FIELDS = ('samples', 'max_px', 'bad_frames_gt8', 'outside_table_writes', 'measured_frames')
SCHEMA = 1


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def atomic_json(path, value):
    path = Path(path)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')
    tmp.replace(path)


def key(case):
    return tuple(case[field] for field in ('system', 'speed', 'stage', 'start'))


def valid_task(task):
    return (len(task) == 4 and task[0] in PROFILES and task[1] in SPEEDS
            and task[2] in STAGES and type(task[3]) is int and task[3] > 0)


def capture_names(stage):
    return {f'decor_{stage}-details_{index}.{suffix}'
            for index in range(1, 4) for suffix in ('png', 'bin', 'txt')}


def parse_marker(lines, marker):
    """Strictly parse one marker, rejecting duplicate, malformed and extra fields."""
    matches = [line.strip() for line in lines if line.startswith(marker + ' ')]
    if len(matches) != 1:
        return None
    tokens = matches[0].split()[1:]
    result = {}
    for token in tokens:
        match = re.fullmatch(r'([a-zA-Z0-9_]+)=(\S+)', token)
        if match is None or match[1] in result:
            return None
        value = match[2]
        if match[1] == 'timer_reload':
            if re.fullmatch(r'[0-9a-f]{4}(,[0-9a-f]{4})*', value) is None:
                return None
        else:
            if re.fullmatch(r'[0-9]+', value) is None:
                return None
            value = int(value)
        result[match[1]] = value
    return result if set(result) == set(MARKER_FIELDS[marker]) else None


def parse_verdict(lines, prefix, pattern):
    matches = [line.strip() for line in lines if line.startswith(prefix + ' ')]
    return re.fullmatch(pattern, matches[0]) if len(matches) == 1 else None


def positive_ints(fields, expected):
    return (isinstance(fields, dict) and set(fields) == set(expected)
            and all(type(value) is int and value >= 0 for value in fields.values()))


def validate_case(case):
    """Revalidate serialized evidence; never trust a `complete: true` flag alone."""
    errors = []
    task = key(case)
    if not valid_task(task) or case.get('bios') != PROFILES.get(task[0]):
        return ['invalid profile']
    stage = task[2]
    if case.get('execution', {}).get('returncode') != 0 or case.get('execution', {}).get('error') is not None:
        errors.append('MAME did not complete successfully')
    if case.get('parse_errors'):
        errors.extend(case['parse_errors'])
    decor = case.get('decor_metrics')
    floor = case.get('floor_metrics')
    markers = case.get('markers')
    if not positive_ints(decor, DECOR_FIELDS):
        errors.append('missing/malformed decor metrics')
    if not isinstance(floor, dict) or set(floor) != set(FLOOR_FIELDS) | {'status'} or not positive_ints(
            {k: v for k, v in floor.items() if k != 'status'}, FLOOR_FIELDS) or floor['status'] not in ('PASS', 'FAIL'):
        errors.append('missing/malformed floor metrics')
    if not isinstance(markers, dict) or not REQUIRED_MARKERS <= set(markers) <= set(MARKER_FIELDS):
        errors.append('missing/unknown diagnostic markers')
    else:
        for name, fields in markers.items():
            expected = MARKER_FIELDS[name]
            if name == 'RASTER_TIMING':
                ok = (isinstance(fields, dict) and set(fields) == set(expected)
                      and isinstance(fields['timer_reload'], str)
                      and re.fullmatch(r'[0-9a-f]{4}(,[0-9a-f]{4})*', fields['timer_reload']) is not None
                      and type(fields['max_ack_to_write']) is int and fields['max_ack_to_write'] >= 0)
            else:
                ok = positive_ints(fields, expected)
            if not ok:
                errors.append(f'malformed {name} marker')
    if case.get('decor_status') not in ('PASS', 'FAIL') or case.get('raster_status') not in ('PASS', 'FAIL') or case.get('reset') not in (0, 1):
        errors.append('missing/malformed verdict or reset status')
    captures = case.get('captures')
    if (not isinstance(captures, dict) or set(captures) != capture_names(stage)
            or any(not isinstance(digest, str) or re.fullmatch('[0-9a-f]{64}', digest) is None for digest in captures.values())):
        errors.append('missing/malformed checkpoints')
    if errors:
        return errors

    raster, coverage = markers['RASTER'], markers['RASTER_COVERAGE']
    vram, palette, timing = markers['RASTER_VRAM'], markers['RASTER_PALETTE'], markers['RASTER_TIMING']
    if any(floor[m] != raster[m] for m in FLOOR_FIELDS if m != 'measured_frames') or floor['measured_frames'] != coverage['measured_frames']:
        errors.append('floor summary contradicts raw observations')
    if (decor['active'] != 1021 or decor['speed_frames'] != decor['active']
            or decor['cage'] > decor['active'] or not 900 <= floor['measured_frames'] <= decor['active']
            or floor['samples'] < floor['measured_frames'] or decor['raster_lines'] == 0
            or vram['next_address'] + vram['next_data'] == 0):
        errors.append('insufficient active/observed coverage')
    if (floor['max_px'] > 256 or (floor['max_px'] > 8) != (floor['bad_frames_gt8'] > 0)
            or floor['bad_frames_gt8'] > floor['measured_frames']
            or raster['error_gt2'] > raster['samples'] or raster['skipped'] > raster['samples']
            or raster['outside_table_writes'] > raster['outside_table'] or vram['bad_resumes'] > vram['next_data']):
        errors.append('contradictory observation counts')
    paired = markers.get('RASTER_PAIRED', {}).get('rows', 0)
    if 2 * paired > raster['samples'] or ('0301' in timing['timer_reload'].split(',') and paired == 0):
        errors.append('inconsistent/missing paired-floor coverage')
    decor_ok = (decor['foreground'] == 0 and decor['traps'] == 0 and decor['pool'] <= 100
                and (stage != '1c' or decor['cage'] >= decor['active'] - 60))
    raster_ok = (case['reset'] == 0 and raster['a6_ne_108000'] == 0
                 and vram['bad_resumes'] == 0 and palette['reserved_attr_writes'] == 0)
    floor_ok = raster_ok and floor['bad_frames_gt8'] == 0 and floor['outside_table_writes'] == 0
    expected = ('PASS' if decor_ok else 'FAIL', 'PASS' if raster_ok else 'FAIL', 'PASS' if floor_ok else 'FAIL')
    observed = (case['decor_status'], case['raster_status'], floor['status'])
    if expected != observed or case.get('status') != ('PASS' if all(x == 'PASS' for x in expected) else 'FAIL'):
        errors.append('verdict contradicts measured assertions')
    return errors


def collect_case(task, directory, execution, error):
    """Collect actual MAME log and checkpoint evidence without inventing defaults."""
    system, speed, stage, start = task
    name = f'decor_{stage}'
    case = dict(system=system, bios=PROFILES[system], speed=speed, stage=stage, start=start,
                status='PASS' if error is None else 'FAIL', error=error, execution=execution,
                markers={}, captures={}, path=directory.name, parse_errors=[])
    log = directory / f'{name}.log'
    lines = log.read_text(encoding='utf-8', errors='replace').splitlines() if log.is_file() else []
    if any('[LUA ERROR]' in line for line in lines):
        case['parse_errors'].append('Lua execution error')
    if error != tm.scenario_result(name, lines, background_speed=speed, packed_palettes=True):
        case['parse_errors'].append('runner verdict differs from saved log')
    case['decor_metrics'] = tm.decor_metrics(name, lines, speed)
    case['floor_metrics'] = tm.floor_metrics(name, lines)
    for marker in MARKER_FIELDS:
        parsed = parse_marker(lines, marker)
        if parsed is not None:
            case['markers'][marker] = parsed
        elif marker in REQUIRED_MARKERS or any(line.startswith(marker + ' ') for line in lines):
            case['parse_errors'].append(f'missing/duplicate/malformed {marker}')
    decor = parse_verdict(lines, 'WHPR_RESULT', rf'WHPR_RESULT {name} (PASS|FAIL)')
    raster = parse_verdict(lines, 'RASTER_RESULT', rf'RASTER_RESULT (PASS|FAIL) stage={stage} reset=([01])')
    case.update(decor_status=decor[1] if decor else None, raster_status=raster[1] if raster else None,
                reset=int(raster[2]) if raster else None)
    for filename in sorted(capture_names(stage)):
        path = directory / filename
        if path.is_file() and path.stat().st_size:
            case['captures'][filename] = sha(path)
    case['integrity_errors'] = validate_case(case)
    case['complete'] = not case['integrity_errors']
    return case


def run_one(task, args, executable, raster_pc, output):
    system, speed, stage, start = task
    directory = output / f'{system}_{speed}_{stage}_{start}'
    directory.mkdir()
    t0 = time.monotonic()
    execution = {}
    error = tm.run_scenario(f'decor_{stage}', executable, f'{args.rom};{args.bios}', directory,
                            args.timeout, raster_pc, hashpath=args.rom, system=system, bios=PROFILES[system],
                            stage_banks=tm.COMPACT_STAGE_BANKS, extra_env={'T': start}, execution=execution,
                            background_speed=speed, packed_palettes=True)
    case = collect_case(task, directory, execution, error)
    case['seconds'] = round(time.monotonic() - t0, 3)
    atomic_json(directory / 'result.json', case)
    return case


def run(args):
    executable = shutil.which(args.mame)
    if not executable:
        raise ValueError(f'MAME not found: {args.mame}')
    executable = str(Path(executable).resolve())
    args.rom = Path(args.rom).expanduser().resolve()
    args.bios = Path(args.bios).expanduser().resolve()
    output = Path(args.output).expanduser().resolve()
    archive = args.rom / 'whpdm.zip'
    with ZipFile(archive) as chips:
        if chips.getinfo('whpr-p1.p1').file_size + chips.getinfo('whpr-p2.p2').file_size != 0x800000:
            raise ValueError('Expected a compact 8 MiB PROM')
    raster_pc = tm.raster_write_pc([args.rom])
    tasks = list(itertools.product(args.system, args.speed, args.stage, args.start))
    if not tasks or any(not valid_task(task) for task in tasks) or len(tasks) != len(set(tasks)):
        raise ValueError('Invalid or duplicate matrix cases')
    scripts = Path(tm.__file__).resolve().parent
    result = dict(schema=SCHEMA, rom_zip_sha256=sha(archive), hash_xml_sha256=sha(args.rom / 'neogeo.xml'),
                  mame_version=subprocess.check_output([executable, '-version'], text=True, timeout=30).strip(),
                  mame_sha256=sha(executable), raster_pc=f'{raster_pc:06x}',
                  bios_sha256={system: sha(args.bios / f'{system}.zip') for system in args.system},
                  probe_sha256={name: sha(scripts / name) for name in ('test_modes.py', 'drive.lua', 'bgcheck.lua', 'raster_detail.lua')},
                  tasks=[list(task) for task in tasks], cases=[])
    # Never overwrite previously acquired evidence.
    output.mkdir(parents=True, exist_ok=False)
    report = output / 'summary.json'
    atomic_json(report, result)
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = {pool.submit(run_one, task, args, executable, raster_pc, output): task for task in tasks}
        for future in concurrent.futures.as_completed(futures):
            task = futures[future]
            try:
                case = future.result()
            except Exception as exc:
                case = dict(zip(('system', 'speed', 'stage', 'start'), task), status='FAIL', complete=False,
                            error=repr(exc), integrity_errors=[f'runner error: {exc}'])
            result['cases'].append(case)
            result['cases'].sort(key=lambda case: tasks.index(key(case)))
            atomic_json(report, result)
            print(f"{len(result['cases']):02}/{len(tasks)} {' '.join(map(str, task))}: "
                  f"{case['status']} complete={case['complete']} floor={case.get('floor_metrics')} "
                  f"integrity={case['integrity_errors']}", flush=True)
    return 2 if any(not c['complete'] for c in result['cases']) else int(any(c['status'] != 'PASS' for c in result['cases']))


def indexed_cases(report):
    """Reject dropped/duplicated tasks and results, including the same omission on both sides."""
    if report.get('schema') != SCHEMA:
        raise ValueError('Unsupported report schema')
    tasks = [tuple(task) for task in report['tasks']]
    if not tasks or any(not valid_task(task) for task in tasks) or len(tasks) != len(set(tasks)):
        raise ValueError('Invalid or duplicate requested tasks')
    cases = report['cases']
    by_key = {key(case): case for case in cases}
    if len(by_key) != len(cases) or set(by_key) != set(tasks):
        raise ValueError('Missing, duplicate or unrequested case results')
    for task, case in by_key.items():
        errors = validate_case(case)
        if case.get('complete') is not True or errors:
            raise ValueError(f'Incomplete case {task}: {errors or case.get("integrity_errors")}')
    return by_key


def compare_reports(baseline, candidate):
    old, new = indexed_cases(baseline), indexed_cases(candidate)
    if set(old) != set(new):
        raise ValueError('Requested matrix cases differ')
    for field in ('mame_version', 'mame_sha256', 'bios_sha256', 'probe_sha256'):
        if not baseline.get(field) or baseline[field] != candidate.get(field):
            raise ValueError(f'Fixture mismatch: {field}')
    rows = []
    for task, before in sorted(old.items()):
        after = new[task]
        row = dict(zip(('system', 'speed', 'stage', 'start'), task), flags=[], status=[before['status'], after['status']])
        row['floor'] = {field: [before['floor_metrics'][field], after['floor_metrics'][field]] for field in FLOOR_FIELDS}
        row['decor'] = {field: [before['decor_metrics'][field], after['decor_metrics'][field]] for field in DECOR_FIELDS}
        row['markers'] = {marker: [before['markers'].get(marker), after['markers'].get(marker)] for marker in MARKER_FIELDS}
        flags = row['flags']
        if before['status'] == 'PASS' and after['status'] != 'PASS':
            flags.append('new_failure')
        for field in ('max_px', 'bad_frames_gt8', 'outside_table_writes'):
            a, b = row['floor'][field]
            if b > a:
                flags.append(field + '_increase')
        if row['floor']['measured_frames'][1] < row['floor']['measured_frames'][0]:
            flags.append('measured_frames_decrease')
        for field in ('foreground', 'traps', 'offscreen'):
            a, b = row['decor'][field]
            if b > a:
                flags.append(field + '_increase')
        for marker, field in (('RASTER', 'a6_ne_108000'), ('RASTER_VRAM', 'bad_resumes'),
                              ('RASTER_PALETTE', 'reserved_attr_writes')):
            a, b = row['markers'][marker]
            if b[field] > a[field]:
                flags.append(field + '_increase')
        if after['reset'] > before['reset']:
            flags.append('reset_increase')
        before_timing, after_timing = row['markers']['RASTER_TIMING']
        if after_timing['max_ack_to_write'] > before_timing['max_ack_to_write']:
            flags.append('max_ack_to_write_increase')
        if after_timing['timer_reload'] != before_timing['timer_reload']:
            flags.append('timer_reload_change')
        # The number of sampled scanlines depends on interrupt timing. Report
        # skipped/over-2-pixel samples and all timing/coverage counts, but don't
        # equate a change in those diagnostics with an over-8-pixel failure.
        captures = before['captures']
        images = [name for name in captures if name.endswith('.png')]
        row['capture_matches'] = [sum(captures[n] == after['captures'][n] for n in captures), len(captures)]
        row['image_matches'] = [sum(captures[n] == after['captures'][n] for n in images), len(images)]
        # A changed PNG can be a legitimate correction or a new visual fault.
        # Preserve its exact identity for independent review; numeric metrics
        # alone cannot certify that an altered screenshot is acceptable.
        row['image_changes'] = [{'capture': n, 'before': captures[n], 'after': after['captures'][n]}
                                for n in sorted(images) if captures[n] != after['captures'][n]]
        row['vram_changes'] = [{'capture': n, 'before': captures[n], 'after': after['captures'][n]}
                               for n in sorted(captures) if n.endswith('.bin') and captures[n] != after['captures'][n]]
        row['identical_diagnostics_and_captures'] = (before['floor_metrics'] == after['floor_metrics'] and
            before['decor_metrics'] == after['decor_metrics'] and before['markers'] == after['markers'] and
            before['captures'] == after['captures'] and before['reset'] == after['reset'])
        rows.append(row)
    full_default=set(old) == set(itertools.product(PROFILES, SPEEDS, STAGES, [2300]))
    candidate_failures=sum(row['status'][1] == 'FAIL' for row in rows)
    regressions=sum(bool(row['flags']) for row in rows)
    image_changes=sum(len(row['image_changes']) for row in rows)
    vram_changes=sum(len(row['vram_changes']) for row in rows)
    failures=[]
    if not full_default: failures.append('full 32-case default matrix missing')
    if candidate_failures: failures.append('candidate arena assertions failed')
    if regressions: failures.append('numeric regressions remain')
    if image_changes: failures.append('changed PNGs require independent visual review')
    if vram_changes: failures.append('changed VRAM checkpoints require independent visual review')
    return dict(schema=SCHEMA, baseline=baseline['rom_zip_sha256'], candidate=candidate['rom_zip_sha256'],
                cases=len(rows), full_default_matrix=full_default,
                baseline_failures=sum(row['status'][0] == 'FAIL' for row in rows),
                candidate_failures=candidate_failures,
                regressions=regressions, image_changed_cases=sum(bool(row['image_changes']) for row in rows),
                image_changes=image_changes, vram_changes=vram_changes,
                strict_visual_release={'pass':not failures,'failures':failures}, rows=rows)


def verify_checkpoint_files(directory, report):
    """Strict CLI releases require actual captured evidence, not just hashes."""
    for task, case in indexed_cases(report).items():
        folder = Path(directory) / '_'.join(map(str, task))
        for filename, digest in case['captures'].items():
            file = folder / filename
            if not file.is_file() or file.stat().st_size == 0 or sha(file) != digest:
                raise ValueError(f'Missing or changed checkpoint file: {file}')


def compare(args):
    before = json.loads((Path(args.baseline) / 'summary.json').read_text(encoding='utf-8'))
    after = json.loads((Path(args.candidate) / 'summary.json').read_text(encoding='utf-8'))
    report = compare_reports(before, after)
    if args.strict_release:
        verify_checkpoint_files(args.baseline, before)
        verify_checkpoint_files(args.candidate, after)
    output = Path(args.output)
    if output.exists():
        raise ValueError(f'Refusing to overwrite {output}')
    atomic_json(output, report)
    for row in report['rows']:
        print(f"{key(row)} {row['status']} peak={row['floor']['max_px']} bad={row['floor']['bad_frames_gt8']} "
              f"PNG={row['image_matches']} flags={row['flags']}")
    print(f"{report['cases']} complete cases; failures {report['baseline_failures']}→{report['candidate_failures']}; "
          f"{report['regressions']} regressions; full default matrix={report['full_default_matrix']}")
    print(f"{report['image_changes']} changed PNGs in {report['image_changed_cases']} cases; "
          f"{report['vram_changes']} changed VRAM checkpoints; "
          f"strict visual release={'PASS' if report['strict_visual_release']['pass'] else 'BLOCKED'}")
    for failure in report['strict_visual_release']['failures']:
        print('Visual release:',failure)
    return int(not report['strict_visual_release']['pass'] if args.strict_release else report['regressions'] > 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    runner = commands.add_parser('run', help='acquire real MAME results')
    runner.add_argument('--mame', default='mame')
    runner.add_argument('--rom', required=True, help='directory containing compact whpdm.zip and matching neogeo.xml')
    runner.add_argument('--bios', required=True, help='directory containing selected MAME BIOS ZIPs')
    runner.add_argument('--output', required=True, help='new output directory')
    runner.add_argument('--jobs', type=int, default=3)
    runner.add_argument('--timeout', type=float, default=240)
    runner.add_argument('--start', type=int, action='append')
    runner.add_argument('--stage', choices=STAGES, action='append')
    runner.add_argument('--speed', choices=SPEEDS, action='append')
    runner.add_argument('--system', choices=PROFILES, action='append')
    comp = commands.add_parser('compare', help='compare two complete, identically configured matrices')
    comp.add_argument('--baseline', required=True)
    comp.add_argument('--candidate', required=True)
    comp.add_argument('--output', required=True, help='new JSON comparison file')
    comp.add_argument('--strict-release', action='store_true', help='fail closed on incomplete default matrix, candidate assertion failures, numeric regressions or changed/missing PNG and VRAM checkpoints requiring review')
    args = parser.parse_args()
    try:
        if args.command == 'compare':
            return compare(args)
        args.start = args.start or [2300]
        args.stage = args.stage or STAGES
        args.speed = args.speed or SPEEDS
        args.system = args.system or list(PROFILES)
        if args.jobs <= 0 or not 0 < args.timeout < float('inf'):
            raise ValueError('--jobs and --timeout must be positive and finite')
        return run(args)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
