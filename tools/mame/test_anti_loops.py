"""Compare the documented combo routes on two WHP R builds with MAME."""

import argparse
import csv
import os
from pathlib import Path
import subprocess


SCRIPTS = Path(__file__).resolve().parent
CASES = {
    "dio": dict(WHPR_CHAR="18", WHPR_TARGET="16", WHPR_STYLE="dio_hop_loop",
                WHPR_DUCK="0", HOP_DELAY="5", NEXT_DELAY="1", PULSE="3"),
    "muscle": dict(WHPR_CHAR="3", WHPR_TARGET="16", WHPR_STYLE="muscle_chain",
                   WHPR_DUCK="1", BACK_TIME="142", RECHARGE="12", BUFFER_CHARGE="1"),
    "ryoko_loop": dict(WHPR_CHAR="10", WHPR_TARGET="11", WHPR_STYLE="ryoko_loop",
                       WHPR_DUCK="1", WHPR_FRAMES="1601"),
    "ryoko": dict(WHPR_CHAR="10", WHPR_TARGET="11", WHPR_STYLE="ryoko_timed",
                  WHPR_DUCK="1", BUFFER="0", DASH_WAIT="0"),
    "ryoko_link": dict(WHPR_CHAR="10", WHPR_TARGET="11", WHPR_STYLE="ryoko_tuned",
                       WHPR_DUCK="1", FIRST="1", EARLY_ATTACK="1"),
}


def run_case(args, name, side, label, rom_dir):
    rom_path = f"{rom_dir};{args.bios}"
    command = [
        args.mame, "neogeo", "-bios", "euro", "whpdm",
        "-hashpath", str(rom_dir), "-rompath", rom_path, "-noreadconfig",
        "-skip_gameinfo", "-noautosave", "-frameskip", "10", "-video", "none", "-sound", "none",
        "-nothrottle", "-autoboot_script", str(SCRIPTS / "drive.lua"),
        "-seconds_to_run", "115",
    ]
    for attempt, boot_offset in enumerate((0, 48, 96), start=1):
        output = args.output / f"{name}-p{side}-{label}-{attempt}"
        output.mkdir()
        env = {
            key: value for key, value in os.environ.items()
            if not key.startswith("WHPR_") and key not in {
                "REF", "ESCAPE", "ESCAPE_DUCK", "ESCAPE_JUMP", "HOP_BACK",
                "HOP_DELAY", "NEXT_DELAY", "EVEN_DELAY", "LAND_DELAY", "AIR_BUFFER",
                "PULSE", "HOLD", "APPROACH_DELAY", "BACK_TIME", "RECHARGE",
                "BUFFER_CHARGE", "LINK_DELAY", "MK_DELAY", "FIRST", "EARLY_ATTACK",
                "RELEASE_DASH", "BUFFER", "DASH_WAIT",
            }
        }
        env.update(CASES[name], OUT=str(output), WHPR_SIDE=str(side), WHPR_PERIOD="20",
                   WHPR_BOOT_OFFSET=str(boot_offset), DRIVE_SCRIPT=str(SCRIPTS / "frame_probe.lua"),
                   ESCAPE="1")
        with (output / "mame.log").open("w", encoding="utf-8") as log:
            subprocess.run(command, cwd=output, env=env, stdout=log,
                           stderr=subprocess.STDOUT, timeout=args.timeout, check=True)
        log = (output / "mame.log").read_text(encoding="utf-8", errors="replace")
        if "[LUA ERROR]" in log or "\nLOOP_RESULT\t" not in log:
            raise ValueError(f"{output}: frame probe did not finish cleanly")
        if "\nFIGHT\t" not in log:
            print(f"{output.name}: fight did not start", flush=True)
            continue
        with (output / "frames.csv").open(newline="", encoding="utf-8") as trace:
            rows = [{key: int(value) for key, value in row.items()} for row in csv.DictReader(trace)]
        expected_frames = int(env.get("WHPR_FRAMES", "900")) - 1
        if len(rows) != expected_frames:
            raise ValueError(f"{output}: expected {expected_frames} combat frames, got {len(rows)}")
        return rows
    raise ValueError(f"{name} P{side} {label}: fight did not start after three attempts")


def impacts(rows, flag):
    return [row for row in rows if row["flags2"] & 0xC0 == flag]


def event(row):
    return row["t"], row["atk1"], row["life2"]


def check_route(name, side, reference, candidate):
    old_hits, new_hits = impacts(reference, 0x40), impacts(candidate, 0x40)
    old_guards, new_guards = impacts(reference, 0x80), impacts(candidate, 0x80)
    if not old_hits or not new_hits or not new_guards:
        raise ValueError("missing reference hit, candidate hit or candidate guard")
    if name == "dio":
        first, last = old_hits[0]["t"], old_hits[-1]["t"]
        reaction = [row for row in reference if first < row["t"] <= last]
        back = 8 if side == 1 else 4
        if (len(old_hits) < 8 or old_guards or old_hits[-1]["life2"] != 0xFF
                or any(row["st2"] != 0xA6 or row["input2"] != back for row in reaction)):
            raise ValueError("reference did not reproduce the continuous short-hop loop to KO")
        if ([event(hit) for hit in new_hits] != [event(hit) for hit in old_hits[:4]]
                or new_guards[0]["atk1"] != 0x089A or new_guards[0]["st2"] != 0x30):
            raise ValueError("candidate did not preserve the four-hit jump and block the relaunch")
    elif name == "muscle":
        if ([row["atk1"] for row in old_hits[:4]] != [0x0110, 0x010E, 0x011D, 0x0110]
                or len(old_hits) < 16 or old_guards):
            raise ValueError("reference did not reproduce the Lariat loop")
        if ([event(hit) for hit in new_hits] != [event(old_hits[0])]
                or new_guards[0]["atk1"] != 0x010E or new_guards[0]["st2"] != 0x38):
            raise ValueError("candidate did not preserve first hit and permit the crouching guard")
    elif name == "ryoko_loop":
        knockout = next((hit for hit in old_hits if hit["life2"] == 0xFF), None)
        expected = [0x04BD, 0x04BE] * (len(old_hits) // 2)
        if (knockout is None or len(old_hits) < 8 or old_guards
                or [hit["atk1"] for hit in old_hits] != expected):
            raise ValueError("reference did not repeat Ryoko's two-hit dash crouching MP to KO")
        first = old_hits[0]["t"]
        reaction = [row for row in reference if first < row["t"] <= knockout["t"]]
        down_back = 0x0A if side == 1 else 0x06
        if any(row["st2"] not in {0xA1, 0xA5} or row["input2"] != down_back
               for row in reaction):
            raise ValueError("reference Ryoko loop left hitstun before KO")
        if ([event(hit) for hit in new_hits] != [event(hit) for hit in old_hits[:2]]
                or new_guards[0]["atk1"] != 0x04BD or new_guards[0]["st2"] != 0x38
                or new_guards[0]["t"] != old_hits[2]["t"] + 4):
            raise ValueError("candidate did not preserve both hits and open the next dash to guard")
    else:
        expected = [0x04BD, 0x04BE] + ([0x04A5] if name == "ryoko_link" else [])
        if [row["atk1"] for row in old_hits] != expected:
            raise ValueError("reference did not perform the intended Ryoko sequence")
        if [event(hit) for hit in new_hits] != [event(hit) for hit in old_hits]:
            raise ValueError("candidate changed the timing or damage of the intended Ryoko link")
        if name == "ryoko" and (not old_guards or new_guards[0]["t"] - old_guards[0]["t"] != 4):
            raise ValueError("candidate did not add the expected four-frame opening")
    return f"{len(old_hits)}/{len(old_guards)} → {len(new_hits)}/{len(new_guards)}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mame", default="mame")
    for option in ("reference", "candidate", "bios", "output"):
        parser.add_argument(f"--{option}", type=lambda value: Path(value).resolve(), required=True)
    parser.add_argument("--case", action="append", choices=CASES)
    parser.add_argument("--timeout", type=float, default=80)
    args = parser.parse_args()
    if os.sep in args.mame:
        args.mame = str(Path(args.mame).resolve())
    for directory in (args.reference, args.candidate):
        for required in ("whpdm.zip", "neogeo.xml"):
            if not (directory / required).is_file():
                parser.error(f"missing {directory / required}")
    if not args.bios.is_dir():
        parser.error("BIOS directory does not exist")
    args.output.mkdir(parents=True, exist_ok=False)
    failures = 0
    for name in args.case or CASES:
        for side in (1, 2):
            try:
                old = run_case(args, name, side, "reference", args.reference)
                new = run_case(args, name, side, "candidate", args.candidate)
                print(f"PASS {name} P{side}  {check_route(name, side, old, new)}", flush=True)
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                print(f"FAIL {name} P{side}  {exc}", flush=True)
                failures += 1
    return int(failures != 0)


if __name__ == "__main__":
    raise SystemExit(main())
