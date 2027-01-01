from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from quote_release_gate import exact_traces, TRACE_FILES

class QuoteReleaseGateTests(unittest.TestCase):
    def test_exact_trace_rejects_missing_empty_changed(self):
        with TemporaryDirectory() as d:
            a,b=(Path(d)/label for label in ('a','b'));a.mkdir();b.mkdir()
            for name in TRACE_FILES:
                for folder in (a,b):(folder/name).write_bytes(b'header\nrow\n')
            self.assertEqual(len(exact_traces(a,b)),7)
            (b/TRACE_FILES[0]).write_bytes(b'header\nother\n')
            with self.assertRaises(ValueError):exact_traces(a,b)
            for folder in (a,b):(folder/TRACE_FILES[0]).write_bytes(b'')
            with self.assertRaises(ValueError):exact_traces(a,b)
            (b/TRACE_FILES[0]).unlink()
            with self.assertRaises(OSError):exact_traces(a,b)

if __name__=='__main__':unittest.main()
