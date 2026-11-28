import assert from 'node:assert/strict';
import test from 'node:test';
import { estimate, parseFund, runFund, sampleRows } from '../web/etf-analysis.mjs';

const header = 'Date,ETF Net Asset (Total),Shares Outstanding,Net Asset Value (per Share),ETF Net Asset Value (per Share) (Dividend-included)';
const wrap = (rows) => ['1306,"Test, Fund"', header, ...rows].join('\n');

test('parses official columns, zero creations, missing shares and mechanical splits', () => {
  const fund = parseFund(wrap(['20250106,1000,100,10,10', '20250107,1100,110,10,10',
    '20250108,1210,110,11,11', '20250109,1210,220,5.5,5.5', '20250110,1210,,5.5,5.5']));
  assert.equal(fund.name, 'Test, Fund');
  assert.equal(fund.rows[1].flow, 100);
  assert.equal(fund.rows[1].rate, .1);
  assert.equal(fund.rows[2].flow, 0);
  assert.equal(fund.rows[2].acceleration, -.1);
  assert.equal(fund.rows[3].flow, null);
  assert.equal(fund.rows[4].flow, null);
});

test('rejects duplicate dates and does not infer a missing flow', () => {
  assert.throws(() => parseFund(wrap(['20250106,1000,100,10,10', '20250106,1100,110,10,10'])));
  const prev = { nav: 10, shares: 100, aum: 1000, stamp: 0 };
  assert.equal(estimate(prev, { ...prev, nav: 11, stamp: 86400000 }), null);
  assert.equal(estimate(prev, { ...prev, stamp: 8 * 86400000 }), null);
});

test('uses non-overlapping labels and future changes cannot alter selected rules', () => {
  const start = Date.UTC(2020, 0, 1);
  let units = 10000;
  const rows = Array.from({ length: 1800 }, (_, i) => {
    const day = new Date(start + i * 86400000).toISOString().slice(0, 10).replaceAll('-', '');
    const nav = 100 * Math.exp(.0003 * i + .05 * Math.sin(i / 9));
    units += Math.round(60 * Math.sin(i / 5));
    return `${day},${units * nav},${units},${nav},${nav}`;
  });
  const fund = parseFund(wrap(rows));
  const samples = sampleRows(fund.rows, 5);
  assert.ok(samples.every((row, i) => !i || samples[i - 1].end <= row.start));
  const original = runFund(fund.rows)[0];
  assert.ok(original.rule);
  const changed = fund.rows.map((row, i) => i > 1500 ? { ...row, rate: .01 } : row);
  const rerun = runFund(changed)[0];
  for (const field of ['mt', 'ft', 'regime', 'direction', 'flowSide']) {
    assert.equal(original.rule[field], rerun.rule[field]);
  }
});
