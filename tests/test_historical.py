import json
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from refresh import retain_historical_workbooks

class PublishedArchiveTests(unittest.TestCase):
    def test_unavailable_workbook_keeps_its_source_date_and_bytes_across_retries(self):
        with tempfile.TemporaryDirectory() as name:
            base=Path(name)
            target=base/'staged'
            target.mkdir()
            source=base/'vancouver.json'
            source.write_text('{"rows":[[0,"2024-09",0,1,30]],"series":[["Site","East","Workbook"]]}')
            previous={'checked_at':'2026-11-30','cities':{'vancouver':{'last':'2024-09-19','count':1,'series':1}}}
            entry=retain_historical_workbooks(base,target,{'name':'Vancouver'},previous)
            self.assertTrue(entry['retained'])
            self.assertEqual(entry['checked_at'],'2026-11-30')
            again=retain_historical_workbooks(base,target,{}, {'checked_at':'2026-12-20','cities':{'vancouver':entry}})
            self.assertEqual(again['checked_at'],'2026-11-30')
            self.assertEqual(source.read_bytes(),(target/source.name).read_bytes())
