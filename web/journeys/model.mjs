// A departure time belongs to the trip as a whole, in either direction.
export const fold = text => text.normalize('NFD').replace(/\p{M}/gu,'').toLowerCase().replace(/\s+/g,' ').trim()
const sum = counts => counts.reduce((n,v) => n+v,0)
const total = (counts,band) => band==='all' ? sum(counts) : counts[+band]
const valid = count => Number.isSafeInteger(count) && count>=0

export function choices(edition, query='') {
  const terms=fold(query).replace(/^#/,'').split(' ')
  return Object.entries(edition.names)
    .filter(([id,labels])=>terms.every(t=>fold(id+' '+labels.join(' ')).includes(t)))
    .sort((a,b)=>a[1][0].localeCompare(b[1][0],'en-CA',{numeric:true}) || Number(a[0])-Number(b[0]))
}

export function checkRow(entry,edition,station) {
  const [same,unknown,pairs]=entry
  const other=new Set()
  if(!Array.isArray(pairs)||![same,unknown].every(a=>Array.isArray(a)&&a.length===3&&a.every(valid)))
    throw Error('Invalid overview')
  for(const [id,...counts] of pairs) {
    if(id===station || !valid(id) || !edition.names[id] || other.has(id) || counts.length!==6 ||
      !counts.every(valid) || !sum(counts)) throw Error('Invalid station pairs')
    other.add(id)
  }
  return entry
}

export function rank(entry,band,direction) {
  const [same,unknown,pairs]=entry
  const rows=pairs.map(([id,...counts])=>{
    const first=counts.slice(0,3), second=counts.slice(3)
    const [forward,reverse]=direction==='to'?[second,first]:[first,second]
    return {id,forward,reverse,n:total(forward,band),back:total(reverse,band)}
  }).filter(r=>r.n>0).sort((a,b)=>b.n-a.n || a.id-b.id)
  return {rows,total:sum(rows.map(r=>r.n)),same:total(same,band),unknown:total(unknown,band)}
}

export function dockMatch(meta,edition,id) {
  const labels=edition.names[id]
  const station=meta.docks.stations[id]
  if (!station || labels.length!==1 || !/^[0-9a-f]{32}$/.test(station[0]) || station[1]!==labels[0]) return null
  return station[0]
}

export function dockReading(data,key,label,now=Date.now()) {
  if (data.schema!=='coolcode.dockdiary.v1' || data.network.id!=='bixi-toronto' ||
      data.stations[key]?.name.trim().replace(/\s+/g,' ')!==label) return null
  const snapshot=data.captures.at(-1)
  const hits=snapshot.rows.filter(row=>row[0]===key)
  if (hits.length!==1) return null
  const [,bikes,docks,stamp,,active]=hits[0]
  const capture=Date.parse(snapshot.capturedAt), time=Date.parse(stamp)
  if (!Number.isFinite(time)||!Number.isFinite(capture)||time>capture+60000||capture>now+60000||
      time>now||now-time>2*3600000||capture-time>3600000||!valid(docks)||active!==true) return null
  return {docks,stamp}
}

export function pairsCSV(edition,source,report,direction,band) {
  const header=['First date','Last date','Local start hours','From ID','From','To ID','To','Starts','Reverse starts','All selected starts between different stations']
  const rows=report.rows.map(r=>{
    const [a,b]=direction==='to'?[r.id,source]:[source,r.id]
    return [edition.first,edition.last,band==='all'?'All':edition[+band?'evening':'morning'].join(' to ')+' (end excluded)',
      a,edition.names[a][0],b,edition.names[b][0],r.n,r.back,report.total]
  })
  function cell(v) {
    const text=String(v)
    return '"'+(/^\s*[=+@-]/.test(text)?"'":'')+text.replaceAll('"','""')+'"'
  }
  return [header,...rows].map(line=>line.map(cell).join(',')).join('\r\n')
}
