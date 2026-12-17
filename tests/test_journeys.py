import csv
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import journeys as j
import bike_share as share


def archive(*groups):
    raw=io.BytesIO()
    with zipfile.ZipFile(raw,'w') as z:
        for i,rows in enumerate(groups):
            out=io.StringIO()
            writer=csv.writer(out)
            writer.writerow(['Start_Station_Name','End_Station_Name','Trip_Id','Start_Time','Start_Station_Id','End_Station_Id'])
            writer.writerows(rows)
            z.writestr(f'month{i}.csv',out.getvalue().encode('cp1252'))
    return raw


def trip(n=1, a='105', b='207.0', hour=6, label='A, Musée – East'):
    return [label,label,n,f'2025-01-03 {hour:02d}:00',a,b]


class JourneyTests(unittest.TestCase):
    def test_groups_by_station_number_not_the_repeated_name(self):
        raw=archive([trip(i) for i in range(1,100)],[
            trip(100,'207','105',16,'Union'),
            trip(101,b='105',hour=10),trip(102,b='',hour=20),
            trip(103,'345','105',18,'Bike warehouse')])
        inputs=j.count_pairs(raw,'2025')
        annual=dict(url='test',**share.summarize(raw,'start_time','2025'))
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)
            info=j.publish_year(path,annual,'2025',inputs)
            self.assertEqual((info['paired'],info['unknown'],info['same'],info['excluded']),(100,1,1,1))
            self.assertEqual(info['repeated_names'],101)
            self.assertEqual(info['names'][105],['A, Musée – East'])
            self.assertEqual(info['names'][207],['Union'])
            data=json.loads((path/'2025'/f"{105 % j.CONFIG['buckets']}.json").read_text())
            self.assertEqual(data['105'],[[0,0,1],[0,0,1],[[207,99,0,0,0,1,0]]])
            annual['days']['2025-01-03'][9]+=1
            with self.assertRaisesRegex(ValueError,'hours disagree'):
                j.publish_year(path,annual,'2025',inputs)

    def test_duplicate_trip_or_malformed_number_fails(self):
        with self.assertRaisesRegex(ValueError,'Duplicate Toronto trip'):
            j.count_pairs(archive([trip()],[trip()]),'2025')
        with self.assertRaisesRegex(ValueError,'Unexpected station'):
            j.count_pairs(archive([trip(b='12.34')]),'2025')
        with self.assertRaisesRegex(ValueError,'overlapping'):
            j.bands(dict(morning=[6,10],evening=[9,14]))

    def test_ambiguous_station_directory_is_rejected(self):
        row={'id':'1'*32,'name':'X','extra':{'uid':'105'}}
        raw={'network':{'id':'bixi-toronto','stations':[row,row]}}
        with self.assertRaisesRegex(ValueError,'Duplicate or invalid'):
            j.station_map(raw,'now')

    def test_every_published_pair_is_mirrored_and_reconciled(self):
        # Keep just one copy of each unmatched link, then release it when its reverse appears.
        folder=ROOT/'web/data/journeys'
        annual=json.loads((ROOT/'web/data/bike-share.json').read_text())['annual']['tor']
        index=j.validate(folder,annual)
        for year,meta in index['years'].items():
            remaining={}
            seen=set()
            same=outgoing=unresolved=0
            for shard in range(len(meta['hashes'])):
                source=json.loads((folder/year/f'{shard}.json').read_text())
                for key,(loops,unknown,links) in source.items():
                    station=int(key)
                    self.assertEqual(station % len(meta['hashes']),shard)
                    seen.add(key)
                    same+=sum(loops)
                    unresolved+=sum(unknown)
                    previous=0
                    for other,m,e,r,rm,re,rr in links:
                        if previous>=other or station==other or min(m,e,r,rm,re,rr)<0:
                            self.fail(f'Bad station connection at {station} in {year}')
                        previous=other
                        outgoing+=m+e+r
                        if str(other) in seen:
                            if remaining.pop((other,station),None)!=(rm,re,rr,m,e,r):
                                self.fail(f'Asymmetric link between {station} and {other} in {year}')
                        else:
                            remaining[station,other]=(m,e,r,rm,re,rr)
            self.assertEqual(set(meta['names']),seen)
            self.assertFalse(remaining)
            self.assertEqual(outgoing,meta['paired'])
            self.assertEqual(same,meta['same'])
            self.assertLessEqual(unresolved,meta['unknown'])
