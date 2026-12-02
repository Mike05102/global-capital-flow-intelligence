import {test} from 'node:test';
import assert from 'node:assert/strict';
import {measure, orderRows, windowFor} from '../web/fund-directory-model.mjs';

const days=['2026-11-20','2026-11-23','2026-11-24','2026-11-25','2026-11-27','2026-11-30'];
const venue={dates:days,latest:days.at(-1),calendar:true};
const fund={flow:[0,[2,-10,-20,null,0,50]],rate:[4,[0,.5]],assets:[],quotes:null};
const prices={values:[0,[97,99,100,98,100,105]]};

test('period totals reject missing sessions while preserving an observed zero',()=>{
  const last=measure(fund,venue,windowFor(venue,'1d'),prices);
  assert.equal(last.total,50);assert.equal(last.rate,.5);
  assert.equal(last.assets.value,10000);
  assert.ok(Math.abs(last.change-5)<1e-12);
  const zero=measure(fund,venue,windowFor(venue,'custom',days[4],days[4]),prices);
  assert.equal(zero.total,0);assert.equal(zero.rate,0);
  const week=measure(fund,venue,windowFor(venue,'5d'),prices);
  assert.equal(week.total,null);assert.equal(week.count,4);
  assert.equal(week.streak,1);assert.equal(week.lowerBound,false);
  const futureEnd=measure(fund,venue,windowFor(venue,'custom',days[5],'2026-12-01'),prices);
  assert.equal(futureEnd.total,null);assert.equal(futureEnd.change,null);
});

test('partial Taiwan calendars do not imply five trading sessions or a stale close return',()=>{
  const partial={dates:['2026-11-24','2026-11-30'],latest:'2026-11-30',calendar:false};
  const row={flow:[0,[80,null]],rate:[],assets:[],quotes:[0,[34,35]]};
  const info=measure(row,partial,windowFor(partial,'1d'));
  assert.equal(info.change,null);
  assert.equal(info.total,null);
  assert.equal(info.flowDay,'2026-11-24');
  assert.equal(info.quote.value,35);
  assert.equal(measure(row,partial,windowFor(partial,'5d')).total,null);
});

test('a newer licensed return index advances the price window only',()=>{
  const market={...venue,latest:'2026-11-27',price_latest:'2026-11-30'};
  const flow=windowFor(market,'1d');
  const latestPrice=windowFor(market,'1d',null,null,market.price_latest);
  const current=measure(fund,market,flow,prices,latestPrice);
  assert.equal(current.total,0);
  assert.equal(current.flowDay,'2026-11-27');
  assert.equal(current.priceDay,'2026-11-30');
  assert.ok(Math.abs(current.change-5)<1e-12);
  const chosen=windowFor(market,'custom','2026-11-30','2026-11-30');
  const chosenPrice=windowFor(market,'custom','2026-11-30','2026-11-30',market.price_latest);
  assert.equal(measure(fund,market,chosen,prices,chosenPrice).total,null);
  assert.equal(measure(fund,market,chosen,prices,chosenPrice).priceDay,'2026-11-30');
});

test('reversals require nonzero flows on adjacent, confirmed sessions',()=>{
  const row={...fund,flow:[4,[-10,50]]};
  const window=windowFor(venue,'1d');
  assert.deepEqual(measure(row,venue,window).reversal,{prior:-10,current:50,priorDay:days[4],day:days[5]});
  for(const prior of [null,0,20]) {
    assert.equal(measure({...row,flow:[4,[prior,50]]},venue,window).reversal,null);
  }
  assert.equal(measure(row,{...venue,calendar:false},window).reversal,null);
});

test('amount sorting keeps currencies separate and puts missing observations last within each currency',()=>{
  const rows=[['A','USD',null],['B','TWD',10000],['C','USD',0],['D','USD',5]].map(([ticker,currency,total])=>({row:{ticker,id:ticker},currency,info:{total}}));
  assert.deepEqual(orderRows(rows,'in',new Intl.Collator()).map(({row})=>row.ticker),['D','C','A','B']);
});
