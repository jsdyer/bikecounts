from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from bridge_weather import CHANNELS, STATION, join, summarize


class BridgeWeatherTests(unittest.TestCase):
    def test_missing_channels_and_trace_excluded_zero_count_retained(self):
        complete = {k:0 for k in CHANNELS}
        partial = dict(complete)
        partial.pop(next(iter(partial)))
        counts = {'2023-01-01':complete,'2023-01-02':partial,'2023-01-03':complete}
        weather = {'features':[{'properties':{'CLIMATE_IDENTIFIER':STATION,'LOCAL_DATE':d,
                    'TOTAL_PRECIPITATION':0,'TOTAL_PRECIPITATION_FLAG':flag}}
                    for d,flag in [('2023-01-01',None),('2023-01-03','T')]]}
        result = join(counts,weather,'2023-01-04')
        self.assertEqual(result['rows'],[['2023-01-01',0,0]])
        self.assertEqual((result['incomplete'],result['no_weather']), (1,1))

    def test_equal_group_weights_and_unmatched_weekdays(self):
        rows = [['2023-01-02',10,0],['2023-01-09',30,0],['2023-01-16',10,1],
                ['2023-01-03',70,1],['2023-01-10',90,0],['2023-01-04',500,0]]
        self.assertEqual(summarize(rows),(55,40,3,2))
