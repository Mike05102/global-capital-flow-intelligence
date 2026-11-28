export const horizons = [1, 3, 5, 10, 20, 60];
const COST = .001;
const MIN_TRAIN = 32;
const MIN_HOLDOUT = 16;
const DAY = 86400000;

function csv(text) {
  return text.trim().split(/\r?\n/).map((line) => {
    const fields = [];
    let value = '';
    let quoted = false;
    for (let i = 0; i < line.length; i++) {
      const c = line[i];
      if (c === '"') {
        if (quoted && line[i + 1] === '"') {
          value += '"';
          i++;
        } else quoted = !quoted;
      } else if (c === ',' && !quoted) {
        fields.push(value);
        value = '';
      } else value += c;
    }
    if (quoted) throw Error('CSV の引用符が不正です。');
    fields.push(value);
    return fields;
  });
}

const number = (raw) => {
  const value = raw?.trim().replaceAll(',', '');
  if (!value) return null;
  const result = Number(value);
  return Number.isFinite(result) ? result : null;
};

export function parseFund(text) {
  const lines = csv(text.replace(/^\uFEFF/, ''));
  const code = lines[0]?.[0]?.trim();
  const header = lines.findIndex((row) => row[0] === 'Date');
  if (!/^[0-9]{3}[0-9A-Z]$/.test(code) || header < 1) throw Error('公式ヒストリカル CSV の銘柄コードとヘッダーが必要です。');
  const fields = ['ETF Net Asset (Total)', 'Shares Outstanding', 'Net Asset Value (per Share)',
    'ETF Net Asset Value (per Share) (Dividend-included)'];
  const columns = fields.map((field) => lines[header].indexOf(field));
  if (columns.includes(-1)) throw Error('純資産、受益権口数、NAV または分配金込み NAV の列が見つかりません。');
  const byDate = new Map();
  for (const line of lines.slice(header + 1)) {
    const day = line[0]?.trim();
    if (!day) continue;
    if (!/^\d{8}$/.test(day)) throw Error('基準日の形式が不正です。');
    const date = `${day.slice(0, 4)}-${day.slice(4, 6)}-${day.slice(6, 8)}`;
    const stamp = Date.parse(date);
    if (!Number.isFinite(stamp) || new Date(stamp).toISOString().slice(0, 10) !== date || byDate.has(date)) {
      throw Error('不正または重複した基準日があります。');
    }
    const [aum, shares, nav, totalNav] = columns.map((column) => number(line[column]));
    byDate.set(date, { date, stamp, aum, shares, nav, totalNav });
  }
  if (byDate.size < 2) throw Error('比較に必要な日数がありません。');
  const rows = [...byDate.values()].sort((a, b) => a.stamp - b.stamp);
  for (const [index, row] of rows.entries()) {
    const previous = rows[index - 1];
    row.flow = estimate(previous, row);
    row.rate = row.flow == null ? null : row.flow / previous.aum;
    row.acceleration = row.rate == null || previous.rate == null ? null : row.rate - previous.rate;
    row.navReturn = previous?.totalNav > 0 && row.totalNav > 0 ? row.totalNav / previous.totalNav - 1 : null;
  }
  return { code, name: lines[0][1], rows };
}

export function estimate(previous, row) {
  if (!previous || row.stamp - previous.stamp > 7 * DAY) return null;
  const valid = (item) => [item.aum, item.shares, item.nav].every((v) => v > 0)
    && Math.abs(item.shares * item.nav / item.aum - 1) < .02;
  if (!valid(previous) || !valid(row)) return null;
  const units = row.shares / previous.shares;
  const nav = row.nav / previous.nav;
  if (Math.abs(Math.log(units)) > Math.log(1.2) && Math.abs(Math.log(nav)) > Math.log(1.12)
    && Math.abs(Math.log(units * nav)) < .12) return null;
  return (row.shares - previous.shares) * row.nav;
}

const mean = (xs) => xs.reduce((a, b) => a + b, 0) / xs.length;
const quantile = (xs, p) => [...xs].sort((a, b) => a - b)[Math.floor((xs.length - 1) * p)];
const std = (xs) => {
  const average = mean(xs);
  return Math.sqrt(mean(xs.map((x) => (x - average) ** 2)));
};
const pearson = (x, y) => {
  const xm = mean(x);
  const ym = mean(y);
  const denominator = std(x) * std(y);
  return denominator > 0 ? mean(x.map((v, i) => (v - xm) * (y[i] - ym))) / denominator : null;
};

export function sampleRows(rows, horizon) {
  const result = [];
  for (let entry = 23; entry + horizon < rows.length; entry += horizon) {
    // Historical publication timestamps are unavailable. Use a two-session
    // buffer for exploration and always keep results ineligible for trading.
    const feature = entry - 2;
    const last = rows[feature];
    const close = rows[entry];
    const exit = rows[entry + horizon];
    const base = rows[feature - 20];
    const momentum = last.totalNav / base.totalNav - 1;
    const daily = rows.slice(feature - 19, feature + 1).map((row) => row.navReturn);
    const lags = [0, 2, 5].map((lag) => rows[feature - lag].rate);
    if (daily.some((value) => value == null) || lags[0] == null || !(base.totalNav > 0 && last.totalNav > 0
      && close.totalNav > 0 && exit.totalNav > 0)) continue;
    result.push({ start: close.date, end: exit.date, momentum, vol: std(daily), lags, rate: last.rate,
      ret: exit.totalNav / close.totalNav - 1 });
  }
  return result;
}

function evaluate(samples, rule) {
  const chosen = samples.filter((row) => rule.matches(row));
  const n = chosen.length;
  if (!n) return null;
  const adjusted = chosen.map((row) => row.ret * rule.direction - COST);
  const wins = adjusted.filter((value) => value > 0).length;
  const win = wins / n;
  const z = 1.959964;
  const center = (win + z * z / (2 * n)) / (1 + z * z / n);
  const margin = z * Math.sqrt(win * (1 - win) / n + z * z / (4 * n * n)) / (1 + z * z / n);
  return { n, win, up: chosen.filter((row) => row.ret > 0).length / n,
    down: chosen.filter((row) => row.ret < 0).length / n,
    expected: mean(adjusted), ci: [Math.max(0, center - margin), Math.min(1, center + margin)],
    perOpportunity: adjusted.reduce((a, b) => a + b, 0) / samples.length };
}

function best(samples, extended) {
  const found = [];
  const vol = quantile(samples.map((row) => row.vol), .5);
  for (const direction of [1, -1]) {
    for (const tail of [.25, .5, .75]) {
      const mt = quantile(samples.map((row) => row.momentum), tail);
      const allowedFlows = extended ? [-1, 1] : [0];
      for (const flowSide of allowedFlows) {
        const ft = quantile(samples.map((row) => row.rate), flowSide < 0 ? .25 : .75);
        for (const regime of ['all', 'quiet', 'volatile']) {
          const rule = { direction, mt, ft, flowSide, regime, vol,
            matches: (row) => (direction > 0 ? row.momentum >= mt : row.momentum <= mt)
              && (!flowSide || (flowSide > 0 ? row.rate >= ft : row.rate <= ft))
              && (regime === 'all' || (regime === 'quiet' ? row.vol <= vol : row.vol > vol)) };
          const metrics = evaluate(samples, rule);
          if (metrics?.n >= MIN_TRAIN) found.push({ rule, metrics });
        }
      }
    }
  }
  found.sort((a, b) => b.metrics.perOpportunity - a.metrics.perOpportunity);
  return found[0]?.rule;
}

function pairedScore(samples, baseline, combined) {
  const scored = samples.map((row) => {
    const pnl = (rule) => rule.matches(row) ? row.ret * rule.direction - COST : 0;
    return pnl(combined) - pnl(baseline);
  });
  const nonzero = scored.filter((value) => value !== 0);
  const wins = nonzero.filter((value) => value > 0).length;
  const n = nonzero.length;
  if (!n) return { delta: mean(scored), p: null, n };
  // One-sided exact sign test, accumulated from the binomial mode to avoid underflow.
  const mode = Math.floor(n / 2);
  let mass = 1;
  let total = 1;
  let tail = mode >= wins ? 1 : 0;
  for (let k = mode; k < n; k++) {
    mass *= (n - k) / (k + 1);
    total += mass;
    if (k + 1 >= wins) tail += mass;
  }
  mass = 1;
  for (let k = mode; k > 0; k--) {
    mass *= k / (n - k + 1);
    total += mass;
    if (k - 1 >= wins) tail += mass;
  }
  return { delta: mean(scored), p: tail / total, n };
}

export function runFund(rows) {
  const results = horizons.map((horizon) => {
    const samples = sampleRows(rows, horizon);
    const cut = Math.floor(samples.length * .75);
    const held = samples.slice(cut);
    const training = samples.slice(0, cut).filter((row) => row.end < held[0]?.start);
    const correlation = [0, 1, 2].map((index) => {
      const eligible = training.filter((row) => row.lags[index] != null);
      return { n: eligible.length, r: eligible.length > 2 ? pearson(eligible.map((row) => row.lags[index]),
        eligible.map((row) => row.ret)) : null };
    });
    const baseline = best(training, false);
    const combined = best(training, true);
    const baseStats = baseline && evaluate(held, baseline);
    const flowStats = combined && evaluate(held, combined);
    const paired = baseStats?.n >= MIN_HOLDOUT && flowStats?.n >= MIN_HOLDOUT
      ? pairedScore(held, baseline, combined) : null;
    return { horizon, total: samples.length, holdout: held.length, start: held[0]?.start, end: held.at(-1)?.end,
      baseline: baseStats, combined: flowStats, rule: combined, paired, correlation };
  });
  const tests = results.filter((row) => row.paired?.p != null).sort((a, b) => a.paired.p - b.paired.p);
  let adjusted = 0;
  tests.forEach((row, i) => {
    adjusted = Math.max(adjusted, Math.min(1, row.paired.p * (tests.length - i)));
    row.paired.adjusted = adjusted;
  });
  return results;
}
