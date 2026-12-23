"""Publish grouped starts and Toronto station pairs, never rider, bike or trip identifiers."""
import csv
from datetime import date, datetime, timezone
from io import TextIOWrapper
import json
from pathlib import Path
import re
from tempfile import TemporaryFile, TemporaryDirectory
import shutil
import time
import journeys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from zipfile import ZipFile

from network import AGENT

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "web/data/bike-share.json"
MAX_BYTES = 700_000_000


def catalog(config, data, start, end):
    if data.get("license_id") != config["licence"]:
        raise ValueError("Review the bike share licence")
    files = {}
    # Match the trip resources explicitly. Some Buenos Aires resources
    # are separate files about users and are excluded.
    for entry in data["resources"]:
        url = entry["url"]
        match = re.fullmatch(re.escape(config["prefix"]) + r"(\d{4})\.zip", url)
        if match and start <= int(match[1]) <= end:
            if match[1] in files:
                raise ValueError("Ambiguous annual bike share resource")
            files[match[1]] = url
    if not files:
        raise ValueError("No matching bike share archives")
    return files


def summarize(stream, column, year):
    hours = {}
    other_year = 0
    with ZipFile(stream) as archive:
        csv_files = [x for x in archive.infolist() if x.filename.lower().endswith(".csv")
                     and not x.filename.startswith("__MACOSX/")]
        if not csv_files or sum(x.file_size for x in csv_files) > 5_000_000_000:
            raise ValueError("Review bike share ZIP size or format")
        for entry in csv_files:
            with archive.open(entry) as raw:
                reader = csv.reader(TextIOWrapper(raw, encoding="utf-8-sig", errors="replace", newline=""))
                header = [c.strip().casefold() for c in next(reader)]
                pos = header.index(column.casefold())
                for row in reader:
                    if not row:
                        continue
                    stamp = row[pos].strip()
                    if len(stamp) < 16 or stamp[10] not in " T" or stamp[13] != ":":
                        raise ValueError("Check local start time format")
                    day = stamp[:10]
                    if not day.startswith(year + "-"):
                        other_year += 1
                        continue
                    if day not in hours:
                        date.fromisoformat(day)
                        hours[day] = [0] * 24
                    hour = int(stamp[11:13])
                    if not 0 <= hour < 24:
                        raise ValueError("Invalid hour")
                    hours[day][hour] += 1
    count = sum(sum(a) for a in hours.values())
    if not count or other_year > .01 * count:
        raise ValueError("Check annual trip file coverage")
    return dict(days=dict(sorted(hours.items())), count=count, outside_year=other_year)


def validate(annual, previous, year, today):
    days = annual["days"]
    if (len(days) < 20 or annual["count"] < 1000 or max(days) > today.isoformat()
            or int(year) < today.year - 1 and len(days) < 300):
        raise ValueError(f"Short or future-dated bike share archive in {year}")
    if previous and (previous["days"].keys() - days.keys()
                     or annual["count"] < previous["count"] * 0.95):
        raise ValueError(f"Review reduced bike share coverage for {year}")


def open_source(request, timeout, label):
    """Retry a temporary opening failure, preserving the original conditional GET."""
    for attempt, delay in enumerate((5, 20, None), 1):
        try:
            return urlopen(request, timeout=timeout)
        except (URLError, TimeoutError, ConnectionError) as exc:
            if isinstance(exc, HTTPError):
                if exc.code not in (408, 500, 502, 503, 504) or exc.headers.get("Retry-After"):
                    raise
                reason = f"HTTP {exc.code}"
            else:
                cause = getattr(exc, "reason", exc)
                if not isinstance(cause, (TimeoutError, ConnectionError)):
                    raise
                reason = type(cause).__name__
            if delay is None:
                print(f"{label} unavailable after {attempt} attempts ({reason}).", flush=True)
                raise
            if isinstance(exc, HTTPError):
                exc.close()
            print(f"{label} unavailable ({reason}). Retrying in {delay} seconds.", flush=True)
            time.sleep(delay)


def extract(config, url, year, old, routes=None):
    # Source files can be reissued in place. Recompute only changed editions.
    headers = {"User-Agent": AGENT}
    same = old and old["url"] == url
    if same and old.get("etag"):
        headers["If-None-Match"] = old["etag"]
    try:
        response = open_source(Request(url, headers=headers), 130, f"{config['name']} {year}")
    except HTTPError as error:
        if error.code == 304 and "If-None-Match" in headers:
            return old
        raise
    with response, TemporaryFile() as stream:
        tag = response.headers.get("ETag")
        if tag and same and tag == old.get("etag"):
            return old
        while chunk := response.read(1024 * 1024):
            stream.write(chunk)
            if stream.tell() > MAX_BYTES:
                raise ValueError("Check bike share archive size")
        length = response.headers.get("Content-Length")
        if length and stream.tell() != int(length):
            raise ValueError("Partial bike share download")
        annual = dict(url=url, etag=tag, **summarize(stream, config["column"], year))
        if routes:
            folder, years = routes
            years[year] = journeys.publish_year(folder, annual, year, journeys.count_pairs(stream, year))
        return annual


def load_config():
    return json.loads((ROOT / "config/bike-share.json").read_text())


def refresh(rebuild=False):
    with TemporaryDirectory() as stage:
        collect(Path(stage), rebuild)


def collect(stage, rebuild=False):
    settings = load_config()
    at = datetime.now(timezone.utc)
    data = json.loads(TARGET.read_text()) if TARGET.exists() else {"annual": {}}
    output = TARGET.parent/'journeys'
    previous = json.loads((output/'index.json').read_text()) if (output/'index.json').exists() else {}
    years = {} if rebuild else dict(previous.get('years',{}))
    if years:
        shutil.copytree(output, stage, dirs_exist_ok=True)
    for system, config in settings["systems"].items():
        with open_source(Request(config["catalogue"], headers={"User-Agent": AGENT}),
                         60, config["name"] + " catalogue") as response:
            files = catalog(config, json.load(response)["result"], settings["first_year"], at.year)
        saved = data["annual"].setdefault(system, {})
        if saved.keys() - files.keys():
            raise ValueError("Missing previously published bike share resource")
        for year, url in sorted(files.items()):
            old = saved.get(year)
            pair = system=='tor' and int(year)>=journeys.CONFIG['first_year']
            # Re-import when no matching station edition is available, even on HTTP 304.
            reuse = old if not pair or year in years else None
            item = extract(config, url, year, reuse, (stage,years) if pair else None)
            validate(item, old, year, at.date())
            saved[year] = item
    data["checked_at"] = at.strftime("%Y-%m-%dT%H:%M:%SZ")
    journeys.make_index(stage, years, data['checked_at'], previous)
    journeys.validate(stage, data['annual']['tor'])
    shutil.copytree(stage, output, dirs_exist_ok=True)
    tmp = TARGET.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, separators=(",", ":"))+"\n")
    tmp.replace(TARGET)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild-journeys",action="store_true",help="Recompute station pairs even for unchanged archives")
    refresh(parser.parse_args().rebuild_journeys)
