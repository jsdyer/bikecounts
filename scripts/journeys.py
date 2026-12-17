"""Toronto station pairs. Never publish ride, bicycle or rider identifiers."""
from collections import Counter, defaultdict
import csv
from datetime import datetime
from hashlib import sha256
from io import TextIOWrapper
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen
from zipfile import ZipFile
from network import AGENT

HOME = Path(__file__).resolve().parents[1]
CONFIG = json.loads((HOME/'config/journeys.json').read_text())
INTEGER = re.compile(r'([1-9][0-9]{0,7})(?:\.0+)?')
FIELDS = ('trip_id','start_time','start_station_id','start_station_name','end_station_id','end_station_name')


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def as_id(token):
    if not token:
        return 0
    m = INTEGER.fullmatch(token)
    require(m, 'Unexpected station number')
    return int(m[1])


def name(value):
    return ' '.join(value.split())


def dump(path, record):
    raw = (json.dumps(record, ensure_ascii=False, separators=(',',':'))+'\n').encode()
    path.write_bytes(raw)
    return sha256(raw).hexdigest()


def bands(config):
    hours = [2]*24
    for i, key in enumerate(('morning','evening')):
        start,end = config[key]
        require(0 <= start < end <= 24 and set(hours[start:end]) == {2}, 'Invalid or overlapping time bands')
        hours[start:end] = [i]*(end-start)
    return hours


def count_pairs(stream, year, config=CONFIG):
    times = bands(config)
    starts = defaultdict(lambda: [0]*24)
    names = defaultdict(Counter)
    observed = defaultdict(lambda: [0,0,0])
    seen = {}
    repeated = outside = 0
    by_file = {}
    with ZipFile(stream) as archive:
        files = [e for e in archive.infolist() if e.filename.lower().endswith('.csv')
                 and not e.filename.startswith('__MACOSX/')]
        require(files and sum(e.file_size for e in files) <= 5_000_000_000, 'Unexpected trip data size')
        for entry in files:
            require(entry.filename not in by_file, 'Repeated monthly CSV')
            # Historical Toronto names use Windows punctuation including byte 0x96.
            with archive.open(entry) as raw:
                rows = csv.reader(TextIOWrapper(raw, encoding='cp1252', newline=''), strict=True)
                header = [s.strip().casefold() for s in next(rows)]
                require(len(header)==len(set(header)) and set(FIELDS)<=set(header), 'Trip fields changed')
                trip,stamp,src,origin,dst,destination = map(header.index,FIELDS)
                n = 0
                for row in rows:
                    if not row:
                        continue
                    require(len(row)==len(header),'Malformed trip row')
                    n += 1
                    ts = datetime.fromisoformat(row[stamp])
                    require(ts.tzinfo is None and len(row[stamp])>=16, 'Expected Toronto local time')
                    if ts.year!=int(year):
                        outside += 1
                        continue
                    # Sparse bitset catches duplicate published trip IDs across files without saving them.
                    ident = int(row[trip])
                    require(0 < ident < 2**32, 'Invalid trip number')
                    chunk = ident >> 16
                    if chunk not in seen:
                        seen[chunk] = bytearray(8192)
                    pos,flag = (ident & 65535) >> 3, 1 << (ident & 7)
                    require(not seen[chunk][pos] & flag, 'Duplicate Toronto trip number')
                    seen[chunk][pos] |= flag
                    a,b = as_id(row[src]), as_id(row[dst])
                    first = name(row[origin])
                    if a and first:
                        names[a][first] += 1
                    starts[row[stamp][:10]][ts.hour] += 1
                    observed[a,b][times[ts.hour]] += 1
                    if a and b and a!=b and first and first==name(row[destination]):
                        repeated += 1
                by_file[entry.filename] = n
    return starts, names, observed, dict(files=by_file, repeated_names=repeated, outside_year=outside)


def publish_year(target, annual, year, inputs, config=CONFIG):
    starts, names, observed, audit = inputs
    require(starts == annual['days'] and audit['outside_year']==annual['outside_year'],
            'Start dates or hours disagree with Toronto bike share')
    require(sum(audit['files'].values()) == annual['count']+audit['outside_year'], 'Source totals disagree')
    allowed = {k for k,labels in names.items() if not any(
        phrase in label.casefold() for label in labels for phrase in config['exclude_names'])}
    pairs = defaultdict(dict)
    unassigned = defaultdict(lambda: [0,0,0])
    loops = defaultdict(lambda: [0,0,0])
    paired = unknown = excluded = same = 0
    for (a,b),counts in observed.items():
        n = sum(counts)
        if (a in names and a not in allowed) or (b in names and b not in allowed):
            excluded += n
        elif a not in allowed or b not in allowed:
            unknown += n
            if a in allowed:
                for i,v in enumerate(counts):
                    unassigned[a][i] += v
        elif a==b:
            same += n
            loops[a] = counts
        else:
            paired += n
            pairs[a][b] = counts
            pairs[b].setdefault(a,[0,0,0])
    require(paired + same + unknown + excluded == annual['count'], 'Trip outcomes disagree')
    require(paired >= .8*annual['count'] and unknown + excluded < .03*annual['count'], 'Review unresolved endpoints')
    buckets = [{} for _ in range(config['buckets'])]
    station_names = {}
    for key in sorted(allowed):
        station_names[key] = [s for s,n in names[key].most_common()]
        outbound = pairs[key]
        links = [[other,*outbound[other],*pairs[other][key]] for other in sorted(outbound)]
        buckets[key % len(buckets)][key] = [loops[key],unassigned[key],links]
    folder = target/year
    folder.mkdir(exist_ok=True,parents=True)
    hashes = [dump(folder/(str(i)+'.json'),bucket) for i,bucket in enumerate(buckets)]
    return dict(**audit, year=year, url=annual['url'], count=annual['count'], first=min(starts), last=max(starts),
                paired=paired, same=same, unknown=unknown, excluded=excluded, names=station_names,
                hashes=hashes, morning=config['morning'], evening=config['evening'])


def station_map(raw, checked):
    network = raw['network']
    require(network['id']=='bixi-toronto', 'Not Toronto')
    stations, seen = {}, set()
    for row in network['stations']:
        number = as_id(str(row['extra']['uid']))
        key = row['id']
        require(number and number not in stations and key not in seen and re.fullmatch('[0-9a-f]{32}', key),
                'Duplicate or invalid bike-share key')
        stations[number] = [key, name(row['name'])]
        seen.add(key)
    require(stations, 'No Toronto station IDs')
    return dict(checked=checked, stations=stations)


def make_index(folder, years, checked_at, previous=None, live=None, config=CONFIG):
    # An outage at the optional connection must not suppress valid historical data.
    try:
        if live is None:
            with urlopen(Request(config['station_feed'],headers={'User-Agent': AGENT}),timeout=40) as response:
                live = json.loads(response.read(5_000_000))
        docks = station_map(live, checked_at)
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
        print('Optional station match retained:',type(error).__name__)
        docks = (previous or {}).get('docks', {'checked':None,'stations':{}})
    record = dict(schema=1, checked_at=checked_at, years=years, docks=docks,
                  examples=config['examples'], start=config['start'],
                  count=sum(y['count'] for y in years.values()))
    dump(folder/'index.json', record)


def validate(folder, annual, config=CONFIG):
    meta = json.loads((folder/'index.json').read_text())
    years = meta['years']
    require(meta['schema']==1 and years and set(years)=={y for y in annual if int(y)>=config['first_year']},
            'Review missing journey years')
    require(meta['count']==sum(y['count'] for y in years.values()),'Check source totals')
    for year, info in years.items():
        source = annual[year]
        require(info['year']==year and info['url']==source['url'] and info['count']==source['count']
                and info['first']==min(source['days']) and info['last']==max(source['days'])
                and info['count']==info['paired']+info['same']+info['unknown']+info['excluded']
                and info['count']+source['outside_year']==sum(info['files'].values())
                and info['outside_year']==source['outside_year']
                and info['morning']==config['morning'] and info['evening']==config['evening']
                and len(info['hashes'])==config['buckets'], 'Journey index diverged from trip starts or settings')
        require(all(names and all(names) for names in info['names'].values()),'Missing station label')
        for i,digest in enumerate(info['hashes']):
            raw = (folder/year/(str(i)+'.json')).read_bytes()
            require(sha256(raw).hexdigest()==digest, 'Journey file changed')
    return meta
