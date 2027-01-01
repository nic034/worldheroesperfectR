import unittest
from quote_margin import BANK,BOX,STRIDE,RIGHT,ROWS,COMBAT_BANKS,quote_bank,quote_program


def fixture():
    b=bytearray(BANK)
    for row in range(ROWS):
        i=BOX+row*STRIDE
        e=0x0d if row==0 else 0x2d if row==ROWS-1 else 0x1d
        b[i:i+STRIDE]=bytes((0x70,0x15+row,0xfc,9,0x20,0x20,0xfc,0xb4))+bytes([e])+bytes([e+1])*34+bytes([e+2])+b'\x20\x20\xfe'
    return bytes(b)


class QuoteMarginTests(unittest.TestCase):
    def test_exact_bank_delta(self):
        a=fixture(); b=quote_bank(a)
        self.assertEqual(len(a),len(b))
        self.assertEqual({i for i,(x,y) in enumerate(zip(a,b)) if x!=y},{BOX+row*STRIDE+RIGHT+k for row in range(ROWS) for k in (0,1)})

    def test_exact_compact_program_delta(self):
        a=fixture()*8; b=quote_program(a)
        self.assertEqual(len(b),len(a));self.assertEqual(sum(x!=y for x,y in zip(a,b)),96)
        for k in range(8):
            self.assertEqual(b[k*BANK:(k+1)*BANK],quote_bank(fixture()) if k in COMBAT_BANKS else fixture())

    def test_reject_bad_length(self):
        with self.assertRaises(ValueError):quote_bank(b'')
        with self.assertRaises(ValueError):quote_program(b'')

    def test_reject_each_anchor(self):
        for off in (BOX,BOX+8,BOX+RIGHT,BOX+STRIDE-1):
            a=bytearray(fixture());a[off]^=1
            with self.assertRaises(ValueError):quote_bank(a)

    def test_reject_double_application(self):
        with self.assertRaises(ValueError):quote_bank(quote_bank(fixture()))

if __name__=='__main__':unittest.main()
