"""Publish crawlable results calculated from the same snapshots as the interactive tool."""
from datetime import date, timedelta
from html import escape
import json
from pathlib import Path
import re
from urllib.parse import urlencode
import bridge_weather
import journeys
from view import example, HEADINGS, HEADLINE, SEARCH_TITLE, LEAD, METHOD, FILTER, QUERY, PLACEHOLDER

def load(path):
    return json.loads(path.read_text(encoding='utf-8'))

def link(url, label):
    return f'<a href="{escape(url, quote=True)}">{escape(label)}</a>'

def table(rows):
    headings = ''.join(f'<th scope="col">{escape(h)}</th>' for h in HEADINGS)
    cells = ''.join('<tr>'+''.join(f'<td data-label="{escape(h)}">{escape(str(c))}</td>' for h,c in zip(HEADINGS,row))+'</tr>' for row in rows)
    return f'<div class="table-scroll" tabindex="0" aria-label="Scrollable results"><table><thead><tr>{headings}</tr></thead><tbody id="records">{cells}</tbody></table></div>'

def bike_share_view(root, stage):
    data = load(stage/'data/bike-share.json')
    config = load(root/'config/bike-share.json')
    annual = data['annual']
    rows = []
    years = annual['tor'].keys() & annual['ba'].keys()
    if not years:
        raise ValueError('Cannot compare two networks without overlapping years')
    for year in sorted(years,reverse=True):
        rows.append('<div class="annual"><strong>'+escape(year)+'</strong>')
        for system in ('tor','ba'):
            record = annual[system][year]
            source = config['systems'][system]
            if record['url'] != source['prefix'] + year + '.zip':
                raise ValueError('Unexpected source for trip starts')
            dates = record['days']
            rows.append('<p>'+escape(source['name'])+' · '+format(record['count'],',')+
                        ' starts · '+str(len(dates))+' days from '+escape(min(dates))+
                        ' to '+escape(max(dates))+' · '+link(record['url'],'Trip archive (large ZIP)')+'</p>')
        rows.append('</div>')
    # Toronto can publish another year before the Buenos Aires archive arrives.
    for year, record in annual['tor'].items():
        if record['url'] != config['systems']['tor']['prefix'] + year + '.zip':
            raise ValueError('Unexpected Toronto archive URL')
    nights = load(root/'config/nights.json')
    for event in nights['events'].values():
        if not event['source'].startswith('https://') or not event.get('scorecard','/ballparkdiary/').startswith('/ballparkdiary/'):
            raise ValueError('Review night sources')
    def starts(evening, hour):
        day = (date.fromisoformat(evening) + timedelta(days=hour < 6)).isoformat()
        values = annual['tor'][day[:4]]['days'][day]
        if len(values) != 24 or not all(type(n) == int and n >= 0 for n in values):
            raise ValueError('Review hourly starts')
        return values[hour]
    for _, a, b in nights['pairs']:
        for day in (a,b):
            starts(day,23)
            starts(day,0)
    _, a, b = nights['pairs'][0]
    example = ' '.join(
        f'On the night of {day}, recorded starts went from {starts(day,23):,} in the 23:00 hour to {starts(day,0):,} in the midnight hour.'
        for day in (a,b))
    fragment = (root/'scripts/nights.html').read_text(encoding='utf-8')
    fragment = fragment.replace('<!--nights-config-->',escape(json.dumps(nights))).replace('<!--night-example-->',example)
    fragment += (root/'scripts/bike-share.html').read_text(encoding='utf-8')
    return fragment.replace('<!--coverage-->', ''.join(rows)).replace('<!--checked-->', escape(data['checked_at'][:10])+' UTC')


def journey_view(root, stage):
    annual = load(stage/'data/bike-share.json')['annual']['tor']
    data = journeys.validate(stage/'data/journeys',annual)
    rows, issues = [], []
    for year, d in sorted(data['years'].items(), reverse=True):
        if d['repeated_names']:
            issues.append(f"In {year}, {d['repeated_names']:,} records repeat the start name for a different end ID. We ignore that end-name column.")
        rows.append(f"""<p><b>{escape(d['first'])} – {escape(d['last'])}</b> · {d['count']:,} starts<br>
            {d['paired']:,} between different stations · {d['same']:,} same station · {d['unknown']:,} unresolved · {d['excluded']:,} excluded.
            {link(d['url'], 'Annual ZIP (large)')}</p>""")
    rows.append('<p>Trip files checked '+escape(data['checked_at'][:10])+' UTC.</p>')
    if data['docks']['checked']:
        rows.append('<p>Station directory checked '+escape(data['docks']['checked'][:10])+' UTC.</p>')
    source = (root/'scripts/journeys.html').read_text(encoding='utf-8')
    return source.replace('<!--issue-->', ' '.join(issues)).replace('<!--audit-->', ''.join(rows))


def sprint_view(root, stage):
    # Keep the challenge on one reviewed calendar year while weekly data
    # continues to update the main seasonal explorer independently.
    settings = load(root/'config/sprint.json')
    year = settings['year']
    archive = load(stage/'data/bike-share.json')['annual']['tor'][year]
    days = archive['days']
    first = date(int(year), 1, 1)
    dates = {(first + timedelta(days=i)).isoformat()
             for i in range((date(int(year)+1, 1, 1)-first).days)}
    if (set(days) != dates or not settings['rounds'] or
            not archive['url'].startswith('https://opendata.toronto.ca/') or
            any(len(v) != 24 or any(type(n) is not int or n < 0 for n in v) for v in days.values())):
        raise ValueError('Sprint requires a complete Toronto archive')
    for a, hour, b in settings['rounds']:
        if a not in days or b not in days or type(hour) is not int or not 0 <= hour < 24:
            raise ValueError('Invalid sprint dates or hour')
    data = dict(settings, days=days, url=archive['url'])
    packed = json.dumps(data, separators=(',', ':')).replace('<', '\\u003c').replace('>', '\\u003e')
    return (root/'scripts/sprint.html').read_text(encoding='utf-8').replace('<!--sprint-data-->', packed)


def publish(root, stage, page, tool, render):
    config = load(root/'config/explorer.json')
    index = load(stage/'data/index.json')
    examples = config['examples']
    all_urls = []
    home = tool['url']
    result_path = 'results/'
    for item in examples:
        if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', item['slug']):
            raise ValueError('Invalid example URL')
    if len({i['slug'] for i in examples}) != len(examples):
        raise ValueError('Duplicate saved result')
    cards = '<ul class="cards">' + ''.join('<li>'+link(home+result_path+i['slug']+'/',i['title'])+'<p>'+escape(i['description'])+'</p></li>' for i in examples)+'</ul>'
    weather_path = result_path + bridge_weather.SLUG + '/'
    cards += '<p>'+link(home+weather_path,bridge_weather.TITLE)+' · '+link(home+'stations/','All bike counter locations')+'</p>'
    notes = '<section class="sources"><h2>Sources and coverage</h2><p>'+escape(METHOD)+'</p><p>Snapshot checked '+escape(index['checked_at'])+'. Searches run in your browser.</p><ul>'
    for info in index['cities'].values():
        date_range = ' · '+info['first']+' to '+info['last'] if 'first' in info else ''
        if info.get('retained'):
            date_range += ' · Historical workbook snapshot checked '+info['checked_at']+' (hosted download unavailable)'
        notes += '<li><strong>'+escape(info['name'])+'</strong>'+escape(date_range)+'<p>'+escape(info['scope'])+'</p>'+link(info['source'],info['publisher'])+' · '+link(info['licence'],'Use terms')+'</li>'
    notes += '</ul></section>'
    related = '<nav aria-label="Related reading"><h2>Related tools and field notes</h2>'+ ' · '.join(link(url,title) for title,url in config['related'])+'</nav>'
    def write(path, prefix, headline, description, content, search_title, script=False):
        view = page.replace('<!--headline-->', escape(headline)).replace('<!--lead-->',escape(description))
        share = path in {'bike-share/','journeys/'}
        tabs = '<nav class="views" aria-label="Bike Counts views">'
        for dest, label in [('', 'Street counters'), ('bike-share/', 'Bike share · Toronto &amp; Buenos Aires'), ('journeys/', 'Toronto bike journeys')]:
            current = ' aria-current="page"' if dest == path else ''
            tabs += f'<a href="{prefix}{dest}"{current}>{label}</a>'
        if path == '':
            view = view.replace('</head>', '<link rel="stylesheet" href="./sprint.css"></head>')
            view = view.replace('<header>', sprint_view(root, stage) + '<header>', 1)
        tabs += '</nav>'
        if path in {'', 'bike-share/'}:
            tabs += f'<a class="sprint-link" href="{prefix}#sprint=toronto&amp;view=play">One hour vs a whole day →</a>'
        view = view.replace('<!--views-->',tabs)
        if share:
            if path == 'bike-share/':
                view = view.replace('</head>', '<link rel="stylesheet" href="./nights.css"></head>')
            view = view.replace('</head>', '<link rel="stylesheet" href="./share.css"></head>')
            view = view.replace('<!--interactive-->', '<script type="module" src="./share.mjs"></script>')
        if path == 'bike-share/':
            view = view.replace('src="./share.mjs"', 'src="./share.mjs?v=nights1"')
        view = view.replace('<!--content-->', content).replace('<!--sources-->','' if share else notes).replace('<!--related-->',related)
        view = view.replace('<!--search-title-->', escape(search_title))
        view = view.replace('<!--interactive-->', '<script type="module" src="./app.mjs"></script>' if script else '')
        record = dict(tool, url=home+path, description=description)
        target = stage/path
        target.mkdir(exist_ok=True, parents=True)
        (target/'index.html').write_text(render(view, record, prefix), encoding='utf-8')
        all_urls.append('https://coolcode.ca'+home+path)
    def preview(preset):
        data = load(stage/'data'/ (preset['city']+'.json'))
        summary, rows = example(data,preset)
        return '<p id="summary" aria-live="polite">'+escape(summary)+'</p>'+table(rows)
    first = examples[0]
    params = {k:first[k] for k in ('city','q','area') if first.get(k)}
    options = ''.join(f'<option value="{escape(k)}">{escape(v["name"])}</option>' for k,v in index['cities'].items())
    controls = f'''<form id="search" hidden>
      <label>City<select name="city" id="city">{options}</select></label>
      <label>Location<select id="site" disabled></select></label>
      <label>Direction or count type<select id="channel" disabled></select></label>
      <label>{escape(FILTER)}<select id="extra" disabled></select></label>
      <label class="narrow">{escape(QUERY)}<input id="q" type="search" placeholder="{escape(PLACEHOLDER)}" disabled></label>
      <button type="button" id="clear">Show all in this city</button>
    </form>
    <div class="browse"><a href="stations/">Browse every station by city</a><span id="matches" role="status"></span></div>
    <p id="coverage"></p>'''
    output = '<a class="night-invite" href="bike-share/#nights"><b>Toronto after dark</b> Game 7 or Nuit Blanche? Compare bike-share starts on either side of midnight →</a>'
    output += '<section class="panel"><h2>Choose a bike counter</h2>'+controls+preview(first)+'<div id="paging" hidden><button type="button" id="prev">Previous</button><span id="range"></span><button type="button" id="next">Next</button></div></section>'
    output += '<noscript><p>The displayed example is available without JavaScript. Open a saved result for its full source notes.</p></noscript>'
    output += '<section><h2>Saved city results</h2>'+cards+'</section>'
    (stage/'data/presets.json').write_text(json.dumps(params,ensure_ascii=False), encoding='utf-8')
    write('', './', HEADLINE, LEAD, output, SEARCH_TITLE, True)
    directory = '<nav aria-label="Jump to a city">'+' · '.join(
        link('#'+key,info['name']) for key,info in index['cities'].items())+'</nav>'
    for key, info in index['cities'].items():
        data = load(stage/'data'/(key+'.json'))
        months = {}
        for series,month,*_ in data['rows']:
            months.setdefault(data['series'][series][0],set()).add(month)
        directory += '<section id="'+escape(key)+'"><h2>'+escape(info['name'])+' · '+str(len(months))+' locations</h2><ul class="stations">'
        for name, dates in sorted(months.items(),key=lambda pair:pair[0].casefold()):
            url = home+'?'+urlencode(dict(city=key,site=name))
            directory += '<li>'+link(url,name)+'<small>'+escape(min(dates))+' to '+escape(max(dates))+'</small></li>'
        directory += '</ul></section>'
    write('stations/', '../', 'Bicycle counters by city',
          'Choose a street, trail or bridge in Halifax, Montréal or Vancouver. Dates show the first and last months with readings. Some months have gaps.',
          directory, 'Bicycle counter locations in Halifax, Montréal and Vancouver')
    write(result_path, '../', 'Saved city results', 'Explore precomputed city results from '+tool['title']+'.', cards, tool['title']+' city results')
    for item in examples:
        params = {k:item[k] for k in ('city','q','area') if item.get(k)}
        body = '<section class="panel"><h2>What the records show</h2>'+preview(item)+ '<p>'+link(home+'?'+urlencode(params),'Explore all matching records')+'</p></section>'
        body += '<section><h2>More city results</h2>'+cards+'</section>'
        write(result_path+item['slug']+'/', '../../', item['title'], item['description'], body, item['title'])
    comparison = load(stage/'data/burrard-weather.json')
    warning = ''
    if comparison['checked'] < index['checked_at']:
        warning = ('<p><strong>Earlier comparison retained.</strong> The last complete workbook and weather check was '
                   + escape(comparison['checked']) + '. The municipal refresh on ' + escape(index['checked_at'])
                   + ' did not revalidate this comparison.</p>')
    write(weather_path, '../../', bridge_weather.TITLE, bridge_weather.DESCRIPTION,
          warning + bridge_weather.render(comparison), bridge_weather.TITLE)
    write('bike-share/', '../', 'Bike share across seasons',
          'Compare Toronto and Buenos Aires by month, or line up summer with summer. Explore weekdays, weekends and the busiest hours in each city.',
          bike_share_view(root, stage), 'Toronto and Buenos Aires bike share by month and hour')
    write('journeys/', '../', 'Toronto bike journeys',
          'Choose a Bike Share Toronto station. See where trips go, where they start and how the pattern changes through the day.',
          journey_view(root, stage), 'Bike Share Toronto trips by station, destination and time')
    from xml.etree.ElementTree import Element, SubElement, ElementTree
    urlset = Element('urlset', xmlns='http://www.sitemaps.org/schemas/sitemap/0.9')
    for url in all_urls:
        SubElement(SubElement(urlset,'url'),'loc').text=url
    ElementTree(urlset).write(stage/'sitemap.xml', encoding='utf-8', xml_declaration=True)
