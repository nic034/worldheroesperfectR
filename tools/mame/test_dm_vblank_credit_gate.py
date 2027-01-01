import tempfile
import unittest
from pathlib import Path
from dm_vblank_credit_gate import analyze

class CreditGate(unittest.TestCase):
    def check(self,native=False,sp='10f200',poll='ffff',fallback='-1',double=False,bios='80',eligible=None,require_eligible=False):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);c,t,p,l=(root/n for n in ('cad','trace','credit','log'))
            c.write_text('segment,frame,period_cycles,updates,video_irqs,stage\n1,2,100,1,1,16\n')
            pc='eaca' if native else 'eac6'
            t.write_text('segment,frame,cycle,event,pc,counter,mask\n1,2,1,update,e7b2,ffff,ffff\n1,2,10,counter_write,927a,0000,ffff\n'+f'1,2,15,wait,{pc},0000,ffff\n')
            if native:
                p.write_text('segment,frame,cycle,snapshot,actual,poll,sp_entry,sp_poll,fallback,bios_mode,input1,input2,hitstop1,hitstop2'+(',eligible_read' if eligible is not None else '')+'\n'+f'1,2,15,ffff,0000,{poll},10f200,{sp},{fallback},{bios},00,00,0,0'+(f',{eligible}' if eligible is not None else '')+'\n')
            else:p.write_text('segment,frame,cycle,snapshot,actual\n1,2,15,ffff,0000\n')
            l.write_text('VBLANK_CREDIT_SUMMARY count=1\n')
            return analyze(c,t,p,l,native=native,require_eligible=require_eligible)
    def test_diagnostic_credit(self):
        r=self.check();self.assertEqual(r['status'],'PASS');self.assertEqual(r['credit_count'],1)
    def test_native_credit(self):
        r=self.check(native=True);self.assertEqual(r['status'],'PASS');self.assertEqual(r['credit_count'],1)
    def test_stack_imbalance(self):
        self.assertEqual(self.check(native=True,sp='10f202')['status'],'INCOMPLETE')
    def test_wrong_credit_poll(self):
        self.assertEqual(self.check(native=True,poll='0000')['status'],'INCOMPLETE')
    def test_fallback(self):
        r=self.check(native=True,poll='0000',fallback='0');self.assertEqual(r['status'],'PASS');self.assertEqual(r['fallbacks'],1)
    def test_aes_credit_is_not_eligible(self):
        self.assertEqual(self.check(native=True,bios='00')['status'],'INCOMPLETE')
    def test_eligible_credit(self):
        r=self.check(native=True,eligible=0,require_eligible=True);self.assertEqual(r['status'],'PASS');self.assertEqual(r['eligible_reads'],1)
    def test_eligible_missing(self):
        self.assertEqual(self.check(native=True,require_eligible=True)['status'],'INCOMPLETE')
    def test_eligible_natural_crossing(self):
        r=self.check(native=True,eligible=65535,fallback='65535',require_eligible=True);self.assertEqual(r['status'],'PASS');self.assertEqual(r['natural_crossings'],1)
    def test_eligible_invalid_credit(self):
        self.assertEqual(self.check(native=True,eligible=65535,require_eligible=True)['status'],'INCOMPLETE')
    def test_eligible_invalid_fallback(self):
        self.assertEqual(self.check(native=True,eligible=65535,poll='0000',fallback='0',require_eligible=True)['status'],'INCOMPLETE')
if __name__=='__main__':unittest.main()
