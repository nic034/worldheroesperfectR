"""Lance les tests du MODE SELECT dans des sessions MAME AES isolées."""

import argparse
import os
import shutil
import subprocess
import tempfile
from pathlib import Path


MAME_SCRIPTS = Path(__file__).resolve().parent
ROOT = MAME_SCRIPTS.parents[1]
SCENARIOS = {
    "normal": "b2.lua",
    "deathmatch": "a2.lua",
    "two_players": "a13.lua",
    "timeout": "vt1.lua",
    "join": "vt2.lua",
}


def run_scenario(name, executable, rompath, output, timeout):
    env = dict(os.environ, DRIVE_SCRIPT=str(MAME_SCRIPTS / "verify_mode.lua"),
               WHPR_MODE_CASE=name, WHPR_SCENARIO=str(MAME_SCRIPTS / SCENARIOS[name]), DM="0")
    command = [
        executable, "aes", "-bios", "unibios40", "-cart", "whpdm",
        "-hashpath", str(ROOT / "hash"), "-rompath", rompath,
        "-noreadconfig", "-noautosave", "-skip_gameinfo", "-video", "none",
        "-sound", "none", "-nothrottle", "-seconds_to_run", "75",
        "-autoboot_script", str(MAME_SCRIPTS / "drive.lua"),
    ]
    log_path = output / f"{name}.log"
    try:
        with tempfile.TemporaryDirectory(prefix="whpr-mame-") as cwd:
            with log_path.open("wb") as log:
                result = subprocess.run(command, cwd=cwd, env=env, stdout=log,
                                        stderr=subprocess.STDOUT, timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        return f"délai réel dépassé ({timeout:g} s)"
    except OSError as exc:
        return str(exc)

    if result.returncode != 0:
        return f"MAME a quitté avec le code {result.returncode}"

    lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    markers = [line.strip() for line in lines if line.startswith("WHPR_RESULT ")]
    if markers == [f"WHPR_RESULT {name} PASS"]:
        return None
    if markers == [f"WHPR_RESULT {name} FAIL"]:
        return "échec des assertions Lua"
    return "résultat Lua absent ou incohérent"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mame", default="mame")
    parser.add_argument("--rompath", default=f"{ROOT / 'build'};{ROOT / 'work'}",
                        help="répertoires MAME séparés par des points-virgules")
    parser.add_argument("--output", type=Path, default=ROOT / "build" / "mame-tests")
    parser.add_argument("--timeout", type=float, default=120, help="délai réel par scénario (secondes)")
    parser.add_argument("--case", choices=SCENARIOS, action="append", dest="cases")
    args = parser.parse_args()

    executable = shutil.which(args.mame)
    if executable is None:
        parser.error(f"MAME introuvable : {args.mame}")
    if not 0 < args.timeout < float("inf"):
        parser.error("--timeout doit être positif et fini")
    paths = [Path(path).expanduser().resolve() for path in args.rompath.split(";")]

    args.output.mkdir(parents=True, exist_ok=True)
    rompath = ";".join(map(str, paths))
    failed = False
    for name in dict.fromkeys(args.cases or SCENARIOS):
        error = run_scenario(name, str(Path(executable).resolve()), rompath, args.output, args.timeout)
        status = f"ÉCHEC ({error})" if error else "OK"
        print(f"{name} : {status} [{args.output / (name + '.log')}]", flush=True)
        failed |= error is not None
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
