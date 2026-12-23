from datetime import date
from io import BytesIO
from pathlib import Path
import sys
from unittest import TestCase
from unittest.mock import call, patch
from urllib.error import HTTPError, URLError
from urllib.request import Request
from zipfile import ZipFile
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from bike_share import open_source, extract, catalog, load_config, summarize, validate


class BikeShareTests(TestCase):
    def test_catalog_new_year_and_licence(self):
        config = load_config()['systems']['ba']
        url = config['prefix']+'2031.zip'
        data = {'license_id':config['licence'], 'resources':[
            {'url':url}, {'url':url.replace('recorridos-realizados','usuarios')}]}
        self.assertEqual(catalog(config,data,2024,2031), {'2031':url})
        data['license_id'] = 'changed'
        with self.assertRaises(ValueError):
            catalog(config,data,2024,2031)

    def test_only_the_local_start_is_used(self):
        stream = BytesIO()
        with ZipFile(stream, 'w') as z:
            z.writestr('Jan.csv','\ufeffID,START_TIME\na,2025-01-31 23:59:59\nb,2025-01-31 23:30:12\n')
            z.writestr('Feb.csv','Start_Time,ID\n2025-02-01 00:12:44,c\n')
            z.writestr('__MACOSX/._Feb.csv','bad data')
        record = summarize(stream,'Start_Time','2025')
        self.assertEqual(record['count'], 3)
        self.assertEqual(record['days']['2025-01-31'][23], 2)
        self.assertEqual(record['days']['2025-02-01'][0], 1)

    def test_invalid_schema_and_dropped_day_rejected(self):
        stream = BytesIO()
        with ZipFile(stream, 'w') as z:
            z.writestr('Trips.csv','Start_Time\n01/01/2024 04:15\n')
        with self.assertRaises(ValueError):
            summarize(stream,'Start_Time','2024')
        days = {f'2025-01-{i:02d}':[100]*24 for i in range(1,30)}
        old = dict(days=days,count=29*2400)
        validate(old,None,'2025',date(2025,2,1))
        new = dict(days=dict(list(days.items())[1:]),count=28*2400)
        with self.assertRaises(ValueError):
            validate(new,old,'2025',date(2025,2,1))

    @patch("bike_share.time.sleep")
    @patch("bike_share.urlopen")
    def test_retry_keeps_the_same_archive_and_conditional_request(self, get, sleep):
        url = "https://example.org/2026.zip"
        old = {"url":url, "etag":"original"}
        get.side_effect = [HTTPError(url,503,"Unavailable",{},None),
                           URLError(TimeoutError()), HTTPError(url,304,"Unchanged",{},None)]
        self.assertIs(extract({"name":"Test"},url,"2026",old),old)
        self.assertEqual(sleep.call_args_list,[call(5),call(20)])
        self.assertEqual(get.call_count,3)
        self.assertEqual(get.call_args_list,[get.call_args]*3)
        self.assertEqual(get.call_args.args[0].get_header("If-none-match"),"original")

    @patch("bike_share.time.sleep")
    def test_retries_are_bounded_and_honour_denials_and_server_waits(self, sleep):
        request = Request("https://example.org/catalogue")
        for code, headers in [(403,{}),(429,{}),(503,{"Retry-After":"60"})]:
            with patch("bike_share.urlopen",side_effect=HTTPError(request.full_url,code,"",headers,None)) as get:
                with self.assertRaises(HTTPError):
                    open_source(request,60,"Test")
                get.assert_called_once()
        sleep.assert_not_called()
        with patch("bike_share.urlopen",side_effect=ConnectionResetError()) as get:
            with self.assertRaises(ConnectionResetError):
                open_source(request,60,"Test")
            self.assertEqual(get.call_count,3)
            self.assertEqual(sleep.call_count,2)
