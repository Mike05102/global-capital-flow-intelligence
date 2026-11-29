import assert from 'node:assert/strict';
import {test} from 'node:test';

globalThis.matchMedia = () => ({matches:true});
const {amount, aum, aumRange, aggregation, flowAt, windowMetrics} = await import('../web/etf-overview.mjs');

test('only finite, informative, same-sign single-session rates imply starting AUM', () => {
  assert.equal(aum([-50000,-.25,'ok']),20000000);
  assert.equal(aum([50000,.25,'ok']),20000000);
  assert.equal(aum([50000,-.25,'ok']),null);
  assert.equal(aum([50000,.01,'ok']),null);
  assert.deepEqual(aumRange([60000,.02,'ok']),[300000000,240000000,400000000]);
  assert.equal(aum([50000,.25,'multi']),null);
  assert.equal(aum([0,0,'ok']),null);
  assert.equal(amount([0,0,'ok']),0);
  assert.equal(amount([null,null,'held']),null);
});

test('calendar windows require complete session coverage and keep true zeros', () => {
  const dates=['2026-11-17','2026-11-20','2026-11-23','2026-11-24','2026-11-25'];
  let values=windowMetrics(dates,[8,1,null,3,5]);
  assert.equal(values.change,2);
  assert.equal(values.streak,2);
  assert.equal(values.ratios[7],null);
  values=windowMetrics(dates,[8,1,0,3,5]);
  assert.equal(values.ratios[7],9);
  assert.equal(values.ratios[28],null);
});

test('a single-day profile extends the archive only where the fund has no edition row', () => {
  assert.equal(flowAt(undefined,17),17);
  assert.equal(flowAt(undefined,undefined),null);
  assert.equal(flowAt([0,0,'ok'],17),0);
  assert.equal(flowAt([null,null,'held'],17),null);
  assert.equal(flowAt([null,null,'multi'],17),null);
});

test('gross in and gross out are preserved alongside net flow in one classification', () => {
  const entries = [
    {row:[110],metadata:{asset_ja:'株式'}},
    {row:[-85],metadata:{asset_ja:'株式'}},
    {row:[-20],metadata:{}},
  ];
  assert.deepEqual(aggregation(entries,'asset_ja'),[
    {name:'株式',in:110,out:-85,net:25,count:2},
    {name:'分類未確認',in:0,out:-20,net:-20,count:1},
  ]);
});
