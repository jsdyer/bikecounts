from datetime import date
from io import BytesIO
from pathlib import Path
import sys
from unittest import TestCase
from zipfile import ZipFile
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from bike_share import catalog, load_config, summarize, validate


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
