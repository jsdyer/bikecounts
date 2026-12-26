import {setupNights} from './nights.mjs'
import {cities, names, compare, coverage, peak, downloadRows} from './model.mjs'

const el = id => document.getElementById(id)
function make(tag, text, className) {
  const node = document.createElement(tag)
  if (className) node.className = className
  if (text != null) node.textContent = text
  return node
}
const format = value => Math.round(value).toLocaleString('en-CA')
const percent = value => (100 * value).toFixed(1) + '%'
const time = i => String(i).padStart(2,'0') + ':00'
const state = new URLSearchParams(location.search)
let month = Number(state.get('month')) - 1
let hour = state.has('hour') ? Number(state.get('hour')) : -1
let csvUrl

function link(write) {
  const params = new URLSearchParams(new FormData(el('filters')))
  params.set('month',month+1)
  params.set('hour',hour)
  el('permalink').href = '?' + params + '#seasons'
  if (write) history.replaceState(null, '', el('permalink').href)
}

function updateHour(pair, index, write=true) {
  hour = index
  const display = el('hour-readout')
  display.replaceChildren(make('strong',time(hour)+' to '+time((hour+1)%24)+' local time'))
  for (const city of cities) {
    const b = pair[city]
    display.append(make('span',names[city]+' · '+format(b.hours[hour])+' starts ('+percent(b.hours[hour]/b.trips)+')',city))
  }
  Array.from(el('hours').children).forEach((node,i) => node.setAttribute('aria-pressed',String(i===hour)))
  link(write)
}

function showHours(pair, index, year, write=true) {
  month = index
  Array.from(el('monthly').children).forEach((node,i) => node.setAttribute('aria-pressed',String(i===index)))
  el('period').replaceChildren()
  el('hours').replaceChildren()
  const shares = {}
  for (const city of cities) {
    const b = pair[city]
    const p = make('p')
    p.append(make('strong',names[city]+' · '+b.month+' '+year,city),
      format(b.trips)+' starts on '+b.days+' of '+b.possible+' days. The busiest hour began at '+time(peak(b.hours))+'.')
    el('period').append(p)
    shares[city] = b.hours.map(n => n / b.trips)
  }
  const top = Math.ceil(100 * Math.max(...shares.tor,...shares.ba)) / 100
  el('scale').textContent = 'Share of starts · 0 to '+format(top*100)+'%'
  el('earlier').onclick = () => updateHour(pair,(hour+23)%24)
  el('later').onclick = () => updateHour(pair,(hour+1)%24)
  for (let i=0; i<24; i++) {
    const button = make('button')
    button.title = time(i)+' · '+cities.map(c => names[c]+' '+percent(shares[c][i])).join(' · ')
    button.setAttribute('aria-label',button.title)
    for (const city of cities) {
      const bar = make('i',null,city)
      bar.style.height = (100 * shares[city][i] / top)+'%'
      button.append(bar)
    }
    button.addEventListener('click',() => updateHour(pair,i))
    el('hours').append(button)
  }
  updateHour(pair,Number.isInteger(hour) && hour>=0 && hour<24 ? hour : peak(pair.tor.hours),write)
}

function render(annual, write=true) {
  const {year, align, days, metric} = Object.fromEntries(new FormData(el('filters')))
  const pairs = compare(annual,year,days,align)
  const matched = pairs.filter(p => p.paired)
  el('charts').hidden = !matched.length
  if (!matched.length) {
    el('status').textContent = 'There are no matching months yet. Choose the same calendar months or another year.'
    return
  }
  const best = {}
  for (const c of cities) best[c] = matched[peak(matched.map(p => p[c].rate))]
  el('status').textContent = 'Peak daily averages across '+matched.length+' matched month pairs in '+year+
    ' · '+cities.map(c => names[c]+' in '+best[c][c].month+' ('+format(best[c][c].rate)+' starts/day)').join(' · ')+'.'
  const season = align === 'season' ? 'The seasons are reversed. Toronto’s January pairs with July in Buenos Aires, shifting six months within the same year. ' : ''
  const method = metric === 'index'
    ? '100 is each network’s average daily starts across matched months for the days selected. 150 means 50% above its average.'
    : 'Each bar shows average trip starts per reporting day for the selected days.'
  el('explain').textContent = season+method+' Months without a match are left blank.'
  el('monthly-label').textContent = (metric === 'index' ? 'Daily starts index' : 'Starts per reporting day')+' · '+year
  const top = Math.max(...matched.flatMap(p => cities.map(c => p[c][metric])))
  el('monthly').replaceChildren()
  pairs.forEach((pair,i) => {
    const button = make('button')
    const labels = []
    button.disabled = !pair.paired
    for (const c of cities) {
      const b = pair[c]
      const label = pair.paired ? format(b[metric]) : '—'
      const row = make('span',null,'strip '+c)
      const line = make('i')
      line.style.width = (pair.paired ? 100 * b[metric]/top : 0)+'%'
      row.append(make('span',b.month),line,make('span',label))
      button.append(row)
      labels.push(names[c]+' '+b.month+' '+label)
    }
    button.setAttribute('aria-label',labels.join(', '))
    button.addEventListener('click',() => {
      hour = -1
      showHours(pair,i,year)
      if (matchMedia('(max-width:850px)').matches) el('detail').focus()
    })
    el('monthly').append(button)
  })
  if (csvUrl) URL.revokeObjectURL(csvUrl)
  csvUrl = URL.createObjectURL(new Blob([downloadRows(pairs,year,days)],{type:'text/csv;charset=utf-8'}))
  el('download').href = csvUrl
  el('download').download = ['bike-share',year,days,align].join('-')+'.csv'
  if (!pairs[month]?.paired) month = pairs.indexOf(best.tor)
  showHours(pairs[month],month,year,write)
}

async function start() {
  const response = await fetch('../data/bike-share.json')
  if (!response.ok) throw Error('Snapshot unavailable')
  const {annual} = await response.json()
  const years = coverage(annual)
  for (const {year,complete} of years) el('year').add(new Option(year+(complete ? '' : ' · partial'),year))
  el('year').value = (years.find(y => y.complete) || years[0]).year
  for (const select of el('filters').elements) {
    const value = state.get(select.name)
    if (Array.from(select.options).some(o => o.value === value)) select.value = value
  }
  el('filters').addEventListener('change',event => {
    if (event.target.name !== 'metric') hour = -1
    render(annual)
  })
  el('filters').hidden = false
  render(annual,false)
  setupNights(annual.tor,state)
  if (location.hash==='#seasons' || !location.hash && state.has('year')) el('seasons').scrollIntoView()
}
start().catch(() => {
  el('status').textContent = 'Couldn’t load the charts. Try reloading or use the summaries and source links below.'
})
