import test from 'node:test'
import assert from 'node:assert/strict'
import {choices,checkRow,rank,dockMatch,dockReading,pairsCSV} from '../web/journeys/model.mjs'

const year={names:{1:['Station One'],2:['Front St','Ancienne École'],3:['=RISK("x")']},first:'2025-01-01',last:'2025-12-31',morning:[6,10],evening:[16,20]}
const valid=[[4,3,9],[1,5,7],[[2,10,1,5,2,15,1],[3,0,1,4,3,0,2]]]

test('Find a non-default station by alias, accent-free search or ID',()=>{
  assert.equal(choices(year,'ecole ancienne')[0][0],'2')
  assert.equal(choices(year,'#3')[0][0],'3')
  assert.equal(choices(year,'unknown').length,0)
})

test('Rank separate trip directions and preserve the ride start time',()=>{
  assert.deepEqual(checkRow(valid,year,1),valid)
  const inbound=rank(valid,'0','to')
  assert.equal(inbound.rows.length,2)
  assert.equal(inbound.total,5)
  assert.equal(inbound.rows[0].id,3)
  assert.equal(inbound.rows[0].back,0)
  const outbound=rank(valid,'0','from')
  assert.equal(outbound.total,10)
  assert.equal(outbound.rows.length,1)
  assert.equal(outbound.same,4)
  assert.equal(outbound.unknown,1)
  assert.deepEqual(outbound.rows[0].reverse,[2,15,1])
  assert.equal(rank(valid,'1','from').rows[0].id,2)
  assert.equal(rank(valid,'all','from').total,21)
})

test('Reject loops, repeated IDs, unknown IDs and bad counts from an indexed station',()=>{
  for(const [id,n] of [[1,3],[2,-1],[4,3],[2,0.5],[2,'4']]){
    assert.throws(()=>checkRow([valid[0],valid[1],[[id,n,1,0,3,2,1]]],year,1))
  }
  assert.throws(()=>checkRow([valid[0],valid[1],[...valid[2],valid[2][0]]],year,1))
})

test('CSV follows inbound direction, neutralizes spreadsheet formulas and escapes quotes',()=>{
  const csv=pairsCSV(year,1,rank(valid,'0','to'),'to','0')
  assert.match(csv,/"3","'=RISK\(""x""\)","1","Station One","3","0","5"/)
  assert.match(csv,/6 to 10 \(end excluded\)/)
})

test('Match only unambiguous station IDs, names and a recent working dock sample',()=>{
  const key='1'.repeat(32)
  const meta={docks:{stations:{1:[key,'Station One'],2:[key,'Front St'],3:[key,'Other']}}}
  assert.equal(dockMatch(meta,year,1),key)
  assert.equal(dockMatch(meta,year,2),null)
  assert.equal(dockMatch(meta,year,3),null)
  const stamp='2026-01-01T01:15:00Z'
  const now=Date.parse(stamp)
  const row=[key,3,0,stamp,true,true]
  const data={schema:'coolcode.dockdiary.v1',network:{id:'bixi-toronto'},stations:{[key]:{name:'Station One'}},captures:[{capturedAt:stamp,rows:[row]}]}
  const read=(at=now)=>dockReading(data,key,'Station One',at)
  assert.deepEqual(read(),{docks:0,stamp})
  assert.equal(read(now+7200001),null)
  assert.equal(read(now-1000),null)
  assert.equal(dockReading(data,key,'Other',now),null)
  row[5]=false
  assert.equal(read(),null)
  row[5]=true
  row[2]=null
  assert.equal(read(),null)
  row[2]=4
  data.captures[0].rows.push(row)
  assert.equal(read(),null)
})
