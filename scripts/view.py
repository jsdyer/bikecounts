HEADINGS = ['Month', 'Station', 'Series', 'Passages', 'Days reporting', 'Per reporting day']
FILTER = 'Reporting year'
QUERY = 'Narrow the list (optional)'
PLACEHOLDER = 'Street, bridge, direction or counter ID'
HEADLINE = 'Bike counts by location'
LEAD = 'Choose a street, bridge or trail in Halifax, Montréal or Vancouver. Compare monthly bicycle traffic and see how many days the counter reported.'
SEARCH_TITLE = 'Monthly bicycle counts in Halifax, Montréal and Vancouver'
COLOUR = '#303e68'
METHOD = 'Passages can include the same cyclist more than once. A reporting day has at least one numeric measurement, including zero. It can be incomplete. Blanks and unreported days add no volume. Directional and site-wide series can overlap and should be compared separately.'


def example(data, preset):
    query = preset['q'].casefold().split()
    matches = {i for i, labels in enumerate(data['series']) if all(q in ' '.join(labels).casefold() for q in query)}
    rows = sorted((row for row in data['rows'] if row[0] in matches), key=lambda row:row[1], reverse=True)
    if not rows:
        raise ValueError('No counter records for '+preset['slug'])
    station, month, count, days, calendar = rows[0]
    site, channel, code = data['series'][station]
    summary = (f'In {month}, {site} recorded approximately {count:,.0f} passages on {days} of {calendar} days '
               f'for {channel} ({code}), averaging {count/days:,.1f} per reporting day.')
    return summary, [[m, data['series'][s][0], ' · '.join(data['series'][s][1:]), f'{n:,.0f}',
                      f'{d} / {c}', f'{n/d:,.1f}'] for s,m,n,d,c in rows[:12]]
