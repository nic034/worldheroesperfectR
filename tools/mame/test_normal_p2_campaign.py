#!/usr/bin/env python3
"""AES solo-P2 Normal campaign using the pinned Normal host oracle."""

from pathlib import Path

import test_normal_campaign as normal

normal.LUA = Path(__file__).with_name('normal_p2_campaign.lua')
normal.PROFILES = {'aes': normal.PROFILES['aes']}
_fingerprints = normal.fingerprints


def fingerprints(args):
    pins = _fingerprints(args)
    pins['p2_host_sha256'] = normal.sha256_file(Path(__file__))
    return pins


normal.fingerprints = fingerprints

if __name__ == '__main__':
    raise SystemExit(normal.main())
