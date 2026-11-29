import assert from 'node:assert/strict';
import {test} from 'node:test';

globalThis.matchMedia = () => ({matches:true});
const {amount, aum, aggregation} = await import('../web/etf-overview.mjs');

test('only finite, informative, same-sign single-session rates imply starting AUM', () => {
  assert.equal(aum([-50000,-.25,'ok']),20000000);
  assert.equal(aum([50000,.25,'ok']),20000000);
  assert.equal(aum([50000,-.25,'ok']),null);
  assert.equal(aum([50000,.01,'ok']),null);
  assert.equal(aum([50000,.25,'multi']),null);
  assert.equal(aum([0,0,'ok']),null);
  assert.equal(amount([0,0,'ok']),0);
  assert.equal(amount([null,null,'held']),null);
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
