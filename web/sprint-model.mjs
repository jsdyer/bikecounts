import {clockSlots} from './bike-share/overnight.mjs'

export function prepare({days,rounds,year}) {
  const dates = Object.keys(days).sort()
  const totals = new Map(dates.map(date=>[date, days[date].reduce((a,b)=>a+b,0)]))
  const available = date => clockSlots(date).flatMap((n,i)=>n===1 ? [i] : [])
  function valid([date,hour,rival]) {
    return totals.has(date) && totals.has(rival) && available(date).includes(hour)
  }
  if (!rounds.length || !rounds.every(valid)) throw Error('Review the bike race presets')
  function race(params) {
    if (!valid(params)) return null
    const [date,hour,rival] = params
    const one = days[date][hour], all = totals.get(rival)
    return {
      one, all, winner: one > all ? 0 : one < all ? 1 : 2, gap: Math.abs(one-all),
      beaten: dates.filter(d=>totals.get(d)<one).length,
      matches: dates.filter(d=>totals.get(d)===all),
      periods: clockSlots(rival).reduce((a,b)=>a+b,0)
    }
  }
  function step([date,hour,rival], offset) {
    const times = available(date)
    return [date,times[(times.indexOf(hour)+offset+times.length)%times.length],rival]
  }
  function fromHash(hash) {
    const params = new URLSearchParams(hash.slice(1))
    if (params.get('sprint')!=='toronto') return null
    const at = params.get('hour') ?? ''
    const triple = [params.get('date'),Number(at),params.get('day')]
    const custom = ['date','hour','day'].some(k=>params.has(k))
    if (custom && (!/^\d{1,2}$/.test(at) || !valid(triple))) return null
    return {triple:custom?triple:rounds[0], answer:params.get('view')==='answer'}
  }
  function link(triple,answer) {
    const [date,hour,day] = triple
    const extra = triple.join()===rounds[0].join()?'':'&'+new URLSearchParams({date,hour,day})
    return '#sprint=toronto&view='+(answer?'answer':'play')+extra
  }
  return {dates,rounds,year,available,race,step,fromHash,link}
}
