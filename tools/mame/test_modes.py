"""Teste le MODE SELECT, les stages et les pièges Deathmatch sous MAME AES."""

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

# Contrat des six banques DM (docs/DEATHMATCH_COMBAT.md), indépendant du générateur.
STAGE_BANKS = {
    "stage_15": 2, "stage_16": 3, "stage_17": 4, "stage_18": 5,
    "stage_19": 6, "stage_1a": 7, "stage_1b": 6, "stage_1c": 2,
}

# Séries de victoires du Deathmatch à deux joueurs (choix du stage de WH2 0xAD92, mise à jour de WH2 0xC9F8 / 0xCA48).
SERIES_CASES = ("stage_2p", "stage_2p_series", "series_update")

# Musique Deathmatch de WH2 rejouée par l'extension Z80 (verify_music.lua).
MUSIC_CASES = ("music_16", "music_1c", "music_normal")

# 0x15 et 0x1b ont des objets de décor. 0x1c n'a pas de gestionnaire de pièges.
TRAP_CASES = {f"trap_{stage:02x}": f"stage_{stage:02x}" for stage in range(0x16, 0x1b)}

# Tirage au sort à deux joueurs (toss.lua) : désaccord avec quatre instants de validation du J2 (les deux issues
# doivent apparaître et le combat doit suivre le mode tiré), et accord sur DEATH MATCH (pas de tirage, combat DM).
TOSS_CASES = {"toss_d0": ("toss", 0), "toss_d7": ("toss", 7), "toss_d13": ("toss", 13), "toss_d29": ("toss", 29),
              "both_dm": ("both_dm", 0)}

# Décors des huit stages DM (bgcheck.lua) : interruption ligne à ligne, pool d'emplacements des objets, défilement de la cage.
BACKGROUND_CASES = tuple(f"decor_{stage:02x}" for stage in range(0x15, 0x1d))


def run_scenario(name, executable, rompath, output, timeout):
    stage_case = TRAP_CASES.get(name, name)
    if name in TOSS_CASES:
        kind, delay = TOSS_CASES[name]
        env = dict(os.environ, DRIVE_SCRIPT=str(MAME_SCRIPTS / "toss.lua"), GAME="whp", CASE=kind,
                   D=str(delay), TAG=name, OUT=str(output / f"{name}.csv"))
    elif name in BACKGROUND_CASES:
        env = dict(os.environ, DRIVE_SCRIPT=str(MAME_SCRIPTS / "bgcheck.lua"), GAME="whp",
                   S=name.removeprefix("decor_"), OUT="decor", TAG=name)
    elif name in SERIES_CASES:
        env = dict(os.environ, DRIVE_SCRIPT=str(MAME_SCRIPTS / "verify_series.lua"), WHPR_SERIES_CASE=name)
    elif name in MUSIC_CASES:
        env = dict(os.environ, DRIVE_SCRIPT=str(MAME_SCRIPTS / "verify_music.lua"), WHPR_MUSIC_CASE=name)
    elif stage_case in STAGE_BANKS:
        env = dict(os.environ, DRIVE_SCRIPT=str(MAME_SCRIPTS / "verify_stage.lua"),
                   WHPR_STAGE_CASE=name, WHPR_STAGE_BANK=str(STAGE_BANKS[stage_case]),
                   WHPR_SCENARIO=str(MAME_SCRIPTS / ("stgtrap.lua" if name in TRAP_CASES else "stg.lua")),
                   GAME="whp", S=stage_case.removeprefix("stage_"), T="2600", TAG=name)
        env["WHPR_TRAPS_SCRIPT"] = str(MAME_SCRIPTS / "verify_traps.lua") if name in TRAP_CASES else ""
    else:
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
    parser.add_argument("--case", choices=(*SCENARIOS, *STAGE_BANKS, *TRAP_CASES, *SERIES_CASES, *MUSIC_CASES, *BACKGROUND_CASES, *TOSS_CASES), action="append", dest="cases")
    parser.add_argument("--stages", action="store_true", help="tester les huit stages Deathmatch")
    parser.add_argument("--traps", action="store_true", help="tester les collisions des cinq stages à pièges offensifs")
    parser.add_argument("--series", action="store_true", help="tester les séries de victoires à deux joueurs")
    parser.add_argument("--music", action="store_true", help="tester la musique Deathmatch de WH2")
    parser.add_argument("--background", action="store_true",
                        help="tester les décors des huit stages Deathmatch (banc bgcheck.lua)")
    parser.add_argument("--toss", action="store_true",
                        help="tester le tirage au sort à deux joueurs et l'accord sur DEATH MATCH (toss.lua)")
    parser.add_argument("--all", action="store_true",
                        help="tester le sélecteur, les huit stages, les cinq pièges, les séries, la musique et les décors")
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
    selected = list(args.cases or [])
    if args.all:
        selected.extend(SCENARIOS)
        selected.extend(STAGE_BANKS)
        selected.extend(TRAP_CASES)
        selected.extend(SERIES_CASES)
        selected.extend(MUSIC_CASES)
        selected.extend(BACKGROUND_CASES)
        selected.extend(TOSS_CASES)
    if args.toss:
        selected.extend(TOSS_CASES)
    if args.background:
        selected.extend(BACKGROUND_CASES)
    if args.stages:
        selected.extend(STAGE_BANKS)
    if args.traps:
        selected.extend(TRAP_CASES)
    if args.series:
        selected.extend(SERIES_CASES)
    if args.music:
        selected.extend(MUSIC_CASES)
    outcomes = set()
    for name in dict.fromkeys(selected or SCENARIOS):
        error = run_scenario(name, str(Path(executable).resolve()), rompath, args.output, args.timeout)
        status = f"ÉCHEC ({error})" if error else "OK"
        print(f"{name} : {status} [{args.output / (name + '.log')}]", flush=True)
        failed |= error is not None
        if name in TOSS_CASES and TOSS_CASES[name][0] == "toss":
            for line in (args.output / f"{name}.log").read_text(errors="replace").splitlines():
                if line.startswith("SORTIE "):
                    outcomes.add(line.split("DMFLAG=")[1].split()[0])
    tossed = [n for n in selected if n in TOSS_CASES and TOSS_CASES[n][0] == "toss"]
    if len(tossed) >= 2:
        both = {"0", "1"} <= outcomes
        print(f"tirage : issues observées {sorted(outcomes)} : {'OK' if both else 'ÉCHEC (une seule issue)'}")
        failed |= not both
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
