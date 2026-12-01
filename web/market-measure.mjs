// The latest observation is selected independently for each series.
export const LATEST = 'latest';
const observed = (point) => Number.isFinite(point?.value);
export const reportingArea = (row) => row.counterparty || row.market;

export function flowAssetRange(value,rate,minimum=.02) {
  if (!value || !Number.isFinite(rate) || Math.abs(rate)<minimum || Math.sign(value)!==Math.sign(rate)) return null;
  const numerator=100*Math.abs(value), rounded=Math.abs(rate);
  return [numerator/rounded,numerator/(rounded+.005),numerator/(rounded-.005)];
}

export function marketObservations(series, day = LATEST) {
  return series.map((row) => ({row, point: day === LATEST ? row.points.findLast(observed)
    : row.points.find((point) => point.observed_on === day && observed(point))}));
}

export function coverage(series, selected) {
  const comparable = series.filter((row) => !row.aggregate && row.points.some(observed));
  return {
    markets: new Set(comparable.map(reportingArea)).size,
    series: comparable.length,
    observations: comparable.reduce((total, row) => total + row.points.filter(observed).length, 0),
    latest: comparable.flatMap((row) => row.points.filter(observed).map((p) => p.observed_on)).sort().at(-1),
    shown: new Set(selected.filter(({row, point}) => !row?.aggregate && observed(point)).map(({row, market}) => row ? reportingArea(row) : market)).size,
  };
}

function fxRate(currency, day, rates) {
  if (currency === 'USD') return {rate:1, day};
  const rows = rates[currency]?.usd_per_unit;
  if (!rows?.length) return null;
  let low=0, high=rows.length;
  while (low<high) {
    const middle=(low+high)>>1;
    if (rows[middle][0]<=day) low=middle+1;
    else high=middle;
  }
  const previous=rows[low-1];
  if (!previous || Date.parse(day)-Date.parse(previous[0])>7*86400000) return null;
  return {day:previous[0],rate:previous[1]};
}

export function convert(value, from, to, day, rates) {
  if (!Number.isFinite(value)) return null;
  if (from===to) return value;
  const a=fxRate(from,day,rates), b=fxRate(to,day,rates);
  return a && b ? value*a.rate/b.rate : null;
}

export function rangeStart(end, range) {
  if (range==='all') return '';
  const day=new Date(`${end}T00:00:00Z`);
  if (range==='1d' || range==='1w') day.setUTCDate(day.getUTCDate()-(range==='1w'?6:0));
  else {
    const date=day.getUTCDate();
    day.setUTCDate(1);
    day.setUTCMonth(day.getUTCMonth()-Number(range));
    const last=new Date(Date.UTC(day.getUTCFullYear(),day.getUTCMonth()+1,0)).getUTCDate();
    day.setUTCDate(Math.min(date,last));
  }
  return day.toISOString().slice(0,10);
}

export function comparisonPoints(series, start, end, metric, currency, rates) {
  let sum=0;
  let continuous=true, previous=null;
  return series.points.filter((p)=>p.observed_on>=start && p.observed_on<=end).map((p)=>{
    let value=metric==='gdp' ? p.gdp_ratio??null : convert(p.value,series.currency,currency,p.observed_on,rates);
    if (metric==='cumulative') {
      if (previous) {
        const prior=new Date(previous+'T00:00:00Z'), next=new Date(p.observed_on+'T00:00:00Z');
        const months=(next.getUTCFullYear()-prior.getUTCFullYear())*12+next.getUTCMonth()-prior.getUTCMonth();
        const monthStep={monthly:1,quarterly:3,annual:12}[series.frequency];
        if (monthStep && months!==monthStep || series.frequency==='weekly' && Date.parse(p.observed_on)-Date.parse(previous)!==7*86400000) continuous=false;
      }
      if (value===null) continuous=false;
      if (continuous) sum+=value;
      value=continuous?sum:null;
      previous=p.observed_on;
    }
    return [p.observed_on,value];
  });
}
