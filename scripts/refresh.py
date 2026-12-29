"""Build monthly bicycle traffic series from municipal measurements."""
import calendar
import csv
from datetime import date, datetime, timezone
from functools import lru_cache
import json
import math
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
import re
import tempfile

from network import arcgis_rows, download
import bridge_weather

ROOT = Path(__file__).resolve().parents[1]
HRM = 'https://services2.arcgis.com/11XBiaBYA9Ep0yNJ/arcgis/rest/services/Bicycle_Counts/FeatureServer/0'
MTL = 'https://donnees.montreal.ca/api/3/action/package_show?id=cyclistes'
SITE_WORKBOOK = 'https://vancouver.ca/files/cov/bike-volume-data.xlsx'


class Counts:
    def __init__(self):
        self.months = {}
        self.seen = {}
        self.series = {}
        self.first = self.last = None
        self.count = self.repeated = self.missing_station = 0

    def add(self, site, channel, code, day, minute, value):
        if value in (None, '', 'NA', 'N/A', '-'):
            return
        volume = float(value)
        if not math.isfinite(volume) or volume < 0:
            raise ValueError(f'Invalid bicycle count for {site} on {day}: {value}')
        label = (site, channel, str(code))
        if not all(label) or len(day) != 10:
            raise ValueError('Record missing a station, channel or date')
        station = self.series.setdefault(label, len(self.series))
        key = (station, day)
        mask = self.seen.get(key, 0)
        bit = 1 << minute
        if mask & bit:
            self.repeated += 1
            return
        self.seen[key] = mask | bit
        month = self.months.setdefault((station, day[:7]), [0, 0])
        month[0] += volume
        month[1] += int(not mask)
        self.count += 1
        self.first = min(self.first or day, day)
        self.last = max(self.last or day, day)

    def report(self):
        rows = []
        for (station, month), (volume, observed) in sorted(self.months.items(), key=lambda pair:pair[0][1], reverse=True):
            year, number = map(int, month.split('-'))
            rows.append([station, month, round(volume, 2), observed, calendar.monthrange(year, number)[1]])
        return {'series':list(self.series), 'rows':rows}


@lru_cache(maxsize=16384)
def day_and_minute(timestamp):
    d = datetime.fromtimestamp(timestamp / 1000, timezone.utc)
    return d.date().isoformat(), d.hour * 60 + d.minute


def halifax(temp, counts):
    fields = ['SITE_NAME','CHANNEL_NAME','CHANNEL_ID','COUNT_DATETIME','COUNTER_VALUE']
    for r in arcgis_rows(HRM, "COUNTER_TYPE='Bicycle'", fields, 'ObjectId', temp, 'hfx-bikes.jsonl'):
        day, minute = day_and_minute(r['COUNT_DATETIME'])
        counts.add(r['SITE_NAME'], r['CHANNEL_NAME'], r['CHANNEL_ID'], day, minute, r['COUNTER_VALUE'])


def vancouver(temp, counts, *, fetch=None):
    fetch = fetch or download
    resources = [(SITE_WORKBOOK, 'early'), (bridge_weather.WORKBOOK, 'late')]
    for url, edition in resources:
        path = fetch(url, temp / f'vancouver-{edition}.xlsx')
        from openpyxl import load_workbook
        book = load_workbook(path, read_only=True, data_only=True)
        try:
            rows = iter(book['City of Vancouver Bike Data'].values)
            headers = next(rows)
            for row in rows:
                if edition == 'early':
                    day = row[0]
                    if day is None:
                        continue
                    for site, value in zip(headers[1:], row[1:]):
                        counts.add(site, 'Site-wide daily estimate', 'Site workbook', day.date().isoformat(), 0, value)
                else:
                    r = dict(zip(headers, row))
                    if r['date'] is not None:
                        counts.add(r['Location'], r['Direction'], 'Directional workbook', r['date'].date().isoformat(), 0, r['Volume'])
        finally:
            book.close()


def montreal(temp, counts):
    package = json.loads(download(MTL, temp / 'montreal-package.json').read_text())['result']
    resources = {r['url'].split('/')[-1].lower():r['url'] for r in package['resources']}
    stations = download(resources['localisations_globale.csv'], temp / 'montreal-sites.csv')
    with stations.open(encoding='utf-8-sig', newline='') as stream:
        names = {r['instance']:r['Nom Rue Global'].strip() for r in csv.DictReader(stream, delimiter=';')}
    years = sorted((int(match[1]), url) for name, url in resources.items()
                   if (match := re.fullmatch(r'comptage_velo_(\d{4})\.csv', name)) and int(match[1]) >= 2023)
    if not years or years[0][0] != 2023 or len(years) != years[-1][0] - 2023 + 1:
        raise ValueError('Missing an annual Eco-Compteur file')
    for year, url in years:
        path = download(url, temp / f'montreal-{year}.csv')
        with path.open(encoding='utf-8-sig', newline='') as stream:
            for r in csv.DictReader(stream):
                stamp = r['heure']
                # A 2024 source row appends an extra zero field to its quarter-hour time.
                if re.fullmatch(r'\d{2}:\d{2}:00:00', stamp):
                    stamp = stamp[:8]
                hour, minute = int(stamp[:2]), int(stamp[3:5])
                if int(r['date'][:4]) != year or hour > 23 or minute > 59 or stamp[6:] != '00':
                    raise ValueError(f'Unexpected timestamp in {year} readings')
                code = r['id_compteur'].strip()
                if not code:
                    counts.missing_station += 1
                    continue
                day = r['date']
                if len(day) != 10:
                    day = date(*map(int, day.split('-'))).isoformat()
                counts.add(names.get(code) or f'Counter {code}', 'Eco-Compteur', code, day,
                           hour * 60 + minute, r['nb_passages'])


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')


def retain_historical_workbooks(dest, temp, info, previous):
    """The municipality sometimes rejects hosted runners for its historical XLSX files."""
    name = 'vancouver'
    entry = previous.get('cities', {}).get(name, {})
    saved = dest / (name+'.json')
    snapshot = json.loads(saved.read_text())
    if not entry.get('last') or not entry.get('count') or not snapshot['rows'] or len(snapshot['series']) != entry.get('series'):
        raise ValueError('No verified Vancouver historical capture to retain')
    (temp / saved.name).write_bytes(saved.read_bytes())
    return {**entry, **info, 'checked_at':entry.get('checked_at') or previous['checked_at'], 'retained':True}


def stage_burrard(dest, temp, checked):
    days = bridge_weather.load_counts(temp/'vancouver-late.xlsx')
    weather = bridge_weather.climate(min(days),max(days))
    comparison = bridge_weather.join(days,weather,checked)
    prior = dest/'burrard-weather.json'
    if prior.exists():
        old = json.loads(prior.read_text())
        if (comparison['first'] > old['first'] or comparison['last'] < old['last']
                or comparison['counter_days'] < old['counter_days']
                or len(comparison['rows']) * 5 < len(old['rows']) * 4):
            raise ValueError('Burrard history coverage fell. Review the workbook and climate data.')
    save(temp / prior.name, comparison)


def refresh_burrard():
    """Recheck both original inputs without advancing the municipal date."""
    if os.environ.get('COOLCODE_SOURCE_CACHE'):
        raise ValueError('Unset COOLCODE_SOURCE_CACHE to recheck the live workbook')
    dest = ROOT / 'web/data'
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        temp = Path(tmp)
        download(bridge_weather.WORKBOOK, temp/'vancouver-late.xlsx')
        stage_burrard(dest, temp, datetime.now(timezone.utc).date().isoformat())
        (temp/'burrard-weather.json').replace(dest/'burrard-weather.json')


def refresh():
    config = json.loads((ROOT / 'config/explorer.json').read_text())
    dest = ROOT / 'web/data'
    index = {'checked_at':date.today().isoformat(), 'count':0, 'cities':{}}
    prior_index = dest/'index.json'
    previous = json.loads(prior_index.read_text()) if prior_index.exists() else {}
    readers = {'halifax':halifax, 'vancouver':vancouver, 'montreal':montreal}
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        temp = Path(tmp)
        for city, info in config['cities'].items():
            counts = Counts()
            try:
                readers[city](temp, counts)
            except HTTPError as error:
                if city != 'vancouver' or error.code != 403:
                    raise
                entry = retain_historical_workbooks(dest, temp, info, previous)
                index['cities'][city] = entry
                index['count'] += entry['count']
                print(f"::warning::Vancouver declined a workbook (403). Keeping monthly totals checked {entry['checked_at']}.",flush=True)
                # The Burrard join does not depend on the site-wide workbook.
                # Do not request a denied directional workbook a second time.
                if error.url == SITE_WORKBOOK:
                    try:
                        download(bridge_weather.WORKBOOK, temp/'vancouver-late.xlsx')
                        stage_burrard(dest, temp, index['checked_at'])
                    except (URLError, TimeoutError, ConnectionError) as exc:
                        reason = f'HTTP {exc.code}' if isinstance(exc, HTTPError) else type(exc).__name__
                        print(f'::warning::Burrard sources unavailable ({reason}). Keeping the dated comparison.',flush=True)
                continue
            if counts.count < 1000 or len(counts.series) < 3:
                raise ValueError(f'{city}: incomplete bicycle series')
            if city == 'vancouver':
                stage_burrard(dest, temp, index['checked_at'])
            save(temp / (city+'.json'), counts.report())
            index['cities'][city] = {**info,'count':counts.count,'first':counts.first,'last':counts.last,
                                     'checked_at':index['checked_at'], 'retained':False,
                                     'series':len(counts.series),'repeated':counts.repeated,'missing_station':counts.missing_station}
            index['count'] += counts.count
            print(city, counts.count, counts.first, counts.last, flush=True)
        save(temp / 'index.json', index)
        if (temp/'burrard-weather.json').exists():
            (temp/'burrard-weather.json').replace(dest/'burrard-weather.json')
        for name in [*config['cities'], 'index']:
            (temp / (name+'.json')).replace(dest / (name+'.json'))


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--burrard-only', action='store_true',
                        help='Require a fresh directional workbook and weather series, leaving other snapshots alone')
    if parser.parse_args().burrard_only:
        refresh_burrard()
    else:
        refresh()
