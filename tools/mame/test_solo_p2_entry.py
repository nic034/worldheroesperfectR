#!/usr/bin/env python3
"""Read-only Start2 entry probe; discovers whether native solo P2 Normal exists."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import time

import test_normal_campaign as normal

LUA = Path(__file__).with_name('solo_p2_entry.lua')
RESULT = re.compile(
    r'^WHPR_P2_RESULT classification=(\w+) frame=(\d+) combat_start=(\d+) '
    r'players=(\d+) mode=(-?\d+) reason=(\w+)$'
)


def one(args, profile):
    machine, bios = normal.PROFILES[profile]
    directory = args.output / profile
    directory.mkdir(parents=True, exist_ok=True)
    cfg = directory / 'cfg'
    cfg.mkdir(exist_ok=True)
    env = {key: value for key, value in os.environ.items()
           if not key.startswith('WHPR_') and key not in ('DRIVE_SCRIPT', 'OUT', 'GAME', 'CASE')}
    env.update(DRIVE_SCRIPT=str(LUA), WHPR_P2_LIMIT='6000',
               WHPR_P2_OUT=str(directory), WHPR_P2_COINS=str(args.coin_count),
               WHPR_P2_COIN_SIDE=str(args.coin_side),
               WHPR_HW_EXCEPTIONS='1',
               WHPR_HW_ARM_FRAME='500')
    cart = ['-cart', 'whpdm'] if machine == 'aes' else ['whpdm']
    command = [str(args.mame), machine, '-bios', bios, *cart,
               '-hashpath', str(args.kit_dir),
               '-rompath', f'{args.kit_dir};{args.bios_dir}',
               '-noreadconfig', '-noautosave', '-cfg_directory', str(cfg),
               '-skip_gameinfo', '-video', 'none', '-sound', 'none', '-nothrottle',
               '-debug', '-debugger', 'none', '-seconds_to_run', '110',
               '-autoboot_script', str(normal.DRIVE)]
    start = time.monotonic()
    log_path = directory / 'mame.log'
    with log_path.open('wb') as log:
        try:
            process = subprocess.run(command, cwd=directory, env=env,
                                     stdout=log, stderr=subprocess.STDOUT,
                                     timeout=args.timeout)
        except subprocess.TimeoutExpired:
            return {'profile': profile, 'status': 'FAIL', 'reason': 'wall_timeout'}
    lines = log_path.read_text(encoding='utf-8', errors='replace').splitlines()
    matches = [RESULT.fullmatch(line) for line in lines if line.startswith('WHPR_P2_RESULT ')]
    result = {'profile': profile, 'wall_seconds': round(time.monotonic() - start, 2),
              'mame_log_sha256': normal.sha256_file(log_path),
              'events': [line for line in lines if line.startswith('WHPR_P2_EVENT ')]}
    if process.returncode != 0 or len(matches) != 1 or matches[0] is None or any(
        '[LUA ERROR]' in line or 'HARDWARE_OBSERVER_ERROR' in line for line in lines
    ):
        result.update(status='FAIL', reason='mame_or_probe_error')
        return result
    classification, frame, combat_start, players, mode, reason = matches[0].groups()
    result.update(status='OBSERVED' if reason != 'native_exception' else 'FAIL',
                  reason=reason, classification=classification, final_frame=int(frame),
                  combat_start=int(combat_start), players=int(players), mode=int(mode))
    shot = directory / 'combat.png'
    if shot.is_file():
        result['combat_png_sha256'] = normal.sha256_file(shot)
    shot = directory / 'final-screen.png'
    if shot.is_file():
        result['final_screen_png_sha256'] = normal.sha256_file(shot)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mame', type=Path, required=True)
    parser.add_argument('--kit-dir', type=Path, required=True)
    parser.add_argument('--bios-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--expected-kit-sha256', required=True)
    parser.add_argument('--profile', action='append', choices=normal.PROFILES, required=True)
    parser.add_argument('--coin-count', type=int, choices=range(7), default=6,
                        help='MVS coin pulses before Start2; AES ignores this')
    parser.add_argument('--coin-side', type=int, choices=(1, 2), default=1,
                        help='MVS coin chute used; AES ignores this')
    parser.add_argument('--timeout', type=int, default=90)
    args = parser.parse_args()
    args.mame, args.kit_dir = args.mame.resolve(), args.kit_dir.resolve()
    args.bios_dir, args.output = args.bios_dir.resolve(), args.output.resolve()
    try:
        pins = normal.fingerprints(args)
    except ValueError as exc:
        parser.error(str(exc))
    pins.update(p2_probe_sha256=normal.sha256_file(LUA),
                p2_runner_sha256=normal.sha256_file(Path(__file__)))
    args.output.mkdir(parents=True, exist_ok=True)
    results = [one(args, profile) for profile in args.profile]
    for row in results:
        print(row['profile'], row['status'], row.get('classification'), row['reason'], flush=True)
    normal.atomic_json(args.output / 'solo-p2-entry-results.json',
                       {'schema': 1, 'scope': 'native Start2 entry only; no campaign or ending claim',
                        'mvs_coin_pulses': args.coin_count,
                        'mvs_coin_side': args.coin_side,
                        'pins': pins, 'runs': results})
    return 0 if all(row['status'] == 'OBSERVED' for row in results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
