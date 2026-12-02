import {flowAssetRange, rangeStart} from './market-measure.mjs';

const finite = Number.isFinite;
export const at = (series, index) => series?.[1]?.[index-series[0]] ?? null;

export function windowFor(venue, period, from, to, latest=venue.latest) {
  const dates=venue.dates;
  const end=period==='custom'?to:latest;
  const right=dates.findLastIndex((day)=>day<=end);
  let left=right, covered=right>=0;
  if (period==='5d') {
    left=right-4;
    covered=left>=0&&venue.calendar;
  } else if (period!=='1d') {
    const start=period==='custom'?from:period==='ytd'?end.slice(0,4)+'-01-01':rangeStart(end,period);
    left=dates.findIndex((day)=>day>=start);
    covered=left>=0&&right>=left&&dates[0]<=start&&end<=latest&&(venue.calendar||start===end&&dates[right]===end);
  }
  return {left:Math.max(0,left),right,covered};
}

export function seriesWindow(series, left, right) {
  return Array.from({length:Math.max(0,right-left+1)},(_,i)=>at(series,left+i));
}

export function lastPoint(series, last) {
  if (!series?.length) return null;
  const [first,values]=series;
  for (let i=Math.min(last-first,values.length-1);i>=0;i--) if (finite(values[i])) return {index:first+i,value:values[i]};
  return null;
}

function netAssets(row, venue, right) {
  const day=venue.dates[right];
  const reported=row.assets.findLast(([observed,,,published])=>observed<=day&&(!published||published.slice(0,10)<=day));
  const reportedNote=reported?{day:reported[0],value:reported[1],source:reported[2],kind:row.derived_assets?'units':'reported'}:null;
  if (!venue.calendar||!row.rate.length) return reportedNote;
  const [first,rates]=row.rate;
  for (let i=Math.min(right,first+rates.length-1);i>=first;i--) {
    const range=flowAssetRange(at(row.flow,i),at(row.rate,i));
    if (range) {
      const estimate={day:venue.dates[i],value:range[0],kind:'inferred',range:range.slice(1)};
      return reportedNote&&reportedNote.day>=estimate.day?reportedNote:estimate;
    }
  }
  return reportedNote;
}

function priorWeekday(day) {
  const value=new Date(day+'T00:00:00Z');
  do {value.setUTCDate(value.getUTCDate()-1);} while (value.getUTCDay()===0||value.getUTCDay()===6);
  return value.toISOString().slice(0,10);
}

export function measure(row, venue, window, index, priceWindow=window) {
  const {left,right,covered}=window;
  const timeline=venue.dates;
  const last=lastPoint(row.flow,right);
  const flow=seriesWindow(row.flow,left,right);
  const count=flow.filter(finite).length;
  const total=covered&&flow.length&&count===flow.length?flow.reduce((a,b)=>a+b,0):null;
  const current=at(row.flow,right);
  const prior=at(row.flow,right-1);
  const reversal=covered&&venue.calendar&&finite(current)&&finite(prior)&&current*prior<0
    ? {prior,current,day:timeline[right],priorDay:timeline[right-1]} : null;
  const opening=flowAssetRange(at(row.flow,left),at(row.rate,left))?.[0] ??
    row.assets.find(([day,,,published])=>day===timeline[left-1]&&(!published||published.slice(0,10)<=timeline[left]))?.[1];
  const rate=total===null?null:left===right&&finite(at(row.rate,right))?at(row.rate,right):opening?100*total/opening:null;
  const previous=venue.calendar?seriesWindow(row.flow,Math.max(0,right-20),right-1).filter(finite).map(Math.abs).sort((a,b)=>a-b):[];
  const center=Math.floor(previous.length/2);
  const typical=previous.length>=10?(previous[center]+previous[Math.floor((previous.length-1)/2)])/2:null;
  let streak=null,lowerBound=false;
  if (finite(current)&&(venue.calendar||!current)) {
    streak=0;
    if (current) {
      const sign=Math.sign(current);
      let i=right;
      while (i>=0&&Math.sign(at(row.flow,i))===sign) {streak+=sign;i--;}
      lowerBound=i<0||at(row.flow,i)===null;
    }
  }
  const prices=row.quotes||index?.values;
  const {left:priceLeft,right:priceRight,covered:priceCovered}=priceWindow;
  const leftPrice=at(prices,priceLeft-1),rightPrice=at(prices,priceRight);
  const quotePair=venue.calendar||priceRight===priceLeft&&priceRight>=1&&priorWeekday(timeline[priceRight])===timeline[priceRight-1];
  const change=(quotePair&&priceCovered&&leftPrice>0&&rightPrice>0) ? 100*(rightPrice/leftPrice-1) : null;
  const quote=lastPoint(row.quotes,priceRight);
  const latestPrice=lastPoint(prices,priceRight);
  const nav=row.nav&&row.nav[0]<=timeline[right]?row.nav:null;
  return {total,rate,count,streak,lowerBound,reversal,anomaly:finite(current)&&typical?Math.abs(current)/typical:null,
          assets:netAssets(row,venue,right),flowDay:last?timeline[last.index]:null,flowValue:last?.value??null,change,
          quote:quote?{day:timeline[quote.index],value:quote.value}:null,nav,index,prices,window,priceWindow,
          priceDay:latestPrice?timeline[latestPrice.index]:null};
}

const sortable={volume:(m)=>m.total===null?null:Math.abs(m.total),in:(m)=>m.total,out:(m)=>m.total===null?null:-m.total,
                rate:(m)=>m.rate,return:(m)=>m.change,aum:(m)=>m.assets?.value??null,anomaly:(m)=>m.anomaly};
export function orderRows(rows, sort, collator) {
  return rows.sort((a,b)=>{
    const sameUnit=['volume','in','out','aum'].includes(sort)&&a.currency!==b.currency;
    if (sameUnit) return Number(b.currency==='USD')-Number(a.currency==='USD')||a.currency.localeCompare(b.currency);
    if (sort==='ticker') return collator.compare(a.row.ticker,b.row.ticker)||a.row.id.localeCompare(b.row.id);
    const av=sortable[sort](a.info),bv=sortable[sort](b.info);
    if (av===null||bv===null) return Number(av===null)-Number(bv===null)||collator.compare(a.row.ticker,b.row.ticker);
    return bv-av||collator.compare(a.row.ticker,b.row.ticker);
  });
}
