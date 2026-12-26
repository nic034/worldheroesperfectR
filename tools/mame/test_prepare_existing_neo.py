#!/usr/bin/env python3
"""ROM-free negative controls for the owner-supplied NEO test container mapper."""
import hashlib
from pathlib import Path
import struct
import tempfile
import unittest
from prepare_existing_neo import convert, SIZES


class ExistingNeoTests(unittest.TestCase):
    def run_rejected(self, payload, expected, message):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);src=base/'existing.neo';src.write_bytes(payload)
            with self.assertRaisesRegex(ValueError,message):
                convert(src,base/'template.xml',expected,base/'out')
            self.assertFalse((base/'out').exists())

    def test_hash_rejected_before_output(self):
        self.run_rejected(b'user input', '0'*64, 'SHA-256 mismatch')

    def test_unrecognized_container_rejected(self):
        data=b'not a NEO image';self.run_rejected(data,hashlib.sha256(data).hexdigest(),'not a complete NEO')

    def test_truncated_payload_never_padded(self):
        head=bytearray(4096);head[:4]=b'NEO\1';struct.pack_into('<6I',head,4,*SIZES)
        self.run_rejected(head,hashlib.sha256(head).hexdigest(),'unexpected compact NEO region sizes')


if __name__=='__main__':unittest.main()
