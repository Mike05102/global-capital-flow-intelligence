const foreignStocks='https://www.jpx.co.jp/equities/products/etfs/issues/01-08.html';
const semiconductor=['346A','米国半導体ETF','U.S. semiconductor ETF','theme',foreignStocks];
const equipment=['8035','東京エレクトロン','Tokyo Electron','stock','https://www.tel.co.jp/ir/stocks/info/'];
const sp500=['2558','S&P 500 ETF','S&P 500 ETF','index',foreignStocks];
const nasdaq=['1545','ナスダック100 ETF（為替ヘッジなし）','Nasdaq-100 ETF (unhedged)','index',foreignStocks];

export const japanLinks={
  SPY:[sp500],IVV:[sp500],VOO:[sp500],QQQ:[nasdaq],QQQM:[nasdaq],
  SOXX:[semiconductor,equipment],SMH:[semiconductor,equipment],
  GLD:[['1540','純金上場信託','Japan Physical Gold ETF','gold','https://www.jpx.co.jp/equities/products/etfs/issues/01-10.html']],
  TLT:[['2621','米国債20年超ETF（為替ヘッジあり）','20+ Year U.S. Treasury ETF (JPY-hedged)','hedged','https://www.jpx.co.jp/equities/products/etfs/issues/01-09.html']],
};
