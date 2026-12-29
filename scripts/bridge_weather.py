"""Pair complete Burrard Bridge counter-days with ECCC local-date precipitation."""
from collections import defaultdict
from datetime import date
from html import escape
import json
import math
from urllib.parse import urlencode
from urllib.request import urlopen

SLUG = 'burrard-bridge-wet-dry-days'
TITLE = 'Burrard Bridge bicycle counts on wet and dry days'
DESCRIPTION = 'Compare Vancouver bicycle passages on days with measurable precipitation and dry days, matched by month, year and day of week.'
STATION = '1108446'
WORKBOOK = 'https://vancouver.ca/files/cov/bike-volume-2021-2024.xlsx'
WEATHER = 'https://api.weather.gc.ca/collections/climate-daily'
SIDES = {'Burrard at Cornwall - '+side+'side - Burrard Bridge' for side in ('East','West')}
CHANNELS = {s+' Cyclist '+d for s in SIDES for d in ('Northbound','Southbound')}


def load_counts(path):
    from openpyxl import load_workbook
    days = defaultdict(dict)
    with path.open('rb') as f:
        book = load_workbook(f, read_only=True,data_only=True)
        try:
            rows = iter(book['City of Vancouver Bike Data'].values)
            headers = next(rows)
            for values in rows:
                r = dict(zip(headers,values))
                if r['Location'] not in SIDES or r['Direction'] not in CHANNELS or r['Volume'] is None:
                    continue
                day = r['date'].date().isoformat()
                counts = days[day]
                value = r['Volume']
                if not isinstance(value,(float,int)) or not math.isfinite(value) or value < 0:
                    raise ValueError(f'Invalid Burrard count {day}')
                if r['Direction'] in counts:
                    raise ValueError(f'Duplicate Burrard direction {day}')
                counts[r['Direction']] = value
        finally:
            book.close()
    if not days:
        raise ValueError('No configured Burrard Bridge series found')
    return days


def climate(first,last,*,timeout=100):
    params = {'CLIMATE_IDENTIFIER':STATION,'datetime':first+'/'+last,'limit':5000,'f':'json'}
    with urlopen(WEATHER+'/items?'+urlencode(params),timeout=timeout) as response:
        if response.status != 200 or response.headers.get('Content-Range'):
            raise ValueError('Expected a complete ECCC daily response')
        series = json.load(response)
    if len(series['features']) != series['numberMatched']:
        raise ValueError('Incomplete ECCC daily response')
    return series


def join(counts, weather, checked):
    precipitation = {}
    for feature in weather['features']:
        p = feature['properties']
        if p['CLIMATE_IDENTIFIER'] != STATION:
            raise ValueError('Unexpected weather station')
        day = p['LOCAL_DATE'][:10]
        flag = p['TOTAL_PRECIPITATION_FLAG']
        value = p['TOTAL_PRECIPITATION']
        if day in precipitation:
            raise ValueError(f'Duplicate ECCC date {day}')
        precipitation[day] = value if flag in (None,'') and value is not None and math.isfinite(value) and value >= 0 else None
    rows, partial, missing = [], 0, 0
    for day, channels in sorted(counts.items()):
        if channels.keys() != CHANNELS:
            partial += 1
            continue
        mm = precipitation.get(day)
        if mm is None:
            missing += 1
            continue
        rows.append([day,round(sum(channels.values()),4),mm])
    if not rows:
        raise ValueError('No complete Burrard station-days with measured precipitation')
    return {'checked':checked,'first':min(counts),'last':max(counts),'counter_days':len(counts),
            'incomplete':partial,'no_weather':missing,'rows':rows}


def summarize(rows):
    strata = defaultdict(lambda:[[],[]])
    for day, count, mm in rows:
        when = date.fromisoformat(day)
        strata[(when.year,when.month,when.weekday())][int(mm>0)].append(count)
    weight = nd = nw = 0
    dry = wet = 0.0
    for dry_days,wet_days in strata.values():
        if not dry_days or not wet_days:
            continue
        w = min(len(dry_days),len(wet_days))
        dry += w * sum(dry_days)/len(dry_days)
        wet += w * sum(wet_days)/len(wet_days)
        weight += w
        nd += len(dry_days)
        nw += len(wet_days)
    return (dry/weight,wet/weight,nd,nw) if weight else None


def render(data):
    rows = data['rows']
    years = sorted({r[0][:4] for r in rows})
    result = summarize(rows)
    if not result:
        raise ValueError('No matched wet/dry strata')
    dry,wet,nd,nw = result
    body = (f'<section><h2>Traffic at Burrard and Cornwall</h2><p>Across comparable dates, the four directional channels recorded an estimated '
            f'<strong>{dry:,.0f} bicycle passages per dry day</strong> and <strong>{wet:,.0f} per wet day</strong>. '
            f'The matched comparison includes {nd:,} dry days and {nw:,} wet days between {escape(data["first"])} and {escape(data["last"])}.</p>'
            '<div class="table-scroll"><table><thead><tr><th>Year</th><th>Dry days used</th><th>Wet days used</th><th>Passages per dry day</th><th>Passages per wet day</th></tr></thead><tbody>')
    for year in years:
        stats = summarize([r for r in rows if r[0].startswith(year)])
        if stats:
            d,w,n,m = stats
            body += f'<tr><th>{year}</th><td>{n}</td><td>{m}</td><td>{d:,.0f}</td><td>{w:,.0f}</td></tr>'
    return body + (f'</tbody></table></div></section><section><h2>Which dates qualify?</h2><p>The City of Vancouver historical workbook provides corrected daily estimates. '
        f'Of {data["counter_days"]:,} dates with at least one bridge channel, {data["incomplete"]:,} lacked one or more of the four eastside/westside, northbound/southbound series. '
        f'Another {data["no_weather"]:,} complete dates lacked an unflagged daily precipitation value at Vancouver Harbour CS (ECCC climate ID {STATION}). '
        f'{len(rows)-nd-nw:,} joined dates lacked a wet or dry counterpart in their comparison group.</p>'
        '<p>A wet day has more than 0 mm total precipitation, including the water equivalent of snow. A dry day has an unflagged zero. '
        'Flagged observations, including traces, are excluded. Harbour weather may differ from weather on the bridge.</p>'
        '<p>We group dates by year, calendar month and day of week, such as Mondays in November 2023. Groups need both wet and dry days. '
        'Within each group we average the daily counts for each condition, then weight both averages by the size of the smaller group. '
        'The resulting averages describe an association. Closures, holidays, daylight and other conditions can also affect bicycle traffic.</p>'
        f'<p>Historical workbook and climate observations checked {escape(data["checked"])}. <a href="{WORKBOOK}">City of Vancouver directional workbook</a> · '
        f'<a href="{WEATHER}">Environment and Climate Change Canada daily climate observations</a> · '
        '<a href="https://open.canada.ca/en/open-government-licence-canada">Open Government Licence – Canada</a> · '
        '<a href="../../data/burrard-weather.json">Download joined dates, passages and precipitation (mm)</a>.</p>'
        '<p><a href="../burrard-bridge-bicycle-counts/">Monthly Burrard Bridge bicycle counts</a> · '
        '<a href="/weatherarchive/">Weather Archive</a> · <a href="/ask/#burrard-bridge">How does wet weather relate to cycling on the bridge?</a></p></section>')
