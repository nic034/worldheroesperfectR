"""Apply the SCB1 v2 MiSTer test patch to the title-reveal WHPR.neo."""
import argparse
from hashlib import sha256
from pathlib import Path


PUBLISHED = '82745505375928419d6ed211a8f50d26b07090869999b8add2f2656e9626eca5'
CANDIDATE = '524e783a8bef748f0fb6909051fbc26241826bc01907503c0b7504228d99f4dd'
PATCH = '752e4859553bceab45f33c33dba6e01f0620cd110b0052213bfda22cfdbceffb'


def apply(source):
    data = bytearray(source.read_bytes())
    if sha256(data).hexdigest() != PUBLISHED:
        raise ValueError('Source WHPR.neo SHA-256 mismatch')
    delta = Path(__file__).with_name('WHPR_Raster_MiSTer.ips').read_bytes()
    if sha256(delta).hexdigest() != PATCH:
        raise ValueError('IPS patch SHA-256 mismatch')
    # This pinned IPS consists of literal records within the program area.
    cursor = 5
    while delta[cursor:cursor + 3] != b'EOF':
        offset = int.from_bytes(delta[cursor:cursor + 3], 'big')
        size = int.from_bytes(delta[cursor + 3:cursor + 5], 'big')
        cursor += 5
        data[offset:offset + size] = delta[cursor:cursor + size]
        cursor += size
    if sha256(data).hexdigest() != CANDIDATE:
        raise ValueError('Candidate WHPR.neo SHA-256 mismatch')
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Title-reveal WHPR.neo')
    parser.add_argument('output', type=Path, help='New .neo output path')
    args = parser.parse_args()
    created = False
    try:
        data = apply(args.source)
        with args.output.open('xb') as file:
            created = True
            file.write(data)
    except (OSError, ValueError) as error:
        if created:
            try:
                args.output.unlink()
            except OSError as cleanup_error:
                parser.exit(1, f'{error}\nCould not remove incomplete output: {cleanup_error}\n')
        parser.exit(1, f'{error}\n')
    print(f'{args.output}\nSHA-256 {CANDIDATE}')


if __name__ == '__main__':
    main()
