#!/usr/bin/env python3
"""Audit the published compact kit and qualify the startup logo on MAME.

MiSTer requires separate physical captures or RTL simulation.
Never infer MiSTer success from MAME or the cartridge file alone.
"""
import argparse
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = Path(__file__).resolve().parent
PATCHES = ROOT / 'patches'
KIT_NEO_HASHES = {
    '7baebba3aeb8a85c34718fc87467611433608833f35e209d3037a46bdbf33cc9':
        '36dd8f6951c0624f9675b764256e33a295831492c3a8294f20637a46fc0ed2f2',
    'fc5d0ea4283d86cff6c62da31ca2c013b9208a6dfef5901cb8b699d9a178b765':
        'ccdf8dc6a7bc97bcb2646d74c0e4e70a9d3b16ebff330becd7f8e30b0eaa4642',
    '10ba1a1cd2cbd9a8828e9b02096e96266f880727172baeed3f866658e2f944cc':
        'ccdf8dc6a7bc97bcb2646d74c0e4e70a9d3b16ebff330becd7f8e30b0eaa4642',
    '8ae212e31aaaab1e4bae270c92fd8de4f16d364237b78d309d97206038e231aa':
        'ccdf8dc6a7bc97bcb2646d74c0e4e70a9d3b16ebff330becd7f8e30b0eaa4642',
    'a171dd10485c7cac3f2875dea62ffc825beb26fbaf8bb1f7d6c9d43884c86faf':
        'ccdf8dc6a7bc97bcb2646d74c0e4e70a9d3b16ebff330becd7f8e30b0eaa4642',
    '2a08d3639eeb7b247f72e8ac95720653cf42ef6e9e39edc846dbe9819546bf9a':
        '09340176eeb546885c8c26e4fc8def4be74e5cc7b931bccd8bbca29e632529e2',
    '4ffc7693bd88506ea764806a30f3b224759014979683f19ddb265aa119432057':
        '93e1d772a8ddf03d25a1cca3b925f0199113c44f7a7859823ae5644fed1ae060',
    'f4fa665bc3234b6226acb71bd8ac68166a746309e512b9ddae2f6f72aa6874cd':
        'b23cb48899a6366735cb3e9d5e71d8633eb46c5e0f912d675bee91ef95a7d039',
    'c1589fd1a5bd5919c093c28b4960324e9df19be2344a591caf495265f613bea8':
        'b23cb48899a6366735cb3e9d5e71d8633eb46c5e0f912d675bee91ef95a7d039',
    'fa9b79119027941dad85c152815b007bdd8f79c46fafe58543cae6362309898c':
        'f890874f2bea692c7185e16926b97d1f775d9441a12262e125bf5b46e1b7723a',
    'ba8b976603d7048e7e12d6f4a532bb3bbd41f44f8a595c77c1230d403ff54e53':
        '21ba299680a92de6f9e55faec4d3c578c5165be17a52cdd8218d5e084ce53246',
    '3ff4439fc16886d2829c01ae9c50309c472744aeefeb96622dcf2a1b7ad5f9cd':
        'ec32fdde63abcaf9fb097cd5a74f0a1cbe3dc3e591b41374fa3a9dc33fe549f5',
    '1b98e9adf384541f4d34dc0da26e69dd9d4834e2c0a5d66e3a52f7cdcca530f7':
        'dd4f73278e66c332467877132d50bc8226adc77263cd987ae604dcfaefd9a950',
    '1f7f5ef348b357ba79c8cdeb55c9d23ca83ec4d081f12bf25f7b1cccbdba6439':
        'de9036a08e08afab7b99675f50b4e779eb4414639a58315f0830e7d9e2832b3a',
    '43fe0eea303828cac7fdd6e49dfd555fcb4ba9c5b3b90f627d30787691f57120':
        'b7e97e1ff7183747e6770a31ffb29346f76850b87c5600f825cce6451f6716c3',
    '5991bc1702350f4942babdb45d31962e7d6044a2095f6df7fc483cf3e19021f4':
        '8358984488a2a5044a9dc93b3ed2a0b664d561be9f31812392395196cec5a035',
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def audit():
    raw = (PATCHES / 'WHPR_IPS.zip').read_bytes()
    kit_hash = sha(raw)
    neo_hash = KIT_NEO_HASHES.get(kit_hash)
    require(neo_hash is not None, 'Unexpected kit revision; qualify its hashes first')
    with ZipFile(io.BytesIO(raw)) as z:
        require(z.testzip() is None and len(z.namelist()) == len(set(z.namelist())), 'Bad outer ZIP')
        meta = json.loads(z.read('release.json'))
        expected = {'base.zip', 'final.zip', 'release.json', 'WHPR_Patcher.py', 'neogeo.xml', 'README.txt'}
        if 'neosd_c32' in meta:
            expected.add('neosd_c32.ips')
            require(sha(z.read('neosd_c32.ips')) == meta['neosd_c32']['ips_sha256'], 'Bad NeoSD C32 overlay')
        require(set(z.namelist()) == expected, 'Unexpected kit members')
        for name in ('WHPR_Patcher.py', 'neogeo.xml'):
            require(z.read(name) == (PATCHES / name).read_bytes(), 'Bundled copy differs: ' + name)
        require(meta['neo_sha256'] == neo_hash, 'Unexpected NEO identity')
        for stage in ('base', 'final'):
            payload = z.read(stage + '.zip')
            require(sha(payload) == meta[stage + '_sha256'], 'Stage digest mismatch: ' + stage)
            with ZipFile(io.BytesIO(payload)) as inner:
                require(inner.testzip() is None and len(inner.namelist()) == len(set(inner.namelist())), 'Bad stage ZIP')
                manifest = json.loads(inner.read('manifeste.json'))
                require(len(manifest) == len({e['cible'] for e in manifest}) == 24, 'Manifest component count')
                for e in manifest:
                    if e['ips'] is not None:
                        p = inner.read(e['ips'])
                        require(len(p) == e['ips_taille'] and p.startswith(b'PATCH'), 'Bad IPS: ' + e['ips'])
                if stage == 'final':
                    require(inner.read('neogeo.xml') == z.read('neogeo.xml'), 'Final XML mismatch')
                    roms = ET.fromstring(z.read('neogeo.xml')).findall('.//rom')
                    xml = {r.attrib['name']: (int(r.attrib['size'], 0), r.attrib['crc'], r.attrib['sha1']) for r in roms}
                    require(len(roms) == len(xml) == 24, 'XML component count')
                    require(xml == {e['cible']: (e['cible_taille'], e['cible_crc32'], e['cible_sha1']) for e in manifest}, 'Final manifest/XML mismatch')
    return {'kit_sha256': kit_hash, 'expected_neo_sha256': neo_hash, 'status': 'PASS'}


def run(command, path, env, timeout):
    path.mkdir(parents=True, exist_ok=True)
    with (path / 'run.log').open('w', encoding='utf-8') as log:
        subprocess.run(command, cwd=path, env=env, stdout=log, stderr=subprocess.STDOUT,
                       timeout=timeout, check=True)
    log = (path / 'run.log').read_text(encoding='utf-8', errors='replace')
    require('[LUA ERROR]' not in log and 'Error running autoboot script' not in log, 'Lua error: ' + str(path))
    return log


def qualify(args, report):
    sys.path.insert(0, str(PATCHES))
    import WHPR_Patcher as patcher
    rom = args.output / 'rom'
    patcher.patch_rom(args.stock.resolve(), pack=PATCHES / 'WHPR_IPS.zip', output=rom,
                      backbit=True, darksoft=True)
    require(sha((rom / 'WHPR.neo').read_bytes()) == report['artifact']['expected_neo_sha256'],
            'Reconstructed NEO mismatch')
    report['reconstruction'] = 'PASS'
    subprocess.run([sys.executable, str(ROOT / 'tools/build/verify_exports.py'), str(rom)],
                   check=True, timeout=args.timeout)
    report['exports'] = 'PASS'
    executable = shutil.which(args.mame)
    require(executable, 'MAME executable not found')
    executable = str(Path(executable).resolve())
    env0 = {k: v for k, v in os.environ.items() if not k.startswith('WHPR_') and k not in ('OUT', 'TILES', 'DRIVE_SCRIPT', 'MODE')}
    version = subprocess.check_output([executable, '-version'], text=True).strip()
    report['mame_version'] = version
    report['mame'] = {}
    for system, bios in [('aes', 'unibios40'), ('neogeo', 'euro')]:
        cmd = [executable, system, '-bios', bios] + (['-cart', 'whpdm'] if system == 'aes' else ['whpdm'])
        cmd += ['-hashpath', str(rom), '-rompath', f'{rom};{args.bios_dir.resolve()}',
                '-noreadconfig', '-noautosave', '-skip_gameinfo', '-video', 'none',
                '-sound', 'none', '-nothrottle', '-autoboot_delay', '0', '-seconds_to_run', '145']
        for case in ('banks', 'title', 'normal', 'deathmatch'):
            path = args.output / (system + '-' + case)
            env = dict(env0, OUT=str(path))
            if case == 'banks':
                script = SCRIPTS / 'verify_bank_windows.lua'
                env['WHPR_BANK_NEO'] = str(rom / 'WHPR.neo')
            else:
                script = SCRIPTS / 'drive.lua'
                env['DRIVE_SCRIPT'] = str(SCRIPTS / ('test_title.lua' if case == 'title' else 'test_start.lua'))
                env['MODE'] = str(int(case == 'deathmatch'))
            log = run(cmd + ['-autoboot_script', str(script)], path, env, args.timeout)
            if case == 'banks':
                require('WHPR_RESULT bank_windows PASS' in log, 'Bank audit failed: ' + system)
            elif case == 'title':
                m = re.search(r'TITLE_RESULT normal=(\d+) reveal=(\d+) shine=(\d+) errors=(\d+) appearances=(\d+) leakage=(\d+)', log)
                require(m, 'Missing title result: ' + system)
                normal, reveal, shine, errors, appearances, leakage = map(int, m.groups())
                require(min(normal, reveal, shine) > 0 and appearances >= 2 and errors == leakage == 0,
                        'Title sequence failed: ' + system)
                require(all((path / f'title_{i}.png').stat().st_size > 0 for i in range(3)), 'Missing title captures')
            else:
                require(re.search(r'START_RESULT .*fightframes=\d+ leakage=0 PASS', log), 'Startup failed: ' + str(path))
            report['mame'][system + '-' + case] = 'PASS'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True, help='New evidence directory')
    parser.add_argument('--stock', type=Path, help='Original WHP version A or B ZIP; omit for artifact audit only')
    parser.add_argument('--bios-dir', type=Path, help='Directory containing user-supplied Neo Geo BIOS')
    parser.add_argument('--mame', default='mame')
    parser.add_argument('--timeout', type=int, default=240)
    args = parser.parse_args()
    if args.stock and not args.bios_dir:
        parser.error('--bios-dir is required for runtime checks')
    args.output = args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=False)
    report = {'artifact': 'NOT RUN', 'reconstruction': 'NOT RUN', 'exports': 'NOT RUN',
              'mame': 'NOT RUN', 'mister': 'NOT RUN - physical capture or RTL required'}
    try:
        report['artifact'] = audit()
        if args.stock:
            qualify(args, report)
    except Exception as exc:
        report['error'] = str(exc)
        raise
    finally:
        (args.output / 'results.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
        print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
