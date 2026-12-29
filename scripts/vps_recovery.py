"""Independently recheck Vancouver's historical data without sending the workbooks."""
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from http.client import HTTPException
from urllib.error import HTTPError, URLError

import bridge_weather
import refresh

DATA = Path(__file__).resolve().parents[1] / "web/data"


def digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()


def city_digest(report, info):
    # Hash the complete derived edition, including station labels, direction,
    # observed days and monthly totals. Exclude display labels and check dates.
    coverage = {key: info[key] for key in ("first", "last", "count", "repeated", "missing_station")}
    if (coverage["count"] < 1000 or len(report["series"]) < 3
            or {row[2] for row in report["series"]} != {"Site workbook", "Directional workbook"}
            or coverage["count"] != sum(row[3] for row in report["rows"])):
        raise ValueError("Incomplete Vancouver monthly evidence")
    return digest({"report": report, "coverage": coverage})


def bridge_digest(comparison):
    if (not comparison["rows"] or not bridge_weather.summarize(comparison["rows"])
            or len(comparison["rows"]) + comparison["incomplete"] + comparison["no_weather"]
            != comparison["counter_days"]):
        raise ValueError("Incomplete Burrard comparison")
    return digest({key: value for key, value in comparison.items() if key != "checked"})


def workbook(url, destination):
    # The entire independent process gets 220 seconds, including both XLSX
    # passes, weather, joins and digest verification. Keep weekly retries separate.
    return refresh.download(url, destination, attempts=1, timeout=40)


def collect():
    if os.environ.get("COOLCODE_SOURCE_CACHE"):
        raise ValueError("Independent collection needs live source files")
    evidence = {}
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        late = folder / "vancouver-late.xlsx"
        counts = refresh.Counts()
        try:
            refresh.vancouver(folder, counts, fetch=workbook)
        except HTTPError as exc:
            if exc.url != refresh.SITE_WORKBOOK or exc.code != 403:
                raise
            # Only the earlier workbook was refused. Never retry a denied URL.
            workbook(bridge_weather.WORKBOOK, late)
        else:
            evidence["vancouver"] = city_digest(counts.report(), vars(counts))

        try:
            days = bridge_weather.load_counts(late)
            weather = bridge_weather.climate(min(days), max(days), timeout=45)
            comparison = bridge_weather.join(days, weather, checked=None)
            evidence["burrard"] = bridge_digest(comparison)
        except (URLError, TimeoutError, ConnectionError, HTTPException, ValueError, KeyError, TypeError):
            # A failed weather check cannot attest to the join. A completed
            # two-workbook digest is still independently verifiable.
            if not evidence:
                raise
    return evidence


def apply(evidence, checked_at):
    if not isinstance(evidence, dict) or not evidence or set(evidence) - {"vancouver", "burrard"}:
        raise ValueError("Unexpected Vancouver evidence")
    day = datetime.strptime(checked_at, "%Y-%m-%dT%H:%M:%SZ").date().isoformat()
    updates = {}
    if "vancouver" in evidence:
        path = DATA / "index.json"
        index = json.loads(path.read_text())
        info = index["cities"]["vancouver"]
        report = json.loads((DATA / "vancouver.json").read_text())
        if info["series"] != len(report["series"]) or city_digest(report, info) != evidence["vancouver"]:
            raise ValueError("Vancouver edition differs. Review the historical workbooks before publishing.")
        if day > info["checked_at"]:
            info.update(checked_at=day, retained=False)
            updates[path] = index
    if "burrard" in evidence:
        path = DATA / "burrard-weather.json"
        comparison = json.loads(path.read_text())
        if bridge_digest(comparison) != evidence["burrard"]:
            raise ValueError("Burrard edition differs. Review the workbook and climate observations.")
        if day > comparison["checked"]:
            comparison["checked"] = day
            updates[path] = comparison
    # A fresh comparison can coexist with a municipal check earlier on the
    # same UTC date. Never advance the global city, bike-share or journey clock.
    if not updates:
        raise ValueError("No newer Vancouver or Burrard check")
    for path, value in updates.items():
        refresh.save(path, value)
        print(f"Verified unchanged historical edition for {path.name} on {day}.")
