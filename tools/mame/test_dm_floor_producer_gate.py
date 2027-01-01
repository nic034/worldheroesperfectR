import unittest
from dm_floor_producer_gate import analyze

def record(**overrides):
    data=dict(loops=2,rows=160,plain=79,wave=79,user=0,flag_changes=0,errors=0,incomplete=0)
    data.update(overrides)
    return 'FLOOR_LOOP '+' '.join(f'{k}={v}' for k,v in data.items())

class FloorProducerTests(unittest.TestCase):
    def test_pass(self): self.assertEqual(analyze(record())['status'],'PASS')
    def test_no_coverage(self): self.assertEqual(analyze(record(loops=0,rows=0,plain=0,wave=0))['status'],'INCOMPLETE')
    def test_arithmetic_error(self): self.assertEqual(analyze(record(errors=1))['status'],'FAIL')
    def test_changed_flag(self): self.assertEqual(analyze(record(flag_changes=1))['status'],'FAIL')
    def test_user_stack(self): self.assertEqual(analyze(record(user=1))['status'],'FAIL')
    def test_short_rows(self): self.assertEqual(analyze(record(rows=159))['status'],'FAIL')
    def test_incomplete(self): self.assertEqual(analyze(record(incomplete=1))['status'],'FAIL')
    def test_duplicate(self): self.assertEqual(analyze(record()+'\n'+record())['status'],'INCOMPLETE')
    def test_missing(self): self.assertEqual(analyze('')['status'],'INCOMPLETE')
    def test_malformed(self): self.assertEqual(analyze(record()+' junk')['status'],'INCOMPLETE')
    def test_lua_error(self): self.assertEqual(analyze(record()+'\n[LUA ERROR] test')['status'],'INCOMPLETE')
