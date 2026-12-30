# Bike Counts

Choose a city and a named location, then select a direction or count type where available. The optional filter narrows the station list by street, bridge, direction or ID as you type. [Browse all locations by city](https://coolcode.ca/bikecounts/stations/). The latest matching month appears first, with counts, reporting days and average daily passages. A partial month is labelled with the number of reporting days against calendar days.

[Open the explorer](https://coolcode.ca/bikecounts/) · [Saved results](https://coolcode.ca/bikecounts/results/)

<!-- coolcode:guide -->
Race one July rush hour against a whole December day in Toronto. Change the hour or try the three dates tied at 5,267 trip starts. Open Dates to choose any pair from 2025.

In Toronto after dark, compare World Series Game 7 and Nuit Blanche. They were the two busiest midnight hours for Bike Share Toronto in 2025. Step back to 23:00 to see the order reverse. Choose 01:00 to see why one bar is striped. Look up another night or select a count to check its source.

Choose a city and a street, bridge or trail. Try Macdonald Bridge Bikeway in Halifax and switch between inbound and outbound. The optional search ignores accents. Show all clears the filters for the selected city. Each month shows passages, days reporting and passages per reporting day. The interactive result compares the latest matching series to the same month a year earlier when available. Sensor coverage, counter direction and Vancouver’s corrected workbook estimates matter when comparing places.
The Burrard Bridge wet/dry history compares complete four-channel days using observed precipitation at Vancouver Harbour CS, matching by year, month and day of week.
Bike share compares local trip starts in Toronto and Buenos Aires. Choose the same months or shift six months to put the two summers together. Filter to weekends and select a month to see the busiest local hours. The index sets each system’s daily average to 100 across matched month pairs. The networks have different sizes and coverage.
In Toronto bike journeys, choose a station, switch between origins and destinations, then pick another station to compare both directions. Morning and evening use trip start times. Returning to the same station is counted separately. Open matched stations in Dock Diary for recent availability.
<!-- /coolcode:guide -->

## Sources and coverage

- [Halifax Regional Municipality](https://services2.arcgis.com/11XBiaBYA9Ep0yNJ/arcgis/rest/services/Bicycle_Counts/FeatureServer/0) — Bicycle channels only. Each direction has its own series. Monthly totals follow the service’s UTC dates. [Use terms](https://www.halifax.ca/home/open-data/open-data-licence).
- [City of Vancouver](https://vancouver.ca/streets-transportation/how-we-collect-bike-volumes.aspx) — Two historical daily workbooks. Corrected site-wide and directional estimates appear as separate series and can overlap. Values are rounded for display. The city makes no adjustment for missing days. [Use terms](https://opendata.vancouver.ca/pages/licence/).
- [Ville de Montréal](https://donnees.montreal.ca/dataset/cyclistes) — Annual Eco-Compteur files from 2023 onward. A station ID identifies a series even when street names repeat. The separate intersection detector dataset is outside this view. [Use terms](https://creativecommons.org/licenses/by/4.0/).

Halifax supplies separate bicycle channels and UTC measurement times. Montréal supplies the annual Eco-Compteur files from 2023 onward. A station ID keeps similarly named Montréal sites distinct. Vancouver supplies two historical workbooks with sometimes overlapping corrected site-wide and directional estimates. These series remain separate. Values are displayed rounded to the nearest passage. Missing readings are skipped, rows with no station ID are excluded, zeros are retained and repeated timestamps within the same channel and date count once. Observed days can be partial. Citywide trip counts and unique riders cannot be derived from these measurements.

The snapshot check date in `web/data/index.json` is when the pipeline retrieved the files. City observation dates, if provided, appear separately. The site serves static files and processes filters in the browser. Vancouver occasionally returns HTTP 403 to hosted runners for its historical workbooks. When that happens, its previous verified series and original check date are retained and labelled on the page. Halifax and Montréal still require successful source collection. No account, API key or geolocation is required.

### One hour against a whole day

[Pick the busier stretch](https://coolcode.ca/bikecounts/#sprint=toronto&view=play) or [open the comparison](https://coolcode.ca/bikecounts/#sprint=toronto&view=answer). Toronto recorded 5,285 trip starts on July 23, 2025 from 5 p.m. to just before 6 p.m. local time. That hour exceeded the totals on 36 of the 365 recorded dates. January 4, March 30 and December 21 each had 5,267 starts. Advance one hour and the whole day wins. The second puzzle compares January 2 at 10 p.m. to February 16, both with 164 starts.

The game uses the same [2025 trip ZIP](https://opendata.toronto.ca/toronto.parking.authority/bike-share-toronto-ridership-data/bikeshare-ridership-2025.zip) and local start-time counts as the seasonal explorer. The daily figure sums all 24 labelled buckets, including the combined fall hour and the empty spring hour. The single-hour picker excludes the skipped or repeated label on the specific clock-change date. A full date can span 23 or 25 hours. These are starts recorded in the archive. Riders can repeat, and coverage within a date can vary. Selections stay in the URL fragment and the game uses the site's saved data.

### Toronto after dark

[Game 7 or Nuit Blanche?](https://coolcode.ca/bikecounts/bike-share/#nights) Two Saturdays four weeks apart led into the busiest and second-busiest midnight hours in Bike Share Toronto’s 2025 file. [Step back to 23:00](https://coolcode.ca/bikecounts/bike-share/?night=2025-11-01&against=2025-10-04&at=23#nights) and the order flips. The midnight jump happened before the clocks went back.

| Toronto local hour beginning | Nov 1–2, 2025 | Oct 4–5, 2025 |
| --- | ---: | ---: |
| 23:00 | 385 | 1,602 |
| 00:00 | 2,520 | 1,353 |
| 01:00 | 1,848 over **two hours** | 1,185 |
| 02:00 | 293 | 881 |

The dates match [the Blue Jays’ Game 7](https://www.mlb.com/bluejays/scores/2025-11-01) and [Toronto’s all-night art festival](https://www.toronto.ca/news/nuit-blanche-toronto-returns-october-4-with-an-invitation-to-translate-the-city-through-art/). See [the scorecard in Ballpark Diary](https://coolcode.ca/ballparkdiary/#game=TOR202511010) or compare [the 2024 festival](https://www.toronto.ca/news/nuit-blanche-toronto-returns-october-5-with-an-invitation-to-go-where-the-art-takes-you/). These are all recorded bike-share starts across Toronto. They cannot establish attendance, rider identity or the cause of a change.

The [Toronto Parking Authority](https://open.toronto.ca/dataset/bike-share-toronto-ridership-data/) archive was checked December 23, 2026. To verify the 2,520 starts, use the [2025 trip ZIP](https://opendata.toronto.ca/toronto.parking.authority/bike-share-toronto-ridership-data/bikeshare-ridership-2025.zip) and count records whose Start_Time begins with 2025-11-02 00. The [grouped data](https://coolcode.ca/bikecounts/data/bike-share.json) put this value in the first hourly position under annual → tor → 2025 → days → 2025-11-02. Count the dates with a larger midnight value and add one for the rank among 365 reported dates. Ties have the same rank. Partial years use only recorded dates.

The two dates you choose are evening dates. Each chart starts at 18:00 and runs to just before 06:00 the following day, even across years. A day with records may still have gaps. A zero is an hour with no starts in a reported day. A dash marks missing coverage or a skipped spring hour. The [autumn clock change](https://www.ontario.ca/laws/regulation/r06111) on November 2, 2025 repeated 01:00. The source groups both occurrences under one hour label, so the chart stripes that bar and avoids comparing it as an ordinary hour. No counts are divided or imputed.

### Bike share in two hemispheres

[Compare Toronto and Buenos Aires](https://coolcode.ca/bikecounts/bike-share/) in a separate tab from the street counters. The chart opens to the latest year with records every day in both cities. Same season pairs January with July and wraps within that year. Days without any reported starts are excluded, and a recorded day may still be partial. Weekend means Saturday or Sunday in each city. Each index is 100 times the monthly starts per reporting day divided by that network’s total starts per reporting day over matched months. Hourly percentages divide by the city’s starts in that month for the selected days. Neither chart measures distinct riders or citywide cycling. The CSV includes unpaired months, with missing rates and indices left empty. The link preserves filters, the Toronto month and the selected local hour in the address. No visitor query goes to either data publisher.

- [Toronto Parking Authority · Bike Share Toronto](https://open.toronto.ca/dataset/bike-share-toronto-ridership-data/). Contains information licensed under the [Open Government Licence – Toronto](https://open.toronto.ca/open-data-licence/).
- [Buenos Aires Ciudad · Secretaría de Transporte · Bicicletas Públicas](https://data.buenosaires.gob.ar/dataset/bicicletas-publicas). EcoBici trip starts grouped by CoolCode under [CC BY 2.5 Argentina](https://creativecommons.org/licenses/by/2.5/ar/).

### Toronto bike journeys

[Explore Toronto station pairs](https://coolcode.ca/bikecounts/journeys/). The latest complete calendar year opens first. Choose the most recent edition for year-to-date records. [Union Station to Front Street West and Blue Jays Way](https://coolcode.ca/bikecounts/journeys/?year=2025&station=7033&other=7059&band=0) had 49 morning starts in that direction and 628 the other way in the 2025 release. These trips do not identify individual round trips, routes ridden or distinct people. Morning runs from 06:00 to just before 10:00 and evening from 16:00 to just before 20:00 Toronto time, based on the start of the trip in either direction.

The 2025 archive repeats the start name in the end-name column for 6,839,941 trips with **different** station IDs. The importer ignores destination text. It resolves both station numbers using names recorded at departures in that edition. The most frequent name is displayed and variants remain searchable. Names or station locations may have changed. A trip with an unresolved endpoint, a service location or identical station IDs is counted separately. Full-year and partial-year totals should not be compared as equal periods.

Every station edition must match the independent daily and hourly totals from the same source archive. File checks cover row widths, duplicate trip IDs, missing columns, excluded rows and unexpected loss of endpoints. Only grouped counts are published. Each station loads one file from CoolCode and the browser checks its SHA-256 digest before showing the results. Station selections appear in shareable URLs. Free-text search stays in the browser.

The optional [CityBikes Toronto directory](https://api.citybik.es/v2/networks/bixi-toronto) connects historical station numbers to Dock Diary IDs only when a single label also matches. Choosing **Check recent return spaces** fetches the Toronto Dock Diary archive from CoolCode. Only the latest capture, a matching name and a recent return-enabled reading qualify. No availability is inferred from past trips. Directory outages retain the last dated station map.

## Expand or customize

Edit `config/sprint.json` for the Toronto race. Each round has a local date, an hour starting at 0–23, and a competing date. The first round supplies the short game link. Preserve this edition and the opening pair for shared links. Test additional rounds against the full calendar in `web/data/bike-share.json`. The builder embeds just the selected Toronto year on the landing page. To add a later complete year, give it a distinct link, preserve the 2025 choices, verify the licence, calendar and clock changes, and update the tests, guide and hub comparisons together. The existing bike-share refresh also rebuilds the game. No separate download or schedule is needed.

For Toronto after dark, edit `config/nights.json`. Each preset has a button label and two ISO evening dates. Put the opening pair first. Optional event entries use a short name, HTTPS evidence URL and an optional Ballpark Diary scorecard path. Check the event dates against the publisher. Rebuild, run all tests and review the night chart before committing the configuration and documentation to main. Visitors can also compare any two evenings in the available range. The existing bike-share refresh supplies the counts, so changing presets requires no new download.

In `config/journeys.json`, set `start` and `examples` to Toronto station numbers, or adjust the two non-overlapping local hour ranges and service exclusions. Beyond the examples, all named stations are selectable. Use `python3 scripts/bike_share.py --rebuild-journeys` for changed grouping rules or after reviewing earlier ZIP formats. Run the tests, build and browser checks below. Commit the configuration and updated files under `web/data` together. Verify the journey coverage table, station ranking and the Dock Diary link after the main-branch deployment. The existing weekly bike-share refresh adds new Toronto editions automatically and reuses unchanged annual files.

The weekly collector runs `python3 scripts/bike_share.py` against two public CKAN package catalogues. In `config/bike-share.json`, edit `first_year` to extend the compatible range, or update `prefix` and `column` if an annual resource or local start field changes. Verify licences and sample headers before changing any source definition. Matching annual ZIPs from 2024 onward appear automatically, with new years usable when both cities have data. Only ETags, source URLs, check dates and aggregates enter `web/data/bike-share.json`. Reissued ZIPs are validated before replacement. Only the published start timestamp is counted, excluding records outside the file year. A failed refresh keeps the prior bike-share capture and fails the workflow after the independent counter refresh can publish. The offline build needs no API keys or raw trip files. Verify the new tab, hourly comparison and coverage dates after publishing.


The city menus and the station directory come from the published series. New locations appear after the next successful collection and build. The address stores the city, location, optional direction and year so you can share the selection. Older `?city=montreal&q=100001753` links still open the same readings. A unique match selects its named location automatically. Search terms appear in the address when filtering.

Edit `config/explorer.json` to change saved searches, source descriptions or related links. Each preset uses a city key, free-text query, title, description and a unique URL slug. Add another city by providing a source reader in `scripts/refresh.py` and matching configuration. The build verifies every saved example against real rows. It writes static HTML and a child sitemap. Searches opened with query parameters point back to the tool’s main canonical URL.

Run from the repository root:

```sh
python3 -m pip install openpyxl==3.1.5
python3 scripts/refresh.py
python3 scripts/bike_share.py
python3 scripts/build.py
node --test tests/*.test.mjs
python3 -m unittest discover -s tests -v
python3 -m http.server 8000 --directory dist
```

To test the mobile and desktop entry points, install `tests/browser-requirements.txt`, install Playwright Chromium and run `python3 tests/browser_smoke.py`. Publication builds use committed snapshots and need no municipal network access. `refresh.yml` acquires new data into temporary files and checks all cities before committing and dispatching `pages.yml`. Its weekly schedule also supports manual runs. `COOLCODE_SOURCE_CACHE` optionally points at previously downloaded original files for a reproducible local refresh. Commit the reviewed changes to main and verify the Pages deployment, the station directory and the corresponding hub guide and sitemap. Recover an earlier capture from Git history.

The bike-share collector retries temporary connection errors and HTTP 408, 500, 502, 503 or 504 responses at most twice, after 5 and 20 seconds. A denial, rate limit or server wait instruction ends that check. A failed check keeps the earlier bike-share snapshot. The workflow flags the failure after requesting publication of validated municipal updates.

### Burrard Bridge weather comparison

The weekly refresh uses the named eastside and westside, northbound and southbound channels in the 2021–2024 directional workbook. `scripts/bridge_weather.py` joins them to ECCC’s Vancouver Harbour CS (1108446) daily precipitation by local date. An unflagged zero is dry and a positive value is wet. Missing channels, flagged weather and unpaired year/month/day-of-week groups are excluded. The result page documents the weights and coverage. A denial of the earlier site-wide workbook preserves the combined Vancouver monthly totals. The collector can still verify Burrard independently with the directional workbook and ECCC series. If either is unavailable the comparison keeps its original date. A shorter counter history or loss of more than 20% of joined days stops the refresh for review. The offline build uses `web/data/burrard-weather.json`.

If the comparison predates the latest municipal check, the results page shows both dates. To retry only this comparison, unset `COOLCODE_SOURCE_CACHE` and run `python3 scripts/refresh.py --burrard-only`. This command requests the original directional workbook and ECCC observations. It fails if either is unavailable and keeps the existing comparison. After success, review `web/data/burrard-weather.json`, run the tests and build above, then commit the verified change to main. Confirm the check date on the [published comparison](https://coolcode.ca/bikecounts/results/burrard-bridge-wet-dry-days/). The other city and bike-share dates stay unchanged.

### Independent checks of Vancouver’s historical workbooks

When enabled on the [CoolCode VPS](https://github.com/jsdyer/jsdyer.github.io/tree/main/services/refresh-watchdog), the independent collector can recheck the original [site totals](https://vancouver.ca/files/cov/bike-volume-data.xlsx), [directional counts](https://vancouver.ca/files/cov/bike-volume-2021-2024.xlsx) and ECCC observations. It uses the same parsing code as the weekly job, with the local file cache disabled. The watchdog App sends only digests of the complete normalized editions to [the verification workflow](.github/workflows/vps-recovery.yml).

The receiver accepts a fresh dispatch on main and verifies each digest against the checked-in data. Only an exact match can advance the [Vancouver city check](https://coolcode.ca/bikecounts/data/index.json) or the [Burrard weather check](https://coolcode.ca/bikecounts/data/burrard-weather.json). The site-wide date, other cities, bike-share and journey records stay untouched. If the earlier workbook is refused, the directional and weather comparison can still be verified. A changed edition requires review through the usual source refresh above. Each independent workbook request gets one attempt with a 40-second socket timeout, and the weather read has a 45-second timeout. The service enforces its 220-second total separately. An incomplete weather response cannot advance the comparison. It can still submit a verified city digest from both complete workbooks. Both import paths reject partial transfers and stop on access denials or rate limits.

After a change, test and publish the tool as described above. Pin `scripts/vps_recovery.py`, `scripts/network.py`, `scripts/refresh.py` and `scripts/bridge_weather.py` together in the [source recovery manifest](https://github.com/jsdyer/jsdyer.github.io/tree/main/services/source-recovery), then reinstall that collector on the watchdog host. This optional recovery path adds no schedule to GitHub.
