import test from 'node:test';
import assert from 'node:assert/strict';
import {today, ordinal, status, reminder} from './static/dates.js';
for (const [due,lead,expected] of [
  ['2026-12-24',2,'late'], ['2026-12-25',0,'now'],
  ['2026-12-26',0,'later'], ['2026-12-26',2,'soon'],
  ['2026-12-27',2,'soon'], ['2026-12-28',2,'later']]) {
  test(due+' lead '+lead+' => '+expected, () =>
    assert.equal(status({due,lead},'2026-12-25'),expected));
}
test('Leap day',()=>assert.equal(reminder({due:'2028-03-01',lead:1}),'2028-02-29'));
test('New year',()=>assert.equal(reminder({due:'2027-01-01',lead:2}),'2026-12-30'));
test('Local midnight',()=>assert.equal(today(new Date(2026,11,25,0,1)),'2026-12-25'));
test('Spring date',()=>assert.equal(ordinal('2026-03-30')-ordinal('2026-03-29'),1));
test('Autumn date',()=>assert.equal(ordinal('2026-10-26')-ordinal('2026-10-25'),1));
test('Four-year reference interval',()=>{
  let date = new Date(2025,0,1,12);
  for(let i=0;i<1461;i++){
    const current = today(date);
    date.setDate(date.getDate()+1);
    assert.equal(ordinal(today(date))-ordinal(current),1);
  }
});
