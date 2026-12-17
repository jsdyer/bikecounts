import {choices,checkRow,rank,dockMatch,dockReading,pairsCSV,fold} from './model.mjs'

const $=id=>document.getElementById(id)
const el=(tag,text,cls='')=>{
  const node=document.createElement(tag)
  node.className=cls
  node.textContent=text
  return node
}
const num=n=>n.toLocaleString('en-CA')
const time=h=>new Date(Date.UTC(2026,0,1,h)).toLocaleTimeString('en-CA',{hour:'numeric',timeZone:'UTC'}).replaceAll('.','')
const hours=pair=>pair.map(time).join('–')
const range=d=>d.first+' to '+d.last
const sum=values=>values.reduce((n,x)=>n+x,0)
const limit=6
const prefix='../data/journeys/'
const cache=new Map()
let archive, csvURL, sequence=0

async function loadShard(edition,id) {
  const bucket=id%edition.hashes.length
  const file=prefix+edition.year+'/'+bucket+'.json'
  if(!cache.has(file)){
    const res=await fetch(file)
    if(!res.ok) throw Error()
    const bytes=await res.arrayBuffer()
    const hash=await crypto.subtle.digest('SHA-256',bytes)
    const hex=Array.from(new Uint8Array(hash),x=>x.toString(16).padStart(2,'0')).join('')
    if(hex!==edition.hashes[bucket]) throw Error()
    if(cache.size>=5)cache.delete(cache.keys().next().value)
    cache.set(file,JSON.parse(new TextDecoder().decode(bytes)))
  }
  return checkRow(cache.get(file)[id],edition,id)
}

async function checkDocks(key,label,button,status) {
  button.disabled=true
  status.textContent='Checking Toronto’s latest saved sample…'
  try{
    if(!archive) {
      const res=await fetch('https://coolcode.ca/dockdiary/data/bixi-toronto.json')
      if(!res.ok) throw Error()
      archive=await res.json()
    }
    const observation=dockReading(archive,key,label)
    if(!observation){
      status.textContent='No verified sample in the last two hours. Check Dock Diary for station status.'
      return
    }
    const stamp=new Date(observation.stamp).toLocaleString('en-CA',{timeZone:'America/Toronto',month:'short',day:'numeric',hour:'numeric',minute:'2-digit'})
    status.textContent=num(observation.docks)+' return spaces reported '+stamp+' Toronto time. Availability may have changed.'
  }catch{
    status.textContent='Couldn’t read the saved samples. Try again or open Dock Diary.'
    button.disabled=false
  }
}

async function init() {
  const res=await fetch(prefix+'index.json')
  if(!res.ok) throw Error()
  const data=await res.json()
  const params=new URLSearchParams(location.search)
  const years=Object.keys(data.years).filter(k=>/^\d{4}$/.test(k)).sort().reverse()
  const initial=years.find(k=>data.years[k].first===k+'-01-01' && data.years[k].last===k+'-12-31') || years[0]
  let edition=data.years[years.includes(params.get('year'))?params.get('year'):initial]
  let station=Number(params.get('station')), other=Number(params.get('other'))
  let direction=params.get('direction')==='to'?'to':'from'
  let band=['0','1'].includes(params.get('band'))?params.get('band'):'all'
  let entry,report,filtered,page=0
  const name=id=>edition.names[id][0]
  const labels=id=>edition.names[id].join(' / ')
  const button=(label,click)=>{
    const b=el('button',label)
    b.type='button'; b.onclick=click
    return b
  }
  function setURL() {
    const fields=new URLSearchParams({year:edition.year,station,direction,band})
    if(other)fields.set('other',other)
    $('permalink').href='?'+fields
    history.replaceState(null,'',$('permalink').href)
  }

  function pair() {
    const selected=report.rows.find(r=>r.id===other)
    $('compare').hidden=!selected
    if(!selected)return
    const [a,b]=direction==='from'?[station,other]:[other,station]
    $('pair-title').textContent=name(a)+' → '+name(b)
    const tops=Math.max(...selected.forward,...selected.reverse)
    const scale=Math.max(tops,1)
    $('routes').replaceChildren()
    for(const [i,label] of ['Morning','Evening','Other hours'].entries()){
      const row=el('div','','two-way')
      row.append(el('div',label,'part'))
      for(const [side,value] of [selected.forward[i],selected.reverse[i]].entries()) {
        const item=el('div','','bar '+(side?'in':'out'))
        const track=el('div','','track')
        const fill=el('div','','fill')
        fill.style.width=100*value/scale+'%'
        track.append(fill)
        item.append(el('span',side?'← Reverse':'→ As shown'),track,el('b',num(value)))
        row.append(item)
      }
      $('routes').append(row)
    }
    $('routes').append(el('p','All day · '+num(sum(selected.forward))+' as shown and '+num(sum(selected.reverse))+' in reverse.'))
    $('swap').textContent='Explore from '+name(b)
    $('swap').onclick=()=>{ direction='from'; choose(b,0); $('station').focus() }
    const key=dockMatch(data,edition,b)
    $('dock').replaceChildren(el('h3','Returning a bike at '+name(b)+'?'))
    if(key){
      const link=el('a','Open this station in Dock Diary →')
      link.href='https://coolcode.ca/dockdiary/?network=bixi-toronto&station='+key+'#station-name'
      const status=el('p','Loads Toronto’s saved readings from CoolCode. This can be a large download.','caution')
      status.setAttribute('role','status')
      const check=button('Check recent return spaces',()=>checkDocks(key,name(b),check,status))
      $('dock').append(link,check,status)
    }else{
      const link=el('a','Search Toronto in Dock Diary →')
      link.href='https://coolcode.ca/dockdiary/?network=bixi-toronto'
      $('dock').append(el('p','No exact station match in the recent directory.'),link)
    }
  }

  function list() {
    const term=fold($('target').value).replace(/^#/,'')
    filtered=report.rows.filter(r=>fold(r.id+' '+labels(r.id)).includes(term))
    const start=page*limit
    const items=filtered.slice(start,start+limit)
    $('leaders').replaceChildren()
    for(const r of items){
      const b=button('',()=>{
        other=r.id
        pair(); setURL()
        for(const peer of $('leaders').children) peer.setAttribute('aria-pressed',String(peer===b))
        if(matchMedia('(max-width:800px)').matches) $('compare').focus()
      })
      const percent=r.n/report.total*100
      b.setAttribute('aria-pressed',String(other===r.id))
      b.dataset.id=r.id
      b.style.setProperty('--size',100*r.n/report.rows[0].n+'%')
      b.append(el('span',name(r.id)),el('strong',num(r.n)),
        el('small','#'+r.id+(edition.names[r.id].length>1?' · Other label '+edition.names[r.id].slice(1).join(', '):'')),
        el('small',(percent<.1?'<0.1':percent.toFixed(1))+'%'))
      $('leaders').append(b)
    }
    if(!items.length)$('leaders').append(el('p',report.rows.length?'No match in this list. Try another street or ID.':'No trips in this selection. Try All day or the other direction.'))
    $('previous').disabled=!start
    $('next').disabled=start+items.length>=filtered.length
    $('range').textContent=items.length?(start+1)+'–'+(start+items.length)+' of '+num(filtered.length):'0 stations'
  }

  function display() {
    if(!entry)return
    report=rank(entry,band,direction)
    const outgoing=direction==='from'
    for(const key of ['band','direction']){
      for(const b of $(key).children)b.setAttribute('aria-pressed',String(b.dataset.value===(key==='band'?band:direction)))
    }
    const units=['morning','evening']
    $('window').textContent='Local start times in Toronto · Morning '+hours(edition.morning)+' · Evening '+hours(edition.evening)
    const span=band==='all'?'':units[band]+' '
    const otherN=num(report.rows.length)+' other station'+(report.rows.length===1?'':'s')
    $('readout').textContent=num(report.total)+' '+span+'trips '+(outgoing?'from '+name(station)+' to '+otherN:'to '+name(station)+' from '+otherN)+' · '+range(edition)
    $('limits').textContent=num(report.same)+' same-station trips left out.'+
      (outgoing?' '+num(report.unknown)+' starts without a matched destination.':' Trips without a matched origin stay out of the ranking.')+
      (edition.names[station].length>1?' Other labels for this number include '+edition.names[station].slice(1).join(', ')+'.':'')
    if(!report.rows.some(r=>r.id===other))other=report.rows[0]?.id||0
    $('rank-title').textContent=outgoing?'Top destinations':'Top origins'
    $('target').value=''
    page=Math.max(0,Math.floor(report.rows.findIndex(r=>r.id===other)/limit))
    list(); pair(); setURL()
    if(csvURL)URL.revokeObjectURL(csvURL)
    csvURL=URL.createObjectURL(new Blob(['\ufeff',pairsCSV(edition,station,report,direction,band)],{type:'text/csv;charset=utf-8'}))
    $('download').href=csvURL
    $('download').download='toronto-'+edition.year+'-'+direction+'-'+station+'-'+(units[band]||'all')+'.csv'
    $('download').hidden=!report.rows.length
    $('answers').hidden=false
  }

  function options(){
    const rows=choices(edition,$('find').value)
    const select=$('station')
    select.replaceChildren()
    const current=rows.some(([id])=>+id===station)
    if(!current)select.add(new Option(rows.length?'Choose from '+rows.length+' matches':'No matching stations',''))
    for(const [id,names] of rows)select.add(new Option(names[0]+' · #'+id,id))
    select.disabled=!rows.length
    select.value=current?String(station):''
    return rows
  }
  async function choose(id,next=0,keep=false){
    const token=++sequence
    entry=null
    station=edition.names[id]?id:edition.names[data.start]?data.start:Number(Object.keys(edition.names)[0])
    other=next
    if(!keep)$('find').value=''
    options()
    $('state').textContent='Checking trips for '+name(station)+'…'
    $('answers').hidden=true
    try{
      const row=await loadShard(edition,station)
      if(token!==sequence)return
      entry=row
      display()
      $('state').textContent=''
    }catch{
      if(token===sequence)$('state').textContent='Could not verify this station’s trips. Reload for a fresh copy.'
    }
  }
  function examples(){
    $('examples').replaceChildren(el('span','Try'))
    for(const id of data.examples.filter(id=>edition.names[id]))$('examples').append(button(name(id),()=>choose(id)))
  }
  for(const y of years)$('edition').add(new Option(range(data.years[y]),y))
  $('edition').value=edition.year
  $('edition').onchange=()=>{edition=data.years[$('edition').value]; examples(); choose(station,other)}
  $('station').onchange=()=>{if($('station').value)choose(+$('station').value,0,true)}
  $('find').oninput=()=>{
    const rows=options()
    if(rows.length===1)choose(Number(rows[0][0]),0,true)
    else if(!$('station').value){
      sequence++
      entry=null
      $('answers').hidden=true
      $('state').textContent=rows.length?'Choose a station from the matching names.':'No matching stations. Try a different street or station number.'
    }else if(!entry)choose(station,other,true)
  }
  $('find').onkeydown=e=>{
    if(e.key==='Enter'&&$('station').options.length>0&&$('station').options[0].value===''){
      const first=$('station').options[1]?.value
      if(first)choose(+first,0,true)
    }
  }
  for(const key of ['band','direction'])for(const b of $(key).children)b.onclick=()=>{
    if(key==='band')band=b.dataset.value
    else direction=b.dataset.value
    display()
  }
  $('target').oninput=()=>{page=0; list()}
  $('previous').onclick=()=>{page--;list()}
  $('next').onclick=()=>{page++;list()}
  examples()
  $('chooser').hidden=false
  await choose(station,other)
}
init().catch(()=>{$('state').textContent='The Toronto journey index could not be loaded. Try reloading.'})
