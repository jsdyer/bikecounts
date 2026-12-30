import {prepare} from './sprint-model.mjs'

const by = name=>document.getElementById('sp-'+name)
const panel = document.getElementById('sprint')
const picks = document.getElementById('sprint-picks')
const heading = document.getElementById('sprint-title')
const result = document.getElementById('sprint-result')
const fmt = n=>n.toLocaleString('en-CA')
const local = new Intl.DateTimeFormat('en-US',{timeZone:'UTC',month:'short',day:'numeric'})
const shortDate = date=>local.format(new Date(date+'T00:00Z'))
const hourText = n=>(n%12||12)+(n%24<12?' am':' pm')
const interval = n=>hourText(n)+' – '+hourText(n+1)
const data = JSON.parse(document.getElementById('sprint-data').textContent)
const model = prepare(data)
let current, answer
const bars = panel.querySelectorAll('.sp-track span')
by('year').textContent = model.year
by('archive').href = data.url
by('method').textContent = 'Each bar compares starts from one local hour with the sum of a date’s hourly counts. Choose from '+model.dates.length+' dates in '+model.year+'. The clock change can skip or repeat an hour. Those two time slots are unavailable as individual hours. Both days keep their recorded totals.'
function fields(date,at) {
  const hours = model.available(date)
  by('at').replaceChildren(...hours.map(n=>new Option(interval(n),n)))
  if (hours.includes(at)) by('at').value = at
}
function initFields() {
  if (!by('date').options.length) {
    for (const id of ['date','rival']) {
      by(id).replaceChildren(...model.dates.map(d=>new Option(shortDate(d),d)))
    }
  }
  by('date').value=current[0]
  by('rival').value=current[2]
  fields(current[0],current[1])
}
function draw(triple,reveal,guess) {
  current = triple
  answer = reveal
  const [date,hour,day]=triple
  const {winner,gap,one,all,matches,beaten,periods}=model.race(triple)
  panel.hidden=false
  by('custom').open=false
  if (by('date').options.length) initFields()
  by('url').hidden=true
  by('copy').textContent=answer?'Copy result':'Copy race'
  by('again').hidden=by('change').hidden=!answer
  picks.hidden=answer
  panel.classList.toggle('finished',answer)
  const feedback = guess===undefined?'':guess===winner?'Correct! ':'Good try. '
  heading.textContent=answer ? (['One hour wins','Whole day wins','Exactly tied!'][winner]+(gap?' by '+fmt(gap):'')) : 'Which had more bike trips?'
  result.textContent=answer?feedback+'That hour beat '+fmt(beaten)+' of '+model.dates.length+' daily totals.':'One hour against a whole day. Pick the winner.'
  by('hour').textContent=shortDate(date)+' · '+interval(hour)
  by('day').textContent=shortDate(day)+' · All '+periods+' hours'
  by('one').textContent=answer?fmt(one):'?'
  by('all').textContent=answer?fmt(all):'?'
  bars.forEach((bar,i)=>{bar.style.width=answer ? ((i?all:one)/Math.max(1,one,all))*100+'%' : '0%'})
  by('matches').replaceChildren()
  if (answer && matches.length>1) {
    const note=document.createElement('b')
    note.textContent=fmt(all)+' starts on '+matches.length+' dates'
    by('matches').append(note)
    for (const d of matches) {
      const btn=document.createElement('button')
      btn.textContent=shortDate(d)
      btn.setAttribute('aria-pressed',String(day===d))
      btn.onclick=()=>move([date,hour,d],true)
      by('matches').append(btn)
    }
  }
}
function move(triple,show,pick) {
  history.replaceState(null,'',model.link(triple,show))
  draw(triple,show,pick)
  heading.focus({preventScroll:true})
  window.scrollTo(0,0)
}
picks.querySelectorAll('button').forEach((b,i)=>b.onclick=()=>move(current,true,i))
by('again').onclick=()=>move(current,false)
by('prev').onclick=()=>move(model.step(current,-1),true)
by('later').onclick=()=>move(model.step(current,1),true)
by('next').onclick=()=>{
  const at=model.rounds.findIndex(r=>r.join()===current.join())
  move(model.rounds[(at+1)%model.rounds.length],false)
}
// A toggle event may arrive after the visitor has changed a date.
// Populate only on first expansion. Later races reset the selection in draw.
function ensureFields() {
  if (!by('date').options.length) initFields()
}
by('custom').ontoggle=()=>{if (by('custom').open) ensureFields()}
panel.querySelector('a[href="#sp-custom"]').onclick=e=>{
  e.preventDefault()
  by('custom').open=true
  ensureFields()
  by('date').focus({preventScroll:true})
  by('custom').scrollIntoView({block:'center'})
}
by('date').onchange=()=>fields(by('date').value,Number(by('at').value))
by('go').onclick=()=>move([by('date').value,Number(by('at').value),by('rival').value],true)
by('copy').onclick=async()=>{
  const url=new URL(model.link(current,answer),location.href)
  url.search=''
  try {
    await navigator.clipboard.writeText(url.href)
    by('copy').textContent='Copied!'
  } catch {
    by('url').hidden=false
    by('url').value=url.href
    by('url').select()
  }
}
function route(){
  const state=model.fromHash(location.hash)
  if (!state) {
    const shown=!panel.hidden
    panel.hidden=true
    if (shown && location.hash==='#main') document.getElementById('main').scrollIntoView()
    return
  }
  draw(state.triple,state.answer)
  window.scrollTo(0,0)
}
window.addEventListener('hashchange',route)
route()
