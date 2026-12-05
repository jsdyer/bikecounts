import test from 'node:test';
import assert from 'node:assert/strict';
import {search, options} from '../web/model.mjs';
const data={series:[['Montréal','East','123'],['Montréal','West','456']],rows:[[0,'2025-07',200,10,31],[0,'2024-07',0,5,31],[1,'2025-07',50,15,31]]};
test('observed-day averages compare matching station and calendar month across survey years',()=>{
  assert.deepEqual(options(data),['2025','2024']);
  const report=search(data,'montreal 123','2025');
  assert.equal(report.cells.length,1);
  assert.equal(report.cells[0][5],'20.0');
  assert.match(report.summary,/averaged 0.0/);
  assert.equal(search(data,'987','').cells.length,0);
});
import {locations, channels} from '../web/model.mjs';
test('names and directions identify exact series, even with duplicate channel labels',()=>{
  const extended={series:[...data.series,['Montréal','East','789'],['Montréal Est','Total','999']],
    rows:[...data.rows,[2,'2025-07',20,1,31],[3,'2025-07',5,1,31]]};
  assert.deepEqual(locations(extended,'montreal'),['Montréal','Montréal Est']);
  assert.equal(search(extended,'','','Montréal').cells.length,4);
  const choices=channels(extended,'Montréal');
  assert.equal(choices.length,3);
  const key=choices.find(([,label])=>label.includes('789'))[0];
  assert.equal(search(extended,'','','Montréal',key).cells[0][3],'20');
  assert.equal(search(extended,'','','Removed location').cells.length,0);
});
