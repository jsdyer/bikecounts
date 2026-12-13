export const cities = ['tor', 'ba']
export const names = {tor:'Toronto', ba:'Buenos Aires'}
export const months = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ')

function include(day, group) {
  const weekday = day.getUTCDay() % 6 !== 0
  return group === 'all' || (group === 'weekdays' ? weekday : !weekday)
}

export function coverage(annual) {
  return Object.keys(annual.tor).filter(y => annual.ba[y]).sort().reverse().map(year => {
    const days = new Date(Date.UTC(+year,1,29)).getUTCDate() === 29 ? 366 : 365
    const complete = cities.every(c => Object.keys(annual[c][year].days).length === days)
    return {year, complete}
  })
}

function groupDays(days, year, group) {
  const buckets = months.map((month, index) => {
    let possible = 0
    for (let d = 1; d <= new Date(Date.UTC(+year,index+1,0)).getUTCDate(); d++) {
      if (include(new Date(Date.UTC(+year,index,d)), group)) possible++
    }
    return {month, possible, days:0, trips:0, hours:Array(24).fill(0)}
  })
  for (const [stamp, hours] of Object.entries(days)) {
    const date = new Date(stamp+'T00:00Z')
    if (!include(date,group)) continue
    const bucket = buckets[date.getUTCMonth()]
    bucket.days++
    hours.forEach((n,i) => { bucket.hours[i] += n; bucket.trips += n })
  }
  return buckets.map(b => ({...b, rate:b.days ? b.trips / b.days : null}))
}

export function compare(annual, year, group, align) {
  const tor = groupDays(annual.tor[year].days, year, group)
  const ba = groupDays(annual.ba[year].days, year, group)
  const pairs = tor.map((t,i) => {
    const b = ba[(i + (align === 'season' ? 6 : 0)) % 12]
    return {tor:t, ba:b, paired:!!(t.days && b.days)}
  })
  const matched = pairs.filter(p => p.paired)
  for (const city of cities) {
    let count = 0, days = 0
    for (const pair of matched) {
      count += pair[city].trips
      days += pair[city].days
    }
    for (const p of pairs) p[city].index = p.paired && count ? p[city].rate * 100 * days / count : null
  }
  return pairs
}

export function peak(values) {
  return values.indexOf(Math.max(...values))
}

export function downloadRows(pairs, year, group) {
  const rows = [['year','days','Toronto month','Buenos Aires month','city','reported days','calendar days',
    'starts','starts per reported day','index (100 = matched daily average)',
    ...Array.from({length:24}, (_,i) => i+':00 local starts')]]
  for (const pair of pairs) for (const city of cities) {
    const b = pair[city]
    rows.push([year,group,pair.tor.month,pair.ba.month,names[city],b.days,b.possible,
      b.days ? b.trips : '',b.rate?.toFixed(2),b.index?.toFixed(2),...(b.days ? b.hours : Array(24))])
  }
  return rows.map(row => row.join(',')).join('\r\n')
}
