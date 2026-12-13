import test from 'node:test'
import assert from 'node:assert/strict'
import {compare, coverage, downloadRows, peak} from '../web/bike-share/model.mjs'

const hours = n => [0,n,...Array(22).fill(0)]
const annual = {
  tor:{2032:{days:{'2032-01-01':hours(4),'2032-01-03':hours(8),'2032-02-01':hours(3),'2032-08-03':hours(100)}}},
  ba:{2032:{days:{'2032-07-01':hours(5),'2032-08-01':hours(2)}}}
}
test('seasonal alignment wraps inside the same year and excludes unmatched days from the index',() => {
  const pairs = compare(annual,'2032','all','season')
  assert.equal(pairs[0].ba.month,'Jul')
  assert.equal(pairs[11].ba.month,'Jun')
  assert.equal(pairs[1].tor.possible,29)
  assert.equal(pairs[0].tor.rate,6)
  assert.equal(pairs[0].tor.index,120)
  assert.equal(pairs[7].tor.index,null)
  assert.equal(pairs[7].ba.rate,null)
  assert.equal(peak(pairs[0].tor.hours),1)
  assert.deepEqual(coverage(annual),[{year:'2032',complete:false}])
})
test('use local weekdays and weekend days, preserve missingness in export',() => {
  const all = compare(annual,'2032','all','calendar')
  const weekdays = compare(annual,'2032','weekdays','calendar')
  const weekends = compare(annual,'2032','weekends','calendar')
  assert.equal(weekdays[0].tor.trips,4)
  assert.equal(weekends[0].tor.trips,8)
  assert.equal(weekdays[0].tor.possible+weekends[0].tor.possible,31)
  assert.equal(all[7].tor.index,100)
  const csv = downloadRows(all,'2032','all').split('\r\n')
  assert.equal(csv.length,25)
  assert.equal(csv[2].split(',')[7],'')
  assert.equal(csv[1].split(',')[11],'12')
})
