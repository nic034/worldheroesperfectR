"""Teste le MODE SELECT, les stages et les pièges Deathmatch sous MAME."""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZipFile


MAME_SCRIPTS = Path(__file__).resolve().parent
ROOT = MAME_SCRIPTS.parents[1]
SCENARIOS = {
    "normal": "b2.lua",
    "deathmatch": "a2.lua",
    "two_players": "a13.lua",
    "timeout": "vt1.lua",
    "join": "vt2.lua",
}
NORMAL_MATCH = "normal_match"

# Contrat des six banques DM (docs/DEATHMATCH_COMBAT.md), indépendant du générateur.
STAGE_BANKS = {
    "stage_15": 2, "stage_16": 3, "stage_17": 4, "stage_18": 5,
    "stage_19": 6, "stage_1a": 7, "stage_1b": 6, "stage_1c": 2,
}
COMPACT_STAGE_BANKS = {**STAGE_BANKS, "stage_18": 4, "stage_19": 5, "stage_1a": 6, "stage_1b": 5}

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


def decor_metrics(name, lines, speed):
    """Return independently checkable metrics from exactly one decor verdict."""
    stage = name.removeprefix("decor_")
    markers = [line.strip() for line in lines if line.startswith("WHPR_DECOR_METRICS ")]
    if len(markers) != 1 or speed not in ("standard", "turbo"):
        return None
    result = re.fullmatch(
        rf"WHPR_DECOR_METRICS stage={stage} speed={speed} active=(\d+) speed_frames=(\d+) "
        r"foreground=(\d+) traps=(\d+) offscreen=(\d+) pool=(\d+) raster_lines=(\d+) cage=(\d+)",
        markers[0],
    )
    if result is None:
        return None
    keys = ("active", "speed_frames", "foreground", "traps", "offscreen", "pool", "raster_lines", "cage")
    metrics = dict(zip(keys, map(int, result.groups())))
    if (metrics["active"] > 1021 or metrics["speed_frames"] > metrics["active"]
            or metrics["cage"] > metrics["active"]):
        return None
    return metrics


def floor_metrics(name, lines):
    stage = name.removeprefix("decor_")
    markers = [line.strip() for line in lines if line.startswith("RASTER_FLOOR_RESULT ")]
    result = re.fullmatch(
        rf"RASTER_FLOOR_RESULT (PASS|FAIL) stage={stage} samples=([0-9]+) max_px=([0-9]+) "
        r"bad_frames_gt8=([0-9]+) outside_table_writes=([0-9]+) measured_frames=([0-9]+)",
        markers[0]) if len(markers) == 1 else None
    if result is None:
        return None
    keys = ("samples", "max_px", "bad_frames_gt8", "outside_table_writes", "measured_frames")
    return dict(zip(keys, map(int, result.groups()[1:])), status=result[1])


def scenario_result(name, lines, *, background_speed="standard", packed_palettes=False):
    """Reject incomplete or contradictory probe output before accepting PASS."""
    if any("[LUA ERROR]" in line for line in lines):
        return "erreur d’exécution Lua"
    markers = [line.strip() for line in lines if line.startswith("WHPR_RESULT ")]
    if name in BACKGROUND_CASES:
        stage = name.removeprefix("decor_")
        metrics = decor_metrics(name, lines, background_speed)
        if metrics is None:
            return "métriques décor absentes ou incohérentes"
        decor_ok = (metrics["active"] >= 900 and metrics["speed_frames"] == metrics["active"]
                    and metrics["foreground"] == 0 and metrics["traps"] == 0
                    and metrics["pool"] <= 100 and metrics["raster_lines"] > 0
                    and (stage != "1c" or metrics["cage"] >= metrics["active"] - 60))
        if markers == [f"WHPR_RESULT {name} PASS"] and not decor_ok:
            return "résultat décor absent ou incohérent"
        if packed_palettes:
            palettes = [line.strip() for line in lines if line.startswith("RASTER_PALETTE ")]
            if palettes != ["RASTER_PALETTE reserved_attr_writes=0"]:
                return "échec ou absence du contrôle des palettes réservées"
        raster = [line.strip() for line in lines if line.startswith("RASTER_RESULT ")]
        probe = re.fullmatch(rf"RASTER_RESULT (PASS|FAIL) stage={stage} reset=([01])", raster[0]) if len(raster) == 1 else None
        result = floor_metrics(name, lines)
        if probe is None or result is None:
            return "résultat raster absent ou incohérent"
        status = result["status"]
        samples, max_px, bad_frames, outside, measured_frames = (result[k] for k in (
            "samples", "max_px", "bad_frames_gt8", "outside_table_writes", "measured_frames"))
        if (measured_frames > 1021 or measured_frames > samples or bad_frames > measured_frames
                or max_px > 256 or (max_px > 8) != (bad_frames > 0)
                or (probe[1] == "PASS" and probe[2] != "0")):
            return "résultat raster absent ou incohérent"
        if status == "PASS" and (probe[1] != "PASS" or samples == 0
                                 or measured_frames < 900 or max_px > 8 or outside != 0):
            return "résultat raster absent ou incohérent"
        if status == "FAIL":
            if markers == [f"WHPR_RESULT {name} FAIL"]:
                return "échec des assertions décor et raster"
            if markers == [f"WHPR_RESULT {name} PASS"]:
                return "échec des assertions raster"
    if markers == [f"WHPR_RESULT {name} PASS"]:
        return None
    if markers == [f"WHPR_RESULT {name} FAIL"]:
        return "échec des assertions Lua"
    return "résultat Lua absent ou incohérent"


def raster_pc_in_release(archive):
    """Locate the floor write in the released P2 when build symbols are absent."""
    with ZipFile(archive) as chips:
        raw = chips.read("whpr-p2.p2")
    if len(raw) % 0x100000:
        raise ValueError("taille P2 invalide")
    program = bytearray(len(raw))
    program[::2], program[1::2] = raw[1::2], raw[::2]
    # MOVE.W from the RAM raster handler to REG_VRAMADDR, MOVE USP,A0,
    # then write (A0)+ to REG_VRAMRW. Older builds use an absolute source.
    sequence = re.compile(b"(?:\x33\xf9\x00\x10\xea[\x80-\xfe]|\x33\xee\x6a[\x80-\xfe])" +
                          bytes.fromhex("003c00004e68") + b"(?P<write>\x33\xd8)" +
                          bytes.fromhex("003c00024e600440005a651e0440"))
    candidates = set()
    for bank in range(0, len(program), 0x100000):
        for match in sequence.finditer(program, bank + 0xf8800, bank + 0xfa000):
            if match.start() % 2 == 0:
                candidates.add(0x200000 + match.start("write") - bank)
    if len(candidates) != 1:
        raise ValueError("signature B2_RSLOW_WRITE absente ou ambiguë")
    return candidates.pop()


def raster_write_pc(paths):
    """Ne jamais utiliser un symbole d'une autre construction."""
    for directory in paths:
        for archive in (directory / "whpdm.zip", directory / "neogeo" / "whpdm.zip"):
            if archive.is_file():
                sidecar = archive.with_name("whpdm-raster.json")
                if not sidecar.is_file():
                    return raster_pc_in_release(archive)
                metadata = json.loads(sidecar.read_text())
                if metadata["sha256"] != hashlib.sha256(archive.read_bytes()).hexdigest():
                    raise ValueError("empreinte ZIP différente de whpdm-raster.json")
                pc = metadata["B2_RSLOW_WRITE"]
                if type(pc) is not int or not 0x2f8800 <= pc < 0x2fa000 or pc % 2:
                    raise ValueError("adresse B2_RSLOW_WRITE invalide")
                return pc
    raise ValueError("whpdm.zip introuvable dans --rompath")


def run_scenario(name, executable, rompath, output, timeout, raster_pc=None, *,
                 hashpath=ROOT / "hash", system="aes", bios="unibios40", stage_banks=STAGE_BANKS, program=None,
                 extra_env=None, execution=None, background_speed="standard", packed_palettes=False):
    base_env = os.environ if extra_env is None and name not in BACKGROUND_CASES else {
        k: v for k, v in os.environ.items() if not k.startswith("WHPR_") and k not in {
            "DRIVE_SCRIPT", "OUT", "TILES", "MODE", "GAME", "S", "T", "TAG", "CASE", "D", "DM"}}
    stage_case = TRAP_CASES.get(name, name)
    if name == NORMAL_MATCH:
        env = dict(base_env, DRIVE_SCRIPT=str(MAME_SCRIPTS / "verify_normal.lua"), WHPR_REFERENCE="0")
    elif name in TOSS_CASES:
        kind, delay = TOSS_CASES[name]
        env = dict(base_env, DRIVE_SCRIPT=str(MAME_SCRIPTS / "toss.lua"), GAME="whp", CASE=kind,
                   D=str(delay), TAG=name, OUT=str(output / f"{name}.csv"))
    elif name in BACKGROUND_CASES:
        raster_output = output / f"{name}-raster"
        raster_output.mkdir(exist_ok=True)
        env = dict(base_env, DRIVE_SCRIPT=str(MAME_SCRIPTS / "raster_detail.lua"), GAME="whp",
                   S=name.removeprefix("decor_"), OUT=str(output / f"{name}-details"), TAG=name, T="2300",
                   WHPR_FINE_SCRIPT=str(MAME_SCRIPTS / "bgcheck.lua"), WHPR_DECOR_RASTER_DIR=str(raster_output),
                   WHPR_RSLOW_PC=f"{raster_pc:x}", WHPR_DECOR_SPEED=background_speed,
                   WHPR_PACKED_PALETTES="1" if packed_palettes else "0")
    elif name in SERIES_CASES:
        env = dict(base_env, DRIVE_SCRIPT=str(MAME_SCRIPTS / "verify_series.lua"), WHPR_SERIES_CASE=name)
    elif name in MUSIC_CASES:
        env = dict(base_env, DRIVE_SCRIPT=str(MAME_SCRIPTS / "verify_music.lua"), WHPR_MUSIC_CASE=name)
    elif stage_case in STAGE_BANKS:
        # The stage-19 spike hit is reached on both BIOS profiles at frame 2400;
        # the later generic start can miss it entirely on AES.
        env = dict(base_env, DRIVE_SCRIPT=str(MAME_SCRIPTS / "verify_stage.lua"),
                   WHPR_STAGE_CASE=name, WHPR_STAGE_BANK=str(stage_banks[stage_case]),
                   WHPR_SCENARIO=str(MAME_SCRIPTS / ("stgtrap.lua" if name in TRAP_CASES else "stg.lua")),
                   GAME="whp", S=stage_case.removeprefix("stage_"),
                   T="2400" if name == "trap_19" else "2600", TAG=name)
        env["WHPR_TRAPS_SCRIPT"] = str(MAME_SCRIPTS / "verify_traps.lua") if name in TRAP_CASES else ""
        if program is not None:
            env["WHPR_BANK_IMAGE"] = str(program)
    else:
        env = dict(base_env, DRIVE_SCRIPT=str(MAME_SCRIPTS / "verify_mode.lua"),
                   WHPR_MODE_CASE=name, WHPR_SCENARIO=str(MAME_SCRIPTS / SCENARIOS[name]), DM="0")
    if extra_env is not None:
        # A caller can explicitly remove inherited settings as well as add
        # evidence paths. Existing standalone invocations retain their API.
        for key, value in extra_env.items():
            if value is None:
                env.pop(key, None)
            else:
                env[key] = str(value)
    cart = ["-cart", "whpdm"] if system == "aes" else ["whpdm"]
    command = [
        executable, system, "-bios", bios, *cart,
        "-hashpath", str(hashpath), "-rompath", rompath,
        "-noreadconfig", "-noautosave", "-skip_gameinfo", "-video", "none",
        "-sound", "none", "-nothrottle", "-seconds_to_run", "135" if name == NORMAL_MATCH else "75",
        "-autoboot_script", str(MAME_SCRIPTS / "drive.lua"),
    ]
    if extra_env and extra_env.get("WHPR_HW_TRACE") and system == "neogeo":
        command.append("-log")
    if extra_env and extra_env.get("WHPR_HW_EXCEPTIONS") == "1":
        command.extend(["-debug", "-debugger", "none"])
    log_path = output / f"{name}.log"
    if execution is not None:
        execution.update(command=command, returncode=None, error=None)
    try:
        with tempfile.TemporaryDirectory(prefix="whpr-mame-") as cwd:
            try:
                with log_path.open("wb") as log:
                    result = subprocess.run(command, cwd=cwd, env=env, stdout=log,
                                            stderr=subprocess.STDOUT, timeout=timeout, check=False)
            finally:
                emulator_log = Path(cwd) / "error.log"
                if extra_env and extra_env.get("WHPR_HW_TRACE") and emulator_log.is_file():
                    shutil.copyfile(emulator_log, output / f"{name}-mame-error.log")
    except subprocess.TimeoutExpired:
        if execution is not None:
            execution["error"] = "MAME real-time timeout"
        return f"délai réel dépassé ({timeout:g} s)"
    except OSError as exc:
        if execution is not None:
            execution["error"] = str(exc)
        return str(exc)

    if execution is not None:
        execution["returncode"] = result.returncode
    if result.returncode != 0:
        return f"MAME a quitté avec le code {result.returncode}"

    lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    mechanical = scenario_result(name, lines, background_speed=background_speed, packed_palettes=packed_palettes)
    if env.get("WHPR_RASTER_CONTEXT") == "1":
        audit = raster_context_result(name, log_path, output,
                                      env.get("OUT"))
        if audit:
            return "; ".join(filter(None, (mechanical, audit)))
    return mechanical


def raster_context_result(name, log_path, output, trap_dir=None):
    """Treat the opt-in independent audit as a qualification gate, not a hint."""
    from dm_raster_context_gate import analyze
    if name in BACKGROUND_CASES:
        trace_path = output / f"{name}-raster" / "raster_context.tsv"
    elif name in TRAP_CASES and trap_dir:
        trace_path = Path(trap_dir) / "raster_context.tsv"
    else:
        return "audit VRAM non pris en charge pour ce scénario"
    result = analyze(log_path, trace_path)
    if result["status"] != "PASS":
        reason = result.get("reason", "reprise VRAM non résolue" if result["status"] == "OPEN" else "incrément VRAM incorrect")
        return f"audit VRAM {result['status']}: {reason}"
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mame", default="mame")
    parser.add_argument("--hashpath", type=Path, default=ROOT / "hash")
    parser.add_argument("--system", choices=("aes", "neogeo"), default="aes")
    parser.add_argument("--bios", default="unibios40")
    parser.add_argument("--compact-banks", action="store_true", help="vérifier le plan PROM BackBit de 8 Mio")
    parser.add_argument("--rompath", default=f"{ROOT / 'build'};{ROOT / 'work'}",
                        help="répertoires MAME séparés par des points-virgules")
    parser.add_argument("--output", type=Path, default=ROOT / "build" / "mame-tests")
    parser.add_argument("--timeout", type=float, default=120, help="délai réel par scénario (secondes)")
    parser.add_argument("--case", choices=(*SCENARIOS, NORMAL_MATCH, *STAGE_BANKS, *TRAP_CASES, *SERIES_CASES,
                                           *MUSIC_CASES, *BACKGROUND_CASES, *TOSS_CASES),
                        action="append", dest="cases")
    parser.add_argument("--stages", action="store_true", help="tester les huit stages Deathmatch")
    parser.add_argument("--traps", action="store_true", help="tester les collisions des cinq stages à pièges offensifs")
    parser.add_argument("--series", action="store_true", help="tester les séries de victoires à deux joueurs")
    parser.add_argument("--music", action="store_true", help="tester la musique Deathmatch de WH2")
    parser.add_argument("--background", action="store_true",
                        help="tester les décors des huit stages Deathmatch (banc bgcheck.lua)")
    parser.add_argument("--background-speed", choices=("standard", "turbo"), default="standard",
                        help="vitesse sélectionnée pour les replays de décor")
    parser.add_argument("--background-start", type=int,
                        help="image de départ de la trajectoire dans les replays de décor (2300 par défaut)")
    parser.add_argument("--packed-palettes", action="store_true", default=os.getenv("WHPR_PACKED_PALETTES") == "1",
                        help="contrôler les indices de palette réservés dans les replays de décor")
    parser.add_argument("--toss", action="store_true",
                        help="tester le tirage au sort à deux joueurs et l'accord sur DEATH MATCH (toss.lua)")
    parser.add_argument("--all", action="store_true",
                        help="tester aussi le combat NORMAL, les stages, les pièges, les séries, la musique, les décors et le tirage")
    args = parser.parse_args()

    executable = shutil.which(args.mame)
    if executable is None:
        parser.error(f"MAME introuvable : {args.mame}")
    if not 0 < args.timeout < float("inf"):
        parser.error("--timeout doit être positif et fini")
    if args.background_start is not None and args.background_start <= 0:
        parser.error("--background-start doit être positif")
    paths = [Path(path).expanduser().resolve() for path in args.rompath.split(";")]

    output = args.output.expanduser().resolve()
    output.mkdir(parents=True, exist_ok=True)
    rompath = ";".join(map(str, paths))
    results = []
    selected = list(args.cases or [])
    if args.all:
        selected.extend(SCENARIOS)
        selected.append(NORMAL_MATCH)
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
    selected = list(dict.fromkeys(selected or SCENARIOS))
    raster_pc = None
    if any(name in BACKGROUND_CASES for name in selected):
        try:
            raster_pc = raster_write_pc(paths)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            parser.error(f"reconstruire le set et sa carte raster : {exc}")
    elif args.background_speed == "turbo" or args.background_start is not None:
        parser.error("--background-speed turbo et --background-start exigent un replay de décor")
    program = None
    stage_banks = COMPACT_STAGE_BANKS if args.compact_banks else STAGE_BANKS
    if args.compact_banks:
        archive = next((p / "whpdm.zip" for p in paths if (p / "whpdm.zip").is_file()), None)
        if archive is None:
            parser.error("whpdm.zip introuvable pour la vérification des banques compactes")
        with ZipFile(archive) as rom:
            program_bytes = rom.read("whpr-p1.p1") + rom.read("whpr-p2.p2")
        if len(program_bytes) != 0x800000:
            parser.error("--compact-banks attend un programme de 8 Mio")
        program = output / "program.bin"
        program.write_bytes(program_bytes)
    outcomes = set()
    for name in selected:
        log = output / f"{name}.log"
        background_env = None
        if name in BACKGROUND_CASES and args.background_start is not None:
            background_env = {"T": args.background_start}
        attempts = 3 if args.compact_banks and TRAP_CASES.get(name, name) in STAGE_BANKS else 1
        for attempt in range(1, attempts + 1):
            error = run_scenario(name, str(Path(executable).resolve()), rompath, output, args.timeout, raster_pc,
                                 hashpath=args.hashpath.resolve(), system=args.system, bios=args.bios,
                                 stage_banks=stage_banks, program=program, extra_env=background_env,
                                 background_speed=args.background_speed, packed_palettes=args.packed_palettes)
            if attempt == attempts or error != "échec des assertions Lua":
                break
            lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
            if not any(line.startswith("WHPR_STAGE_SETUP ") for line in lines):
                break
            startup_log = log.with_name(f"{name}-startup-{attempt}.log")
            log.replace(startup_log)
            print(f"{name} : menu non atteint, relance de MAME [{startup_log}]", flush=True)
        if error is None and name in TOSS_CASES and TOSS_CASES[name][0] == "toss":
            modes = re.findall(r"^SORTIE f[0-9]+ DMFLAG=([01]) ", log.read_text(errors="replace"), re.MULTILINE)
            if len(modes) == 1:
                outcomes.add(modes[0])
            else:
                error = "issue du tirage absente ou incohérente"
        status = f"ÉCHEC ({error})" if error else "OK"
        print(f"{name} : {status} [{log}]", flush=True)
        results.append({"case": name, "status": "FAIL" if error else "PASS",
                        "error": error, "attempts": attempt, "log": log.name})
        if name in BACKGROUND_CASES:
            lines = log.read_text(encoding="utf-8", errors="replace").splitlines() if log.is_file() else []
            results[-1].update(background_speed=args.background_speed,
                               background_start=args.background_start or 2300,
                               packed_palettes=args.packed_palettes,
                               decor_metrics=decor_metrics(name, lines, args.background_speed),
                               floor_metrics=floor_metrics(name, lines))
    toss = None
    if args.all or args.toss:
        both = {"0", "1"} <= outcomes
        print(f"tirage : issues observées {sorted(outcomes)} : {'OK' if both else 'ÉCHEC (une seule issue)'}")
        toss = {"status": "PASS" if both else "FAIL", "modes": sorted(outcomes)}
    failed = any(row["status"] == "FAIL" for row in results) or (toss is not None and toss["status"] == "FAIL")
    summary = {"system": args.system, "bios": args.bios, "status": "FAIL" if failed else "PASS",
               "results": results, "toss_coverage": toss}
    (output / "scenario-results.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
