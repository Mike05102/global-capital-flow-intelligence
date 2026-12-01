import {test} from 'node:test';
import assert from 'node:assert/strict';
import {marketObservations, coverage, rangeStart, convert, comparisonPoints} from '../web/market-measure.mjs';

const monthly = (market, points, extra={}) => ({market, frequency:'monthly', currency:'EUR', ...extra,
  points:points.map(([observed_on,value])=>({observed_on,value}))});

test('latest covers every market including zero; common period is exact', () => {
  const rows = [monthly('DE',[['2026-09-30',0],['2026-10-31',null]]),
    monthly('BR',[['2026-09-30',10],['2026-10-31',20]]),monthly('U2',[['2026-10-31',42]],{aggregate:true})];
  assert.deepEqual(marketObservations(rows).map(({point})=>point.value),[0,20,42]);
  assert.deepEqual(coverage(rows,marketObservations(rows)),{markets:2,series:2,observations:3,latest:'2026-10-31',shown:2});
  assert.deepEqual(marketObservations(rows,'2026-10-31').map(({point})=>point?.value),[undefined,20,42]);
});

test('FX uses only eligible rates on or before the observation', () => {
  const rates={EUR:{usd_per_unit:[['2026-09-30',1.25],['2026-10-02',1.5]]},JPY:{usd_per_unit:[['2026-10-01',.01]]}};
  assert.equal(convert(40,'EUR','JPY','2026-10-01',rates),5000);
  assert.equal(convert(40,'EUR','JPY','2026-09-30',rates),null);
  assert.equal(convert(40,'EUR','USD','2026-10-10',rates),null);
  assert.equal(convert(null,'EUR','EUR','2026-10-01',rates),null);
});

test('periods respect month ends and cumulative flow stops on missing intervals', () => {
  const row=monthly('DE',[['2026-01-31',9],['2026-02-28',-2],['2026-04-30',11]]);
  assert.equal(rangeStart('2026-03-31','1'),'2026-02-28');
  assert.equal(rangeStart('2026-03-31','1w'),'2026-03-25');
  assert.deepEqual(comparisonPoints(row,'2026-01-01','2026-06-30','cumulative','EUR',{}),[
    ['2026-01-31',9],['2026-02-28',7],['2026-04-30',null],
  ]);
});
