#!/usr/bin/env python3
"""Compare Deathmatch throws and projectiles on the 9 MiB and 8 MiB MAME sets."""

import argparse
import csv
import os
import re
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path

from backbit_regression import BIOS


SCRIPTS = Path(__file__).resolve().parent
PROFILES = {'aes': (1, '18'), 'neogeo': (2, '17')}
MOVES = {'normal_throw': (19, 2, '094d', '04bc18'),
         'projectile': (2, 3, '00d6', '04dcbc')}
DEFENSES = {'normal_throw': ('neutral', 'guard'),
            'projectile': ('neutral', 'guard', 'retreat')}
FRAMES = 720
HIT = re.compile(r'^HIT t=(\d+) code=(\w+) life=(\d+)->(\d+) state=(\w+) flags=(\w+)', re.M)
# Only these two Deathmatch trap handlers moved during bank compaction.
TRAP_HANDLERS = {'2fdffa': '2fda74', '2fab3a': '2fd8e8'}


def read_trace(path, log, start, move, defense, side, label):
    with (path / 'frames.csv').open(newline='', encoding='utf-8') as stream:
        frames = list(csv.DictReader(stream))
    if [int(row['t']) for row in frames] != list(range(1, FRAMES)):
        raise ValueError(f'{path}: incomplete combat trace')
    with (path / 'contacts.tsv').open(newline='', encoding='utf-8') as stream:
        contacts = []
        for row in csv.DictReader(stream, delimiter='\t'):
            relative = int(row['frame']) - start
            if not 0 < relative < FRAMES:
                continue
            row['frame'] = relative
            if label == 'compact' and row['pc'] == '2f9a2a' and row['attack'] == '0991':
                row['src_handler'] = TRAP_HANDLERS.get(row['src_handler'], row['src_handler'])
            contacts.append(row)

    code, pc = MOVES[move][2:]
    matches = {row['frame']: row for row in contacts if row['attack'] == code and row['pc'] == pc}
    damage = [row for row in HIT.findall(log) if row[1] == code]
    if not damage:
        raise ValueError(f'{path}: no damage events for {move}')
    blocked = label == 'guard-control' or (move == 'projectile' and defense != 'neutral')
    fighter = '100000' if side == 1 else '100100'
    target = '100100' if side == 1 else '100000'
    sources = (fighter,) if move == 'normal_throw' else ('100e00', '100e80')
    expected_input = {'neutral': (0,), 'guard': (6, 10), 'retreat': (4, 8)}[defense]
    for frame, _, before, after, state, flags in damage:
        t = int(frame)
        event = matches.get(t)
        loss = int(before) - int(after)
        correct_damage = loss == 1 if blocked else loss > 1
        if not (event and event['source'] in sources and event['target'] == target
                and int(flags, 16) & 0xc0 == (0x80 if blocked else 0x40) and correct_damage):
            raise ValueError(f'{path}: unexpected {move} contact or damage at frame {frame}')
        inputs = int(frames[t - 1]['input2'])
        if inputs not in expected_input:
            raise ValueError(f'{path}: defender input {inputs:x} at frame {frame}')
        if move == 'normal_throw' and (state != 'fa' or
                                       int(frames[t]['st2']) != (0x3c if blocked else 0xaa)):
            raise ValueError(f'{path}: unexpected throw reaction at frame {frame}')
        if move == 'projectile' and (event['src_handler'] != '04e15a' or
                                      not (float(event['object_sep']) < float(event['player_sep']))):
            raise ValueError(f'{path}: unexpected projectile source at frame {frame}')
    return frames, contacts, re.findall(r'^HIT .*$', log, re.M), len(damage)


def replay(args, system, move, defense, label, rom):
    side, stage = PROFILES[system]
    attacker, defender = MOVES[move][:2]
    bank = 5 if label == 'reference' and stage == '18' else 4
    command = [args.mame, system, '-bios', BIOS[system]]
    command += ['-cart', 'whpdm'] if system == 'aes' else ['whpdm']
    command += ['-hashpath', str(rom), '-rompath', f'{rom};{args.bios_dir}', '-noreadconfig',
                '-noautosave', '-skip_gameinfo', '-video', 'none', '-sound', 'none', '-nothrottle',
                '-autoboot_delay', '0', '-autoboot_script', str(SCRIPTS / 'drive.lua'),
                '-seconds_to_run', '115']
    for offset in (0, 33, 67, 100, 133):
        path = args.output / f'{system}-{move}-{defense}' / f'{label}-{offset}'
        path.mkdir(parents=True)
        env = {key: value for key, value in os.environ.items()
               if not key.startswith('WHPR_') and key not in ('REF', 'TILES')}
        env.update(OUT=str(path), STAGE=stage, WHPR_MODE='dm', WHPR_STYLE=move, WHPR_DEFENSE=defense,
                   WHPR_CHAR=str(attacker), WHPR_TARGET=str(defender), WHPR_SIDE=str(side),
                   WHPR_FRAMES=str(FRAMES), WHPR_BOOT_OFFSET=str(offset),
                   DRIVE_SCRIPT=str(SCRIPTS / 'contact_detail.lua'),
                   WHPR_FINE_SCRIPT=str(SCRIPTS / 'frame_probe.lua'))
        with (path / 'mame.log').open('w', encoding='utf-8') as log:
            subprocess.run(command, cwd=path, env=env, stdout=log, stderr=subprocess.STDOUT,
                           check=True, timeout=args.timeout)
        log = (path / 'mame.log').read_text(encoding='utf-8', errors='replace')
        if ('[LUA ERROR]' in log or '\nLOOP_RESULT\t' not in log
                or not re.search(r'^CONTACT .* invalid=0$', log, re.M)):
            raise ValueError(f'{path}: probe did not finish cleanly')
        fight = re.search(r'^FIGHT\t(\d+)\t', log, re.M)
        if fight:
            if f'FIGHT_WINDOW mode=1 stage={stage} bank={bank}\n' not in log:
                raise ValueError(f'{path}: unexpected stage, mode or bank')
            return read_trace(path, log, int(fight[1]), move, defense, side, label)
    raise ValueError(f'{system} {move} {defense} {label}: two-player fight never started')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', type=Path, required=True)
    parser.add_argument('--compact', type=Path, required=True)
    parser.add_argument('--bios-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--guard-control', type=Path,
                        help='Optional compact MAME set with the Gokuu guard fix reverted')
    parser.add_argument('--mame', default='mame')
    parser.add_argument('--jobs', type=int, default=2)
    parser.add_argument('--timeout', type=float, default=90)
    args = parser.parse_args()
    executable = shutil.which(args.mame)
    if not executable or args.jobs < 1:
        parser.error('MAME and at least one worker are required')
    args.mame = str(Path(executable).resolve())
    args.bios_dir = args.bios_dir.resolve()
    args.output = args.output.resolve()
    args.output.mkdir(parents=True)
    sources = {'reference': args.reference.resolve(), 'compact': args.compact.resolve()}
    cases = [(system, move, defense) for system, move in product(PROFILES, MOVES)
             for defense in DEFENSES[move]]
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        pairs = {case: [pool.submit(replay, args, *case, label, rom) for label, rom in sources.items()]
                 for case in cases}
        controls = {}
        if args.guard_control:
            controls = {system: pool.submit(replay, args, system, 'normal_throw', 'guard',
                                           'guard-control', args.guard_control.resolve())
                        for system in PROFILES}
        for case, (reference, compact) in pairs.items():
            left, right = reference.result(), compact.result()
            if left != right:
                parts = ', '.join(name for name, a, b in zip(('frames', 'contacts', 'damage'), left, right)
                                  if a != b)
                raise ValueError(f'{" ".join(case)}: reference and compact differ in {parts}')
            print(f'{" ".join(case)}: {len(left[0])} frames, {len(left[1])} contacts, {left[3]} move hits',
                  flush=True)
        for system, control in controls.items():
            print(f'{system} guard control: {control.result()[3]} blocked throws', flush=True)


if __name__ == '__main__':
    main()
