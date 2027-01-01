import unittest
from cpu_recovery import (CPU_ORIGIN, CPU_LIMIT, CPU_PAYLOAD, CPU_NEW, CPU_OLD,
                          CPU_HOOK, DM_BANKS, ANCHORS, cpu_program)

class CPURecoveryTest(unittest.TestCase):
    def fixture(self):
        p=bytearray(0x800000)
        for b in DM_BANKS:
            base=b*0x100000
            for at,data in ANCHORS.items():p[base+at:base+at+len(data)]=data
            p[base+CPU_HOOK:base+CPU_HOOK+len(CPU_OLD)]=CPU_OLD
        return p
    def test_exact_delta(self):
        p=self.fixture();out=cpu_program(p,CPU_PAYLOAD)
        expected=bytearray(p);expected[CPU_ORIGIN:CPU_LIMIT]=CPU_PAYLOAD
        for b in DM_BANKS:
            at=b*0x100000+CPU_HOOK;expected[at:at+len(CPU_NEW)]=CPU_NEW
        self.assertEqual(out,expected)
        self.assertEqual(sum(a!=b for a,b in zip(p,out)),118)
    def test_occupied_space(self):
        p=self.fixture();p[CPU_ORIGIN]=1
        with self.assertRaises(ValueError):cpu_program(p)
    def test_wrong_code(self):
        p=self.fixture();p[3*0x100000+CPU_HOOK]=0
        with self.assertRaises(ValueError):cpu_program(p)
    def test_wrong_continuation(self):
        p=self.fixture();p[7*0x100000+next(iter(ANCHORS))]=0
        with self.assertRaises(ValueError):cpu_program(p)
    def test_encoding_mismatch(self):
        with self.assertRaises(ValueError):cpu_program(self.fixture(),b'\x00'*len(CPU_PAYLOAD))
