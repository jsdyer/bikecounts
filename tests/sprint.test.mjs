import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {prepare} from '../web/sprint-model.mjs'

const load=name=>JSON.parse(readFileSync(new URL('../'+name,import.meta.url)))
const config=load('config/sprint.json')
const {days}=load('web/data/bike-share.json').annual.tor[config.year]
const model=prepare({...config,days})

test('the busiest Toronto hour beats the same count on three dates by 18 starts',()=>{
  const first=model.race(config.rounds[0])
  assert.equal(first.one, Math.max(...Object.values(days).flat()))
  assert.equal(first.one,5285)
  assert.equal(first.all,5267)
  assert.equal(first.winner,0)
  assert.equal(first.beaten,36)
  assert.equal(first.gap,18)
  assert.deepEqual(first.matches,['2025-01-04','2025-03-30','2025-12-21'])
  assert.deepEqual(config.rounds.slice(0,3).map(r=>model.race(r).winner),[0,2,1])
})

test('365 dates, including 23 and 25 hour whole days, without fictitious individual hours',()=>{
  assert.equal(model.dates.length,365)
  const [a,b]=['2025-03-09','2025-11-02']
  assert.equal(model.race([a,2,a]),null)
  assert.equal(model.race([b,1,a]),null)
  assert.deepEqual(model.step([a,1,b],1),[a,3,b])
  assert.deepEqual(model.step([b,2,a],-1),[b,0,a])
  assert.equal(model.race([a,3,b]).periods,25)
  assert.equal(model.race([b,2,a]).periods,23)
  for (const d of model.dates) {
    const race=model.race([d,0,d])
    assert.equal(race.one,days[d][0])
    assert.equal(race.all,days[d].reduce((a,b)=>a+b))
    assert.ok(race.matches.includes(d))
  }
})

test('deep links keep custom rounds, including midnight, and reject incomplete selections',()=>{
  const custom=['2025-06-14',0,'2025-09-21']
  const extended=prepare({days,...config, rounds:[...config.rounds,custom]})
  for(const answer of [true,false]) for (const triple of extended.rounds){
    assert.deepEqual(extended.fromHash(extended.link(triple,answer)),{triple,answer})
  }
  for(const hash of ['#nights','#sprint=toronto&date=2025-01-01','#sprint=toronto&date=2025-02-31&hour=1&day=2025-01-01']){
    assert.equal(model.fromHash(hash),null)
  }
  for(const hour of [24,1.5,-1]) assert.throws(()=>prepare({...config,days,rounds:[[custom[0],hour,custom[2]]]}))
})
