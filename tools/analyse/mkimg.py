"""Prépare les deux fenêtres programme de chaque dump, dans l'ordre du 68000."""

import argparse
from zipfile import ZipFile

from rd import BUILD_DIR, WORK_DIR, word_swap


def write_images(tag, filename, raw):
    if len(raw) != 0x200000:
        raise ValueError(f"{filename} : 0x200000 octets attendus")
    data = word_swap(raw)
    # CPU : 0x000000-0x0FFFFF = seconde moitié, 0x200000-0x2FFFFF = première.
    (BUILD_DIR / f"{tag}_lo.bin").write_bytes(data[0x100000:])
    (BUILD_DIR / f"{tag}_hi.bin").write_bytes(data[:0x100000])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--whp-zip", action="store_true", help="lire WHP depuis whp.zip")
    args = parser.parse_args()
    if args.whp_zip:
        path = WORK_DIR / "whp.zip"
        with ZipFile(path) as source:
            write_images("whp", f"{path}:090-p1.p1", source.read("090-p1.p1"))
    else:
        path = WORK_DIR / "whp/090-p1.rom"
        write_images("whp", path, path.read_bytes())

    path = WORK_DIR / "wh2/057-p1.rom"
    write_images("wh2", path, path.read_bytes())


if __name__ == "__main__":
    main()
