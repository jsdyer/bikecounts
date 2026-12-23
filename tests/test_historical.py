import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import refresh
import network
from refresh import retain_historical_workbooks

class PublishedArchiveTests(unittest.TestCase):
    def test_declined_workbook_is_not_retried(self):
        url = refresh.SITE_WORKBOOK
        with tempfile.TemporaryDirectory() as name, patch('network.urlopen', side_effect=HTTPError(url,403,'',{},None)) as get:
            with self.assertRaises(HTTPError):
                network.download(url, Path(name)/'book.xlsx')
            self.assertEqual(get.call_count, 1)

    def test_site_workbook_denial_does_not_block_an_independent_burrard_check(self):
        with tempfile.TemporaryDirectory() as name, patch.object(refresh,'ROOT',Path(name)), patch('builtins.print'):
            base=Path(name)
            dest=base/'web/data'
            dest.mkdir(parents=True)
            (base/'config').mkdir()
            refresh.save(base/'config/explorer.json',{'cities':{'vancouver':{}}})
            refresh.save(dest/'index.json', {'checked_at':'2026-11-30','cities':{'vancouver':{'last':'2024-03-17','count':1,'series':1}}})
            refresh.save(dest/'vancouver.json', {'rows':[[0,'2024-03',2,1,31]],'series':[['Site','East','Workbook']]})
            previous=(dest/'vancouver.json').read_bytes()
            bridge=dest/'burrard-weather.json'
            day='2024-03-17'
            refresh.save(bridge,dict(first=day,last=day,counter_days=1,checked='2026-12-01',rows=[[day,2,1]]))
            original=bridge.read_bytes()
            def deny(url,path):
                raise HTTPError(url,403,'',{},None)
            with patch('refresh.download',side_effect=deny) as get:
                refresh.refresh()
                self.assertEqual([c.args[0] for c in get.call_args_list],[refresh.SITE_WORKBOOK,refresh.bridge_weather.WORKBOOK])
                self.assertEqual(bridge.read_bytes(),original)
            def permit_directional(url,path):
                if url==refresh.SITE_WORKBOOK:
                    deny(url,path)
                self.assertEqual(url,refresh.bridge_weather.WORKBOOK)
                return path
            counts={day:dict.fromkeys(refresh.bridge_weather.CHANNELS,1)}
            weather={'features':[{'properties':{'CLIMATE_IDENTIFIER':refresh.bridge_weather.STATION,'LOCAL_DATE':day,
                        'TOTAL_PRECIPITATION':1,'TOTAL_PRECIPITATION_FLAG':None}}]}
            with (patch('refresh.download',side_effect=permit_directional),
                  patch('bridge_weather.load_counts',return_value=counts),
                  patch('bridge_weather.climate',return_value=weather)):
                refresh.refresh()
                index=json.loads((dest/'index.json').read_text())
                self.assertEqual(index['cities']['vancouver']['checked_at'],'2026-11-30')
                self.assertEqual((dest/'vancouver.json').read_bytes(),previous)
                self.assertEqual(json.loads(bridge.read_text())['checked'],index['checked_at'])
                self.assertEqual(json.loads(bridge.read_text())['rows'],[[day,4,1]])
                refresh.save(bridge,dict(first=day,last=day,counter_days=2,checked='2026-12-01',rows=[[day,2,1]]))
                with self.assertRaisesRegex(ValueError,'coverage fell'):
                    refresh.refresh()
                self.assertEqual(json.loads(bridge.read_text())['checked'],'2026-12-01')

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

    def test_burrard_only_requires_both_live_sources_and_preserves_other_checks(self):
        with tempfile.TemporaryDirectory() as name, patch.object(refresh,'ROOT',Path(name)):
            dest=Path(name)/'web/data'
            dest.mkdir(parents=True)
            day='2024-03-17'
            comparison=dest/'burrard-weather.json'
            refresh.save(comparison,dict(first=day,last=day,counter_days=1,checked='2026-12-01',rows=[[day,2,1]]))
            refresh.save(dest/'index.json',{'checked_at':'2026-12-20'})
            before={p.name:p.read_bytes() for p in dest.iterdir()}
            with patch.dict('os.environ',{'COOLCODE_SOURCE_CACHE':name}):
                with self.assertRaisesRegex(ValueError,'Unset'):
                    refresh.refresh_burrard()
            with (patch.dict('os.environ',{'COOLCODE_SOURCE_CACHE':''}),
                  patch('refresh.download') as download,
                  patch('bridge_weather.load_counts',return_value={day:dict.fromkeys(refresh.bridge_weather.CHANNELS,1)}),
                  patch('bridge_weather.climate',side_effect=TimeoutError()) as climate):
                with self.assertRaises(TimeoutError):
                    refresh.refresh_burrard()
                self.assertEqual(before,{p.name:p.read_bytes() for p in dest.iterdir()})
                climate.side_effect=None
                climate.return_value={'features':[{'properties':{'CLIMATE_IDENTIFIER':refresh.bridge_weather.STATION,
                    'LOCAL_DATE':day,'TOTAL_PRECIPITATION':1,'TOTAL_PRECIPITATION_FLAG':None}}]}
                refresh.refresh_burrard()
                self.assertEqual(download.call_args.args[0],refresh.bridge_weather.WORKBOOK)
            self.assertEqual(json.loads(comparison.read_text())['rows'],[[day,4,1]])
            self.assertEqual(before['index.json'],(dest/'index.json').read_bytes())
