#!/usr/bin/env python3
"""Representative MAME ending audio-presence capture, not listening review."""

import argparse
from array import array
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import wave

import test_normal_campaign as normal

WRAPPER = Path(__file__).with_name('ending_audio.lua')
FPS = 59.185606


def audio_window(path, first_frame, last_frame):
    with wave.open(str(path), 'rb') as source:
        channels = source.getnchannels()
        width = source.getsampwidth()
        rate = source.getframerate()
        frames = source.getnframes()
        if width != 2 or channels not in (1, 2) or rate < 32000:
            raise ValueError(f'unexpected PCM format: {channels} channels, {width} bytes, {rate} Hz')
        start = max(0, round(first_frame / FPS * rate))
        end = min(frames, round(last_frame / FPS * rate))
        if end - start < rate * 2:
            raise ValueError('ending audio window too short')
        source.setpos(start)
        samples = array('h')
        samples.frombytes(source.readframes(end - start))
        if sys.byteorder != 'little':
            samples.byteswap()
    peak = max((abs(value) for value in samples), default=0)
    squared = sum(value * value for value in samples)
    rms = (squared / len(samples)) ** 0.5 if samples else 0
    return {'sample_rate': rate, 'channels': channels, 'sample_width': width,
            'total_frames': frames, 'total_seconds': round(frames / rate, 3),
            'window_frames': [first_frame, last_frame],
            'window_seconds': round((end - start) / rate, 3),
            'peak': peak, 'rms': round(rms, 3),
            'nonzero_samples': sum(value != 0 for value in samples)}


def one(args, profile):
    machine, bios = normal.PROFILES[profile]
    directory = args.output / profile
    directory.mkdir(parents=True, exist_ok=True)
    cfg = directory / 'cfg'
    cfg.mkdir(exist_ok=True)
    for tag in normal.SHOT_TAGS + normal.OPTIONAL_SHOTS:
        (directory / (tag + '.png')).unlink(missing_ok=True)
    env = {key: value for key, value in os.environ.items()
           if not key.startswith('WHPR_') and key not in ('DRIVE_SCRIPT', 'OUT', 'GAME', 'CASE')}
    env.update(DRIVE_SCRIPT=str(WRAPPER), WHPR_NORMAL_FIGHTER=str(args.fighter),
               WHPR_NORMAL_LIMIT='60000', WHPR_NORMAL_OUT=str(directory),
               WHPR_HW_EXCEPTIONS='1', WHPR_HW_ARM_FRAME='500',
               WHPR_ENDING_AUDIO_CSV=str(directory / 'ending-audio.csv'))
    cart = ['-cart', 'whpdm'] if machine == 'aes' else ['whpdm']
    cmd = [str(args.mame), machine, '-bios', bios, *cart,
           '-hashpath', str(args.kit_dir),
           '-rompath', f'{args.kit_dir};{args.bios_dir}',
           '-noreadconfig', '-noautosave', '-cfg_directory', str(cfg),
           '-skip_gameinfo', '-video', 'none', '-sound', 'none', '-nothrottle',
           '-debug', '-debugger', 'none', '-seconds_to_run', '1010',
           '-wavwrite', str(directory / 'ending.wav'),
           '-autoboot_script', str(normal.DRIVE)]
    start = time.monotonic()
    with (directory / 'mame.log').open('wb') as log:
        try:
            completed = subprocess.run(cmd, cwd=directory, env=env, stdout=log,
                                       stderr=subprocess.STDOUT, timeout=args.timeout)
        except subprocess.TimeoutExpired:
            return {'profile': profile, 'status': 'FAIL', 'reason': 'wall_time_limit',
                    'wall_seconds': round(time.monotonic() - start, 2)}
    log_path = directory / 'mame.log'
    lines = log_path.read_text(encoding='utf-8', errors='replace').splitlines()
    result = normal.validate_case(lines, directory, args.fighter)
    result.update(profile=profile, fighter=args.fighter,
                  wall_seconds=round(time.monotonic() - start, 2),
                  mame_log_sha256=normal.sha256_file(log_path))
    if completed.returncode != 0:
        result.update(status='FAIL', reason=f'mame_exit_{completed.returncode}')
        return result
    if result['status'] != 'PASS':
        return result
    wav = directory / 'ending.wav'
    csv_path = directory / 'ending-audio.csv'
    if not wav.is_file() or not csv_path.is_file():
        result.update(status='FAIL', reason='missing_audio_capture')
        return result
    with csv_path.open(newline='') as source:
        events = list(csv.DictReader(source))
    counts = {name: sum(row['event'] == name for row in events)
              for name in ('send', 'latch', 'fm_keyon')}
    phases = result['phases']
    middle = (phases['ending_start'] + phases['game_over_start']) // 2
    try:
        sound = audio_window(wav, middle - 300, middle + 300)
    except (OSError, EOFError, ValueError, wave.Error) as exc:
        result.update(status='FAIL', reason='invalid_wav', error=str(exc))
        return result
    result.update(audio_events=counts, wav=sound,
                  wav_sha256=normal.sha256_file(wav),
                  audio_csv_sha256=normal.sha256_file(csv_path))
    if counts['fm_keyon'] == 0 or sound['nonzero_samples'] == 0 or sound['rms'] == 0:
        result.update(status='FAIL', reason='silent_or_no_fm_keyon')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mame', type=Path, required=True)
    parser.add_argument('--kit-dir', type=Path, required=True)
    parser.add_argument('--bios-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--profile', action='append', choices=normal.PROFILES, required=True)
    parser.add_argument('--fighter', type=int, choices=range(1, 20), default=2)
    parser.add_argument('--timeout', type=int, default=360)
    parser.add_argument('--expected-kit-sha256', required=True)
    args = parser.parse_args()
    args.mame, args.kit_dir = args.mame.resolve(), args.kit_dir.resolve()
    args.bios_dir, args.output = args.bios_dir.resolve(), args.output.resolve()
    if args.timeout < 60:
        parser.error('timeout too short')
    try:
        pins = normal.fingerprints(args)
    except ValueError as exc:
        parser.error(str(exc))
    pins.update(audio_wrapper_sha256=normal.sha256_file(WRAPPER),
                audio_runner_sha256=normal.sha256_file(Path(__file__)))
    args.output.mkdir(parents=True, exist_ok=True)
    runs = []
    for profile in args.profile:
        result = one(args, profile)
        runs.append(result)
        print(profile, result['status'], result['reason'], flush=True)
    report = {'schema': 1, 'scope': 'representative mixed audio presence during ending',
              'fighter': args.fighter, 'pins': pins, 'runs': runs,
              'status': 'PASS' if all(r['status'] == 'PASS' for r in runs) else 'FAIL'}
    normal.atomic_json(args.output / 'ending-audio-results.json', report)
    return 0 if report['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
