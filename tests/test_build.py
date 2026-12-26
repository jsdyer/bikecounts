import json
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from build import ROOT, build, metadata

class BuildTests(unittest.TestCase):
    def test_saved_results_have_canonical_sources_and_real_rows(self):
        build()
        examples=json.loads((ROOT/'config/explorer.json').read_text())['examples']
        paths=['','stations/','results/']+['results/'+p['slug']+'/' for p in examples]
        tool=metadata()
        sitemap=ElementTree.parse(ROOT/'dist/sitemap.xml')
        urls=[n.text for n in sitemap.findall('.//{*}loc')]
        self.assertEqual(urls,['https://coolcode.ca'+tool['url']+p for p in paths+['results/burrard-bridge-wet-dry-days/','bike-share/','journeys/']])
        for p,url in zip(paths,urls):
            html=(ROOT/'dist'/p/'index.html').read_text()
            self.assertIn('rel="canonical" href="'+url+'"',html)
            self.assertIn('data-coolcode-commitments',html)
            self.assertIn('Sources and coverage',html)
            self.assertNotIn('{{',html)
            if p not in ('','stations/','results/'):
                self.assertIn('<tbody id="records"><tr>',html)
                self.assertIn('Explore all matching records',html)

    def test_share_page_uses_the_common_header_and_separate_sources(self):
        build()
        html=(ROOT/'dist/bike-share/index.html').read_text()
        self.assertIn('href="/bikecounts/">Bike Counts</a>', html)
        self.assertIn('href="../bike-share/" aria-current="page"', html)
        self.assertIn('rel="canonical" href="https://coolcode.ca/bikecounts/bike-share/"', html)
        self.assertIn('data-coolcode-commitments', html)
        self.assertIn('Contains information licensed under the', html)
        self.assertIn('creativecommons.org/licenses/by/2.5/ar/', html)
        self.assertNotIn('workbook', html)
        self.assertIn('href="bike-share/#nights"', (ROOT/'dist/index.html').read_text())
        self.assertIn('id="night-example"',html)
        self.assertIn('to 2,520 in the midnight hour',html)
        self.assertIn('to 1,353 in the midnight hour',html)
        self.assertIn('TOR202511010',html)
        self.assertNotIn('{{', html)

    def test_directory_links_every_named_location_once(self):
        from urllib.parse import urlencode
        from html import escape
        build()
        page=(ROOT/'dist/stations/index.html').read_text()
        for city in json.loads((ROOT/'web/data/index.json').read_text())['cities']:
            data=json.loads((ROOT/'web/data'/(city+'.json')).read_text())
            for name in {row[0] for row in data['series']}:
                link=escape(urlencode(dict(city=city,site=name)))
                self.assertEqual(page.count('?'+link+'"'),1,name)

    def test_coverage_matches_all_publishable_cities(self):
        index=json.loads((ROOT/'web/data/index.json').read_text())
        self.assertEqual(index['count'],sum(info['count'] for info in index['cities'].values()))
        for city,info in index['cities'].items():
            data=json.loads((ROOT/'web/data'/(city+'.json')).read_text())
            self.assertTrue(data['rows'])
            self.assertGreater(info['count'],0)

    def test_burrard_date_is_independent_of_municipal_refresh(self):
        build()
        data = ROOT / 'web/data'
        comparison = json.loads((data/'burrard-weather.json').read_text())
        latest = json.loads((data/'index.json').read_text())['checked_at']
        html = (ROOT/'dist/results/burrard-bridge-wet-dry-days/index.html').read_text()
        self.assertEqual('Earlier comparison retained.' in html, comparison['checked'] < latest)
        self.assertIn(comparison['checked'],html)
