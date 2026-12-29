from datetime import date, datetime, timedelta, timezone
import base64
import gzip
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import vps_receipt
import vps_recovery as adapter


class VancouverTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        for name in ("index.json", "vancouver.json", "burrard-weather.json"):
            shutil.copyfile(adapter.DATA/name, self.data/name)
        data = patch.object(adapter, "DATA", self.data)
        data.start()
        self.addCleanup(data.stop)
        self.index = self.read("index.json")
        self.city = self.index["cities"]["vancouver"]
        self.report = self.read("vancouver.json")
        self.comparison = self.read("burrard-weather.json")
        last = max(self.city["checked_at"], self.comparison["checked"])
        self.day = (date.fromisoformat(last) + timedelta(days=1)).isoformat()
        self.stamp = self.day + "T12:00:00Z"
        self.evidence = {"vancouver": adapter.city_digest(self.report, self.city),
                         "burrard": adapter.bridge_digest(self.comparison)}

    def read(self, filename):
        return json.loads((self.data/filename).read_text())

    def test_both_digests_match_and_only_local_clocks_advance(self):
        body = {"v":1,"repo":"jsdyer/bikecounts","checked_at":self.stamp,"evidence":self.evidence}
        encoded = base64.b64encode(gzip.compress(json.dumps(body).encode())).decode()
        now = datetime.strptime(self.stamp,"%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        adapter.apply(*vps_receipt.decode(encoded,body["repo"],now))
        self.city.update(checked_at=self.day,retained=False)
        self.comparison["checked"] = self.day
        self.assertEqual(self.read("index.json"), self.index)
        self.assertEqual(self.read("burrard-weather.json"),self.comparison)
        self.assertEqual(self.read("vancouver.json"),self.report)
        with self.assertRaisesRegex(ValueError, "No newer"):
            adapter.apply(self.evidence, self.stamp)
        for repo, at in [("jsdyer/other",now),(body["repo"],now+timedelta(minutes=91))]:
            with self.assertRaises(ValueError):
                vps_receipt.decode(encoded,repo,at)

    def test_mismatch_in_either_file_prevents_all_writes(self):
        self.report["rows"][0][2] += 1
        bad_city = adapter.city_digest(self.report,self.city)
        self.comparison["rows"][0][1] += 1
        bad_bridge = adapter.bridge_digest(self.comparison)
        before = {p.name:p.read_bytes() for p in self.data.iterdir()}
        for evidence in [{},{**self.evidence,"checked_at":self.stamp},
                         {**self.evidence,"vancouver":bad_city},{**self.evidence,"burrard":bad_bridge}]:
            with self.assertRaises(ValueError):
                adapter.apply(evidence,self.stamp)
        self.assertEqual(before,{p.name:p.read_bytes() for p in self.data.iterdir()})

    def test_bridge_only_keeps_city_date(self):
        adapter.apply({"burrard":self.evidence["burrard"]},self.stamp)
        self.assertEqual(self.read("index.json"),self.index)
        self.assertEqual(self.read("burrard-weather.json")["checked"],self.day)

    @patch.dict("os.environ", {"COOLCODE_SOURCE_CACHE":""})
    def test_early_refusal_attempts_the_other_workbook_once(self):
        b = adapter.bridge_weather
        counts = {day:dict.fromkeys(b.CHANNELS,1) for day in ("2022-03-01","2022-03-08")}
        weather = {"features":[{"properties":{"LOCAL_DATE":day, "CLIMATE_IDENTIFIER":b.STATION,
                   "TOTAL_PRECIPITATION":i, "TOTAL_PRECIPITATION_FLAG":None}} for i,day in enumerate(counts)]}
        def download(url, path, **kwargs):
            self.assertEqual(kwargs, {"attempts":1, "timeout":40})
            if url == adapter.refresh.SITE_WORKBOOK:
                raise HTTPError(url,403,"Denied",{},None)
            return path
        with (patch("refresh.download",side_effect=download) as get,
              patch("bridge_weather.load_counts",return_value=counts),
              patch("bridge_weather.climate",return_value=weather)):
            evidence = adapter.collect()
        self.assertEqual([c.args[0] for c in get.call_args_list],[adapter.refresh.SITE_WORKBOOK,b.WORKBOOK])
        self.assertEqual(evidence,{"burrard":adapter.bridge_digest(b.join(counts,weather,None))})

    def test_caches_and_incomplete_data_never_count(self):
        with patch.dict("os.environ",{"COOLCODE_SOURCE_CACHE":str(self.data)}):
            with self.assertRaises(ValueError):
                adapter.collect()
        with self.assertRaises(ValueError):
            adapter.city_digest(self.report,{**self.city,"count":self.city["count"]-1})
        with self.assertRaises(ValueError):
            adapter.bridge_digest({**self.comparison,"rows":self.comparison["rows"][1:]})

    @patch.dict("os.environ", {"COOLCODE_SOURCE_CACHE":""})
    def test_bad_weather_preserves_only_complete_city_evidence(self):
        def both(folder, counts, *, fetch):
            counts.__dict__.update(self.city)
            counts.report = lambda: self.report
        with (patch('refresh.vancouver', side_effect=both),
              patch('bridge_weather.load_counts',return_value={"2022-03-01":{}}),
              patch('bridge_weather.climate',side_effect=ValueError('Incomplete ECCC daily response')) as climate):
            evidence = adapter.collect()
            self.assertEqual(evidence, {"vancouver":self.evidence["vancouver"]})
            climate.assert_called_once_with("2022-03-01","2022-03-01",timeout=45)
            adapter.apply(evidence, self.stamp)
            self.assertEqual(self.read("burrard-weather.json"),self.comparison)
            self.assertEqual(self.read("index.json")["cities"]["vancouver"]["checked_at"],self.day)

    @patch.dict("os.environ", {"COOLCODE_SOURCE_CACHE":""})
    def test_vps_timeouts_are_not_retried_and_weather_requires_an_independent_basis(self):
        with patch('network.urlopen', side_effect=TimeoutError()) as get:
            with self.assertRaises(TimeoutError):
                adapter.collect()
            self.assertEqual(get.call_count, 1)
            self.assertEqual(get.call_args.kwargs['timeout'], 40)
        with (patch('refresh.download',side_effect=[HTTPError(adapter.refresh.SITE_WORKBOOK,403,"",{},None),None]),
              patch('bridge_weather.load_counts',return_value={"2022-03-01":{}}),
              patch('bridge_weather.climate',side_effect=ValueError('Incomplete ECCC daily response'))):
            with self.assertRaisesRegex(ValueError,'Incomplete ECCC'):
                adapter.collect()

    @patch.dict("os.environ", {"COOLCODE_SOURCE_CACHE":""})
    def test_partial_and_rate_limited_workbooks_do_not_count(self):
        from io import BytesIO
        for status, headers in [(206,{}), (200,{"Content-Range":"bytes 0-3/8"})]:
            stream = BytesIO(b"data")
            stream.status, stream.headers = status, headers
            with patch('network.urlopen', return_value=stream), self.assertRaisesRegex(OSError,'complete'):
                adapter.workbook(adapter.refresh.SITE_WORKBOOK, self.data/"book.xlsx")
        with patch('network.urlopen',side_effect=HTTPError(adapter.refresh.SITE_WORKBOOK,429,"",{},None)) as get:
            with self.assertRaises(HTTPError):
                adapter.refresh.download(adapter.refresh.SITE_WORKBOOK,self.data/"book.xlsx")
            self.assertEqual(get.call_count,1)
