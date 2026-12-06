#!/usr/bin/env python3
"""Audit the WHP R C-ROM layout and replay Death Match under MAME."""

import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import tempfile
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
MIB = 1 << 20
TILE_BYTES = 128
HALF = 32 * MIB
BIT18 = 0x40000
BANKS = {0x15: 2, 0x16: 3, 0x17: 4, 0x18: 5, 0x19: 6, 0x1A: 7, 0x1B: 6, 0x1C: 2}
TRAPS = (0x16, 0x17, 0x18, 0x19, 0x1A)
RELOCATIONS = ((0x40000, 0x48000, 0x28000), (0x48000, 0x50000, 0x38000), (0x50400, 0x58000, 0x18400))
VARIANTS = ('reference', 'reference_alias', 'c32', 'c32_alias')
RESULT = re.compile(r'^WHPR_CROM\s+(PASS|FAIL)(?:\s.*)?$', re.MULTILINE)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load_neo(path):
    data = path.read_bytes()
    if len(data) < 4096 or data[:4] != b'NEO\x01':
        raise ValueError(f'{path.name} : fichier .neo v1 attendu')
    sizes = struct.unpack_from('<6I', data, 4)
    if sizes[0] not in (8 * MIB, 9 * MIB) or sizes[1:5] != (0x20000, 0x40000, 8 * MIB, 0) or sizes[5] not in (HALF, 2 * HALF):
        raise ValueError(f'{path.name} : en-tête WHP R avec C de 32 ou 64 Mio attendu')
    if len(data) != 4096 + sum(sizes):
        raise ValueError(f'{path.name} : taille différente de celle déclarée dans l’en-tête')
    return data, data[-sizes[5]:]


def tile_bytes(rom, tile):
    return rom[tile * TILE_BYTES:(tile + 1) * TILE_BYTES]


def span(start, end):
    return slice(start * TILE_BYTES, end * TILE_BYTES)


def write_csv(path, columns, rows):
    with path.open('w', encoding='utf-8', newline='') as file:
        writer = csv.writer(file)
        writer.writerow(columns)
        writer.writerows(rows)


def audit_binary(out, inputs):
    original, old_c = inputs['reference']
    updated, new_c = inputs['c32']
    program_size = struct.unpack_from('<I', original, 4)[0]
    if len(old_c) != 2 * HALF:
        raise ValueError('La référence doit fournir les 64 Mio de C-ROM avant la relocalisation')
    expected = bytearray(old_c[:HALF])
    checks = {}
    for first, last, target in RELOCATIONS:
        dest = span(target, target + last - first)
        checks[f'zone_libre_{target:05x}'] = not any(expected[dest])
        checks[f'copie_{first:05x}_{last - 1:05x}'] = new_c[dest] == old_c[span(first, last)]
        expected[dest] = old_c[span(first, last)]
    checks['tuiles_transparentes_source_50000_503ff'] = not any(old_c[span(0x50000, 0x50400)])
    blank = 0x18240 if program_size == 8 * MIB else 0x28200
    checks['tuiles_transparentes_destination'] = not any(new_c[span(blank, blank+8)])
    checks['ensemble_C_sous_32_Mio'] = expected == new_c[:HALF]
    checks['ancien_C_superieur_preserve_ou_absent'] = len(new_c) == HALF or old_c[HALF:] == new_c[HALF:]
    checks['P1_S_M_V_identiques'] = (struct.unpack_from('<I', updated, 4)[0] == program_size
                                  and original[4096:4096 + 2 * MIB] == updated[4096:4096 + 2 * MIB]
                                  and original[4096 + program_size:-len(old_c)] == updated[4096 + program_size:-len(new_c)])
    lanes = []
    pages = []
    for name, (_, data) in inputs.items():
        for start in range(0, len(data), 8 * MIB):
            pair = data[start:start + 8 * MIB]
            for lane in range(2):
                chip = pair[lane::2]
                lanes.append((name, f'C{start // (4 * MIB) + lane + 1}', f'{start + lane:08x}', len(chip),
                              f'{zlib.crc32(chip):08x}', digest(chip)))
        for offset in range(0, len(data), 256 * TILE_BYTES):
            page = data[offset:offset + 256 * TILE_BYTES]
            occupied = sum(any(page[i:i + TILE_BYTES]) for i in range(0, len(page), TILE_BYTES))
            start = offset // TILE_BYTES
            pages.append((name, f'{start:05x}', f'{start + 255:05x}', occupied, digest(page)))
    write_csv(out / 'rom_c.csv', ('version', 'puce', 'offset_octet', 'octets', 'crc32', 'sha256'), lanes)
    write_csv(out / 'pages_c.csv', ('version', 'premiere_tuile', 'derniere_tuile', 'tuiles_non_nulles', 'sha256'), pages)
    return checks


def sprite_rom(crom, alias):
    return crom[:HALF] * 2 if alias else crom


def mame_set(directory, data, crom):
    directory.mkdir()
    root = ET.Element('softwarelist', name='neogeo', description='WHP R C-ROM bench')
    software = ET.SubElement(root, 'software', name='whpdm')
    for key, value in (('description', 'World Heroes Perfect R'), ('year', '1995'), ('publisher', 'ADK')):
        ET.SubElement(software, key).text = value
    for key in ('release', 'compatibility'):
        ET.SubElement(software, 'sharedfeat', name=key, value='MVS,AES')
    part = ET.SubElement(software, 'part', name='cart', interface='neo_cart')
    ET.SubElement(part, 'feature', name='slot', value='rom')
    program_size = struct.unpack_from('<I', data, 4)[0]
    memory = memoryview(data)[4096:]
    specifications = (
        ('maincpu', program_size, [('p1', 0, 2 * MIB), ('p2', 2 * MIB, program_size - 2 * MIB)], 'load16_word_swap'),
        ('fixed', 0x20000, [('s1', 0, 0x20000)], None),
        ('audiocpu', 0x40000, [('m1', 0, 0x40000)], None),
        ('ymsnd:adpcma', 8 * MIB, [(f'v{i + 1}', i * 2 * MIB, 2 * MIB) for i in range(4)], None),
        ('sprites', len(crom), [(f'c{i + 1}', (i // 2) * 8 * MIB + i % 2, 4 * MIB)
                                for i in range(len(crom) // (4 * MIB))], 'load16_byte'),
    )
    with zipfile.ZipFile(directory / 'whpdm.zip', 'x', zipfile.ZIP_DEFLATED, compresslevel=2) as archive:
        pos = 0
        for name, size, chips, flag in specifications:
            area = ET.SubElement(part, 'dataarea', name=name, size=hex(size))
            if name == 'maincpu':
                area.attrib.update(width='16', endianness='big')
            block = crom if name == 'sprites' else memory[pos:pos + size]
            for chip, start, length in chips:
                payload = block[start:start + length * 2:2] if name == 'sprites' else bytes(block[start:start + length])
                filename = f'whpr-{chip}.{chip}'
                attributes = {'name': filename, 'size': hex(length), 'offset': hex(start),
                              'crc': f'{zlib.crc32(payload):08x}', 'sha1': hashlib.sha1(payload).hexdigest()}
                if flag:
                    attributes['loadflag'] = flag
                ET.SubElement(area, 'rom', attributes)
                archive.writestr(filename, payload)
            pos += size
    ET.indent(root)
    (directory / 'neogeo.xml').write_bytes(
        b'<?xml version="1.0"?>\n<!DOCTYPE softwarelist SYSTEM "softwarelist.dtd">\n'
        + ET.tostring(root, encoding='utf-8') + b'\n'
    )


def scenarios(args):
    names = {f'arene-{stage:02x}': ('arena', stage) for stage in args.stage}
    if args.extended:
        names.update({f'piege-{stage:02x}': ('trap', stage) for stage in TRAPS if stage in args.stage})
        if args.system == 'aes':
            save_stage = 0x16 if 0x16 in args.stage else args.stage[0]
            names.update({'tirage-2j': ('toss', None), 'sauvegarde': ('card', save_stage)})
    return names


def run_mame(args, path, rom, variant, label, scenario, stage, *, program=None):
    path.mkdir(parents=True)
    model = ['aes', '-bios', args.bios, '-cart', 'whpdm'] if args.system == 'aes' else ['neogeo', '-bios', args.bios, 'whpdm']
    command = [args.mame, *model, '-rompath', f'{rom};{args.bios_dir}', '-hashpath', str(rom), '-noreadconfig',
               '-noautosave', '-skip_gameinfo', '-video', 'none', '-sound', 'none', '-nothrottle', '-autoboot_delay', '0',
               '-autoboot_script', str(HERE / 'drive.lua'), '-cfg_directory', 'cfg', '-nvram_directory', 'nvram',
               '-seconds_to_run', '170' if scenario == 'card' else '106']
    if scenario == 'card':
        (path / 'test.neo').write_bytes(bytes(2048))
        command.extend(['-memcard', str(path / 'test.neo')])
    env = dict(os.environ, DRIVE_SCRIPT=str(HERE / 'crom_deathmatch.lua'), WHPR_CROM_SCRIPTS=str(HERE),
               WHPR_CROM_OUT=str(path), WHPR_CROM_CASE=scenario, WHPR_CROM_SAMPLE=str(args.sample_every),
               WHPR_CROM_SELECT_DELAY=str(args.select_delay),
               S=f'{stage:02x}' if stage is not None else '15', T='2600', GAME='whp', CASE='toss', D='7', TAG='crom')
    env.pop('TILES', None)
    if program is not None:
        env['WHPR_CROM_PROGRAM'] = str(program)
        env['WHPR_CROM_COMPACT'] = '1' if program.stat().st_size == 8 * MIB else '0'
    log = path / 'mame.log'
    with log.open('wb') as stream:
        try:
            result = subprocess.run(command, cwd=path, env=env, stdout=stream, stderr=subprocess.STDOUT,
                                    timeout=args.timeout, check=False)
        except subprocess.TimeoutExpired:
            return {'case': label, 'variant': variant, 'success': False, 'error': 'délai MAME dépassé'}
    text = log.read_text(encoding='utf-8', errors='replace')
    if result.returncode:
        error = f'arrêt MAME (code {result.returncode})'
    elif '[LUA ERROR]' in text or 'WRONG CHECKSUMS' in text or RESULT.findall(text) != ['PASS']:
        error = 'voir mame.log'
    else:
        error = None
    if scenario == 'toss' and 'WHPR_RESULT crom PASS' not in text:
        error = error or 'tirage 2J non confirmé'
    frames = {}
    for raw in sorted(path.glob('*.rgb')):
        frames[raw.stem] = digest(raw.read_bytes())
        raw.unlink()
    phases = {}
    tileuses = path / 'scb1.tsv'
    if tileuses.exists():
        with tileuses.open(encoding='utf-8', newline='') as stream:
            for row in csv.DictReader(stream, delimiter='\t'):
                entry = phases.setdefault(row['phase'], {'tiles': set(), 'high': set(), 'references': 0})
                tile = int(row['tile'], 16)
                entry['tiles'].add(tile)
                if tile & BIT18:
                    entry['high'].add(tile)
                entry['references'] += int(row['occurrences'])
    for entry in phases.values():
        for key in ('tiles', 'high'):
            entry[key] = sorted(entry[key])
    checksums = {name: digest((path / name).read_bytes()) for name in ('scb1.tsv', 'placement.tsv') if (path / name).exists()}
    error = error or ('captures ou traces manquantes' if not frames or not phases else None)
    return {'case': label, 'variant': variant, 'success': error is None,
            'error': error, 'frames': frames, 'phases': phases,
            'traces': checksums, 'demarrage_incomplet': 'CROM_ERROR mode-select' in text and not phases}


def run_scenario(args, out, rom, variant, label, scenario, stage, program):
    path = out / 'scenarios' / label / variant
    result = run_mame(args, path, rom, variant, label, scenario, stage, program=program)
    for retry in range(1, 3):
        if not result.get('demarrage_incomplet'):
            break
        path.rename(path.with_name(f'{path.name}-demarrage-incomplet-{retry}'))
        result = run_mame(args, path, rom, variant, label, scenario, stage, program=program)
        result['relance'] = retry
    return result


def collect(out, runs, inputs):
    comparisons = []
    by_case = {}
    for run in runs:
        by_case.setdefault(run['case'], {})[run['variant']] = run
    for case, versions in by_case.items():
        for left, right in (('reference', 'reference_alias'), ('reference', 'c32'), ('c32', 'c32_alias')):
            a = versions[left].get('frames', {})
            b = versions[right].get('frames', {})
            for capture in sorted(a.keys() | b.keys()):
                comparisons.append((case, left, right, capture, a.get(capture, ''), b.get(capture, ''),
                                    'absent' if capture not in a or capture not in b else 'egal' if a[capture] == b[capture] else 'different'))
    write_csv(out / 'captures.csv', ('scenario', 'version_a', 'version_b', 'image', 'sha256_a', 'sha256_b', 'resultat'), comparisons)
    usage = []
    issues = []
    for run in runs:
        variant = run['variant']
        source = inputs['reference' if variant.startswith('reference') else 'c32'][1]
        for phase, observed in run.get('phases', {}).items():
            active = observed['tiles']
            blank = above = changed = outside = 0
            for tile in active:
                effective = tile & ~BIT18 if variant.endswith('_alias') or len(source) == HALF else tile
                graphics = tile_bytes(source, effective)
                blank += bool(graphics) and not any(graphics)
                above += bool(tile & BIT18)
                outside += not graphics
                changed += variant.endswith('_alias') and tile_bytes(source, tile) != graphics
                if (tile & BIT18 and variant.startswith('c32')) or not graphics:
                    issues.append((run['case'], variant, phase, f'{tile:05x}', f'{effective:05x}', 'bit_18' if graphics else 'hors_C'))
            usage.append((run['case'], variant, phase, len(active), above, blank, changed, outside, observed['references']))
    write_csv(out / 'couverture.csv', ('scenario', 'version', 'phase', 'tuiles_distinctes', 'tuiles_bit18', 'tuiles_nulles',
                                    'tuiles_changees_par_alias', 'tuiles_hors_C', 'references_echantillonnees'), usage)
    write_csv(out / 'adresses_a_examiner.csv', ('scenario', 'version', 'phase', 'tuile', 'tuile_effective', 'motif'), issues)
    return comparisons, issues


def md_report(out, args, fingerprints, checks, runs, comparisons, issues):
    selected = [r for r in comparisons if r[1:3] == ('c32', 'c32_alias')]
    before = [r for r in comparisons if r[1:3] == ('reference', 'reference_alias') and r[-1] == 'different']
    base = [r for r in comparisons if r[1:3] == ('reference', 'c32') and r[-1] != 'egal']
    failed = [f"{r['case']}/{r['variant']}" for r in runs if not r['success']]
    count_equal = sum(r[-1] == 'egal' for r in selected)
    alias = {r['case']: r for r in runs if r['variant'] == 'c32_alias'}
    equal_traces = sum(bool(r.get('traces')) and r['traces'] == alias[r['case']].get('traces')
                       for r in runs if r['variant'] == 'c32')
    passed = all(checks.values()) and not failed and not issues and count_equal == len(selected) and equal_traces == len(alias)
    mode = ('Audit statique.' if args.static else
            f"MAME `{args.system.upper()}`. Relevés SCB1 tous les {args.sample_every} VBL et aux captures.")
    lines = ['# Banc ROM C — WHP R Death Match', '', f"**Verdict du banc** {'PASS' if passed else 'FAIL'}.",
             '', mode,
             '', '## Fichiers contrôlés', '', *[f'- {name} `{fp}`' for name, fp in fingerprints.items()],
             '', '## Comparaisons', '', '| Contrôle | Résultat |', '|---|---:|',
             f'| Vérifications statiques | {sum(checks.values())}/{len(checks)} |']
    if runs:
        lines.extend([f'| Exécutions MAME | {len(runs) - len(failed)}/{len(runs)} |',
                      f"| Relances pour démarrage incomplet | {sum(r.get('relance', 0) for r in runs)} |",
                      f'| Captures C32 identiques avec et sans alias | {count_equal}/{len(selected)} |',
                      f'| Scénarios avec traces SCB1 et placement C32 identiques avec et sans alias | {equal_traces}/{len(alias)} |',
                      f'| Captures de référence modifiées par l’alias | {len(before)} |',
                      f'| Captures différentes ou manquantes entre la référence et C32 | {len(base)} |',
                      f'| Adresses à examiner | {len(issues)} |',
                      '', 'Les CSV détaillent chaque comparaison. Une tuile nulle peut être un blanc prévu.',
                      'L’alias reproduit la lecture des 32 Mio bas quand le bit 18 est ignoré. La qualification NeoSD physique est distincte.'])
    if failed:
        lines.extend(['', 'Échecs MAME', '', *[f'- {s}' for s in failed]])
    (out / 'rapport.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return passed


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--reference', type=Path, required=True)
    cli.add_argument('--c32', type=Path, required=True)
    cli.add_argument('--output', type=Path, required=True, help='Nouveau dossier de résultats')
    cli.add_argument('--mame', default='mame')
    cli.add_argument('--bios-dir', type=Path)
    cli.add_argument('--bios', default='unibios40')
    cli.add_argument('--system', choices=('aes', 'mvs'), default='aes')
    cli.add_argument('--stage', type=lambda s: int(s, 16), choices=tuple(BANKS), nargs='+', default=list(BANKS), metavar='15..1c')
    cli.add_argument('--extended', action='store_true', help='Ajoute les pièges, le tirage 2J et la sauvegarde en AES')
    cli.add_argument('--static', action='store_true', help='Examine les fichiers sans lancer MAME')
    cli.add_argument('--sample-every', type=int, default=3)
    cli.add_argument('--select-delay', type=int, default=0, help='Images ajoutées avant validation du choix en solo')
    cli.add_argument('--jobs', type=int, default=3)
    cli.add_argument('--timeout', type=int, default=120)
    args = cli.parse_args()
    args.stage = list(dict.fromkeys(args.stage))
    if min(args.sample_every, args.jobs, args.timeout) < 1:
        cli.error('--sample-every, --jobs et --timeout doivent être positifs')
    if not 0 <= args.select_delay <= 240:
        cli.error('--select-delay doit être compris entre 0 et 240')
    if not args.static:
        executable = shutil.which(args.mame)
        if not executable or not args.bios_dir or not args.bios_dir.is_dir():
            cli.error('MAME et le dossier --bios-dir doivent être accessibles')
        args.mame = str(Path(executable).resolve())
        args.bios_dir = args.bios_dir.resolve()
    inputs = {name: load_neo(path) for name, path in (('reference', args.reference), ('c32', args.c32))}
    fingerprints = {name: digest(raw) for name, (raw, _) in inputs.items()}
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    checks = audit_binary(out, inputs)
    runs = []
    if not args.static:
        with tempfile.TemporaryDirectory(prefix='whpr-crom-') as temp:
            for variant in VARIANTS:
                raw, c = inputs['reference' if variant.startswith('reference') else 'c32']
                media = Path(temp) / variant
                mame_set(media, raw, sprite_rom(c, variant.endswith('_alias')))
                program_size = struct.unpack_from('<I', raw, 4)[0]
                (media / 'program.bin').write_bytes(raw[4096:4096+program_size])
            with ThreadPoolExecutor(max_workers=args.jobs) as executor:
                tasks = [executor.submit(run_scenario, args, out, Path(temp) / variant, variant, label, case, stage,
                                         Path(temp) / variant / 'program.bin')
                         for label, (case, stage) in scenarios(args).items() for variant in VARIANTS]
                for task in tasks:
                    report = task.result()
                    runs.append(report)
                    print(report['case'], report['variant'], 'PASS' if report['success'] else 'FAIL', flush=True)
    comparisons, issues = collect(out, runs, inputs)
    passed = md_report(out, args, fingerprints, checks, runs, comparisons, issues)
    (out / 'rapport.json').write_text(json.dumps({'pass': passed, 'mode': 'statique' if args.static else 'mame',
                                                'sample_every': args.sample_every, 'select_delay': args.select_delay,
                                                'sha256': fingerprints, 'checks': checks, 'runs': runs}, indent=2) + '\n', encoding='utf-8')
    return 0 if passed else 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as error:
        raise SystemExit(str(error)) from error
