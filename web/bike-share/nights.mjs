import {hours, night, midnightRank} from './overnight.mjs'

const el = id => document.getElementById(id)
const clock = hour => String(hour).padStart(2,'0')+':00'
const count = n => n===null ? '—' : n.toLocaleString('en-CA')
const stamp = day => new Date(day+'T12:00Z').toLocaleDateString('en-US',
  {month:'short',day:'numeric',year:'numeric',timeZone:'UTC'})
function node(tag, text) {
  const item = document.createElement(tag)
  item.textContent = text
  return item
}
function link(text, href) {
  const a = node('a',text)
  a.href = href
  return a
}

export function setupNights(annual, params) {
  const {events,pairs} = JSON.parse(el('nights').dataset.nights)
  const dates = Object.values(annual).flatMap(file=>Object.keys(file.days)).sort()
  const fields = [el('night-a'),el('night-b')]
  const first = dates[0], last = dates.at(-1)
  const query = [params.get('night'),params.get('against')]
  const valid = date => /^\d{4}-\d{2}-\d{2}$/.test(date) && date>=first && date<=last &&
    Number.isFinite(Date.parse(date)) && new Date(date+'T00:00Z').toISOString().slice(0,10)===date
  let i = hours.indexOf(Number(params.get('at')))
  if (i < 0) i = hours.indexOf(0)
  let evenings, records
  const label = day => events[day]?.name || 'Night of '+stamp(day)
  const choose = (index,write=true)=>{
    i = index
    const current = records.map(r=>r[i])
    const time = clock(hours[i])
    el('night-time').textContent = time+(hours[i]===0?' · Midnight':'')
    el('night-back').disabled = !i
    el('night-back').title = i ? 'Back to '+clock(hours[i-1]) : 'Start of chart'
    el('night-forward').title = i<hours.length-1 ? 'On to '+clock(hours[i+1]) : 'End of chart'
    el('night-forward').disabled = i===hours.length-1
    const values = el('night-values'), files = el('night-files')
    values.replaceChildren()
    files.replaceChildren()
    current.forEach((record,j)=>{
      const row = node('div','')
      const description = node('span',label(evenings[j]))
      description.append(node('small',stamp(record.date)+' · '+time))
      const a = link(count(record.value),'#night-notes')
      a.setAttribute('aria-label',label(evenings[j])+', '+record.date+' '+time+', '+
        (record.value===null?'unavailable':count(record.value)+' starts')+'. Show sources')
      a.onclick = ()=>{el('night-notes').open=true}
      row.append(description,a)
      values.append(row)
      const line = node('span',record.date+' '+time+' · ')
      if (record.url) line.append(link(record.year+' Toronto ZIP (large)',record.url))
      else line.append('No annual file in this edition')
      line.append(' · '+(record.value===null?'Unavailable':count(record.value)+' starts'))
      files.append(line)
    })
    const [a,b] = current
    const rank = midnightRank(annual,a)
    let note
    if (current.some(r=>!r.periods)) note = 'The clocks skipped this hour. A comparison is unavailable.'
    else if (current.some(r=>r.value===null)) note = 'Missing records for this date. A dash keeps the gap visible.'
    else if (current.some(r=>r.periods>1)) note = 'The starred hour occurred twice. Its combined count covers two clock hours.'
    else if (rank) {
      const before = records.map(r=>r[i-1].value)
      const other = midnightRank(annual,b)
      if (a.year===b.year && rank.rank!==other.rank && Math.max(rank.rank,other.rank)===2) {
        note = 'The two busiest midnight hours among '+rank.days+' reported dates in '+a.year+'.'
      } else if (a.year===b.year) {
        note = 'Ranks '+rank.rank+' and '+other.rank+' among '+rank.days+' reported midnights in '+a.year+'.'
      } else {
        note = 'Midnight ranks · '+a.year+' · '+rank.rank+' of '+rank.days+' reported dates. '+b.year+' · '+other.rank+' of '+other.days+'.'
      }
      if (before.every(n=>n!==null) && (a.value-b.value)*(before[0]-before[1])<0) note += ' Go back one hour and the order flips.'
    } else {
      const diff = Math.abs(a.value-b.value)
      note = diff ? label(evenings[a.value>b.value?0:1])+' had '+count(diff)+' more '+(diff===1?'start.':'starts.') : 'Both nights had the same count.'
      if (hours[i]===23) note += ' Step forward to midnight.'
    }
    el('night-twist').textContent = note
    Array.from(el('night-bars').children).forEach((button,j)=>button.setAttribute('aria-pressed',j===i))
    const selection = new URLSearchParams({night:evenings[0],against:evenings[1],at:time.slice(0,2)})
    el('night-link').href = '?'+selection+'#nights'
    if (write) history.replaceState(null,'',el('night-link').href)
  }

  function draw(days,write=true) {
    evenings = days
    fields.forEach((input,j)=>input.value=days[j])
    records = days.map(d=>night(annual,d))
    const top = Math.max(1,...records.flat().map(r=>r.value??0))
    el('night-scale').textContent = 'Trip starts per local hour · 0 to '+count(top)
    const bars = el('night-bars')
    bars.replaceChildren()
    hours.forEach((hour,k)=>{
      const button = node('button','')
      const pair = records.map(r=>r[k])
      const flagged = pair.some(r=>r.periods!==1)
      const group = node('span','')
      const text = pair.map((r,j)=>label(days[j])+', '+r.date+' '+clock(hour)+', '+
        (r.value===null?'missing':count(r.value)+' starts')+(r.periods===2?' in repeated hour':'')).join('. ')
      button.setAttribute('aria-label',text)
      button.title = text
      for (const r of pair) {
        const bar = node('i',r.value===null?'–':'')
        if (r.value!==null) bar.style.height = (100*r.value/top)+'%'
        if (r.periods===2) bar.className = 'doubled'
        group.append(bar)
      }
      button.append(group,node('small',clock(hour).slice(0,2)+(flagged?'*':'')))
      button.onclick = ()=>choose(k)
      bars.append(button)
    })
    const clocks = records.flat().filter(r=>r.periods!==1)
    el('night-clock').textContent = [...new Set(clocks.map(r=>'* '+stamp(r.date)+' · '+clock(r.hour)+
      (r.periods===2?' occurred twice, after midnight. Both hours are grouped together.':' was skipped.')))].join(' ')
    const context = el('night-context')
    context.replaceChildren()
    for (const day of new Set(days)) {
      const event = events[day]
      if (!event) continue
      context.append(link((event.context || event.name)+' · '+stamp(day), event.source),' · ')
      if (event.scorecard) context.append(link('Open the scorecard',event.scorecard),' · ')
    }
    context.append('These are system-wide trip starts. They can’t identify event visitors or explain why people rode.')
    Array.from(el('night-presets').children).forEach((button,j)=>{
      button.setAttribute('aria-pressed',pairs[j][1]===days[0] && pairs[j][2]===days[1])
    })
    choose(i,write)
  }

  for (const [title,a,b] of pairs) {
    const button = node('button',title)
    button.onclick = ()=>{i=hours.indexOf(0);draw([a,b])}
    el('night-presets').append(button)
  }
  for (const field of fields) {
    field.min=first
    field.max=last
    field.onchange = ()=>{
      const days = fields.map(f=>f.value)
      if (days.every(valid)) draw(days)
      else field.reportValidity()
    }
    field.onblur = ()=>{if (!valid(field.value)) field.value=evenings[fields.indexOf(field)]}
  }
  el('night-limits').textContent = 'Reported dates run from '+stamp(first)+' to '+stamp(last)+'. The last night ends outside this edition.'
  el('night-back').onclick = ()=>choose(i-1)
  el('night-forward').onclick = ()=>choose(i+1)
  const requested = query.every(valid)
  draw(requested?query:pairs[0].slice(1),false)
  if (!requested && query.some(d=>d!==null)) el('night-twist').textContent = 'These dates are outside the archive. Showing the opening comparison.'
  el('night-tool').hidden = false
  el('night-example').hidden = true
  if (location.hash==='#night-notes') {
    el('night-notes').open = true
    el('night-notes').scrollIntoView()
  }
}
