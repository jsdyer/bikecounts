// Use UTC only to move between calendar labels. Published start times are local.
export const hours = [18,19,20,21,22,23,0,1,2,3,4,5]
const toronto = new Intl.DateTimeFormat('en-CA',{timeZone:'America/Toronto',hour:'2-digit',hourCycle:'h23'})
export function nextDay(stamp) {
  const d = new Date(stamp+'T00:00Z')
  d.setUTCDate(d.getUTCDate()+1)
  return d.toISOString().slice(0,10)
}

export function clockSlots(day) {
  // Toronto's UTC offset is -04 or -05 in the captured years. Count local
  // hour labels on the actual date, including the fall repeat and spring gap.
  const midnight = Date.parse(day+'T00:00Z')
  const visits = Array(24).fill(0)
  for (let i=4;i<=28;i++) {
    const h = Number(toronto.format(midnight+i*3600000))
    if ((i===4 && h===23) || (i===28 && h===0)) continue
    visits[h]++
  }
  return visits
}

export function night(annual, evening) {
  const morning = nextDay(evening)
  const slots = clockSlots(morning)
  return hours.map(hour=>{
    const date = hour<6 ? morning : evening
    const year = date.slice(0,4)
    const entry = annual[year]
    const day = entry?.days[date]
    const periods = hour<6 ? slots[hour] : 1
    const n = day?.[hour]
    const value = periods && Number.isSafeInteger(n) && n>=0 ? n : null
    return {date, year, hour, value, periods, url:entry?.url}
  })
}

export function midnightRank(annual,record) {
  if (record.value===null || record.hour!==0) return null
  const values = Object.values(annual[record.year].days).map(d=>d[0]).filter(n=>Number.isSafeInteger(n) && n>=0)
  return {rank:1+values.filter(n=>n>record.value).length, days:values.length}
}
