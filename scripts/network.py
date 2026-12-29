"""Acquire public source files with full-transfer checks and pagination by object ID."""
import json
import os
import shutil
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

AGENT = 'CoolCode municipal data (+https://coolcode.ca/)'

def download(url, dest, *, attempts=3, timeout=180):
    path = Path(dest)
    cache = os.environ.get('COOLCODE_SOURCE_CACHE')
    if cache and (Path(cache) / path.name).is_file():
        shutil.copyfile(Path(cache) / path.name, path)
        return path
    for attempt in range(attempts):
        try:
            with urlopen(Request(url, headers={'User-Agent': AGENT}), timeout=timeout) as response, path.open('wb') as out:
                if response.status != 200 or response.headers.get('Content-Range'):
                    raise IOError('Expected a complete source file')
                shutil.copyfileobj(response, out)
                expected = response.headers.get('Content-Length')
            if not path.stat().st_size or (expected and path.stat().st_size != int(expected)):
                raise IOError('Incomplete download from '+url)
            return path
        except OSError as exc:
            if attempt + 1 == attempts or (isinstance(exc, HTTPError) and exc.code in (401, 403, 429)):
                raise
            time.sleep(2 ** attempt)


def arcgis_rows(endpoint, where, fields, oid, temp, name):
    cached = os.environ.get('COOLCODE_SOURCE_CACHE')
    if cached and (Path(cached) / name).is_file():
        with (Path(cached) / name).open() as stream:
            for line in stream:
                yield json.loads(line)
        return

    def query(params):
        url = endpoint + '/query?' + urlencode({'f':'json', 'where':where, 'returnGeometry':'false', **params})
        for attempt in range(3):
            try:
                with urlopen(Request(url, headers={'User-Agent':AGENT}), timeout=150) as response:
                    data = json.load(response)
                if 'error' in data:
                    raise ValueError(str(data['error']))
                return data
            except (OSError, ValueError):
                if attempt == 2:
                    raise
                time.sleep(2 ** attempt)

    stats = [{'statisticType':method, 'onStatisticField':oid, 'outStatisticFieldName':'n'+method}
             for method in ('min','max','count')]
    limits = query({'outStatistics':json.dumps(stats)})['features'][0]['attributes']
    low, high, expected = (limits['n'+key] for key in ('min','max','count'))
    if not expected:
        raise ValueError('Empty ArcGIS source')
    width = 12000
    def chunk(start):
        end = min(start + width - 1, high)
        data = query({'where':f'({where}) AND {oid} BETWEEN {start} AND {end}', 'outFields':','.join([oid,*fields]),
                      'orderByFields':oid, 'resultType':'standard', 'resultRecordCount':width})
        rows = [v['attributes'] for v in data['features']]
        ids = [r[oid] for r in rows]
        if data.get('exceededTransferLimit') or ids != sorted(set(ids)) or any(i < start or i > end for i in ids):
            # ArcGIS can mark a full page as truncated even when the requested exclusive ID range is exhausted.
            if not (len(ids) == width and ids == list(range(start, end + 1))):
                raise ValueError('Incomplete ArcGIS result for '+str(start))
        dest = temp / f'{start}.jsonl'
        with dest.open('w') as out:
            for row in rows:
                out.write(json.dumps(row, ensure_ascii=False)+'\n')
        return dest
    count = 0
    with ThreadPoolExecutor(max_workers=3) as pool:
        for path in pool.map(chunk, range(low, high+1, width)):
            with path.open() as stream:
                for line in stream:
                    yield json.loads(line)
                    count += 1
    if count != expected:
        raise ValueError(f'ArcGIS source changed during collection ({count} of {expected} records)')
