import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {hours,night,midnightRank} from '../web/bike-share/overnight.mjs'
const source=JSON.parse(readFileSync(new URL('../web/data/bike-share.json',import.meta.url))).annual.tor

test('two Toronto Saturdays swap places across midnight before the clock moves',()=>{
  const game=night(source,'2025-11-01'), art=night(source,'2025-10-04')
  assert.deepEqual(game.map(r=>r.hour),hours)
  assert.deepEqual(game.slice(5,9).map(r=>r.value),[385,2520,1848,293])
  assert.deepEqual(art.slice(5,9).map(r=>r.value),[1602,1353,1185,881])
  assert.equal(game[6].date,'2025-11-02')
  assert.deepEqual(midnightRank(source,game[6]),{rank:1,days:365})
  assert.deepEqual(midnightRank(source,art[6]),{rank:2,days:365})
  assert.deepEqual(game.slice(5,9).map(r=>r.periods),[1,1,2,1])
  assert.ok(art.every(r=>r.periods===1))
})

test('a spring skip is distinct from a reported zero, and absent dates remain gaps',()=>{
  const annual={2025:{days:{'2025-03-09':Array(24).fill(0)}}}
  const rows=night(annual,'2025-03-08')
  assert.equal(rows[0].value,null)
  assert.equal(rows[6].value,0)
  assert.equal(rows[8].value,null)
  assert.equal(rows[8].periods,0)
  assert.equal(rows[9].value,0)
  assert.equal(midnightRank(annual,night(annual,'2025-03-09')[6]),null)
})

test('new dates cross year boundaries and preserve the correct source and tied ranks',()=>{
  const annual={2031:{url:'one',days:{'2031-12-31':Array(24).fill(6)}},
                2032:{url:'two',days:{'2032-01-01':[2],'2032-01-02':[3],'2032-01-03':[2],'2032-01-04':[null]}}}
  const rows=night(annual,'2031-12-31')
  assert.equal(rows[5].value,6)
  assert.equal(rows[5].url,'one')
  assert.equal(rows[6].url,'two')
  assert.equal(rows[6].value,2)
  assert.equal(rows[7].value,null)
  assert.deepEqual(midnightRank(annual,rows[6]),{rank:2,days:3})
})
