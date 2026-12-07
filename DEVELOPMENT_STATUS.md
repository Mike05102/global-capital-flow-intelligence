# GCFI 開発状況

全体判定は **未完成 / NO TRADE**。下表の状態は個々の要件を対象とする。「一部」は実装があっても受入条件を満たす証拠が不足している状態。「未着手」は有効な実装や実データがない状態。「適合」は現在の絶対条件の運用適合で、将来の変更ごとに再確認する。「完了」は受入テスト合格と現行本番の証拠がそろった場合に限る。

両公開先で照合したデータ版は [cc00a51](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46532088720)。従来の44件に世界市場・日英公開の12件を追加し、全56件を管理する。全体の内訳は完了2件、絶対条件への適合2件、一部52件。

## 変更時の運用

コード、データ、画面、テスト、ワークフローを変更する各コミットで、この台帳の該当IDと実装・テスト・未解決欄を更新する。仕様または合格条件を変える場合は対応する台帳も更新する。公開前に合格や本番稼働を記録せず、公開確認後にコミットと実行ログを追記する。

| ID | 状態 | 実装対象ファイル | データソース | 実データ取得結果 | 検証結果 | 本番稼働 | 未解決課題 | 完了判定の根拠 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| G01-01 | 一部 | `gcfi/open_etf.py`、`gcfi/etf_metrics.py` | ETFIQ・財務省・TIC | 3,152銘柄中3,128銘柄は分類対応 | 分類・本番確認済み | 米国上場ETFと公的集計を配信 | 世界全市場、全銘柄の指数・倍率、300区分の実証 | [AT-G01-01](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G01-02 | 一部 | `gcfi/open_etf.py`、`web/etf-analysis.mjs` | ETFIQ・NEXT FUNDS | 2,771銘柄の日次推定、東証12銘柄のCSV試験 | 米国自動取得と東証読込を確認 | 米国自動・東証端末内 | 東証の許諾済み自動取得、米国以外のファンド、価格 | [AT-G01-02](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G01-03 | 一部 | `gcfi/market_inputs.py`、`gcfi/fundamentals.py`、`gcfi/taiwan.py` | SEC XBRL Company Facts・利用条件を確認した市場データ登録口 | 米国6社11系列の四半期業績を実取得。GitHub ActionsのSEC 403に備え取得日時を維持した30日間の公式保存値を用意。株価の適格データ0件 | SEC提出日・銘柄・会計科目、403と保存値の期限、時点・約定種別を試験 台湾取引所の日次価格・出来高・売買代金、TPEx機関別の売買差、CBCのUSD/TWDを追加。海外株式の約定検証とは別系統。 | 6社11系列の保存値を本番配信。自動取得はActionsで403 | 再配布可能な株式価格・出来高・売買代金、時価総額、全銘柄の業績・修正履歴、空売り | [AT-G01-03](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G01-04 | 一部 | `gcfi/data.py` | 米財務省 TIC・FRB H.15・財務省 | 国債・機関債・社債等の月次、米国債2・10・30年 | 実データ試験済み | 一部公開 | 満期・格付別の純流入、世界市場 | [AT-G01-04](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G01-05 | 一部 | `gcfi/pink_sheet.py`、`gcfi/eia.py`、`gcfi/data.py`、`gcfi/open_etf.py` | 世銀 Pink Sheet・EIA・CFTC・ETFIQ | 世界銀行7系列8か月（2026年3〜10月）を公式月報と照合。EIA現物・先物建玉・暗号資産ETFも収録 | 対象月・公表号・USD単位・欠測を試験 | 世界銀行と既存商品系列を本番公開 | 暗号資産現物、日中市場値、その他の貴金属・農産物 | [AT-G01-05](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G01-06 | 一部 | `gcfi/mmf.py`、`gcfi/liquidity.py` | SEC N-MFP・FRB H.6・NY Fed・ICI | SEC 10分類、H.6個人残高、NY Fed落札額 | SEC 403の保存値、別指標の取得を確認 | 米国集計公開 | 個別MMFの自動収集、SEC最新値、ICIは原典参照 | [AT-G01-06](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G01-07 | 一部 | `gcfi/sec_filings.py`、`gcfi/data.py`、`data/public-13f-reports.json` | SEC EDGAR Form 13F・CFTC | Bridgewater、Renaissance、Berkshireの公式表紙6件 | CIK・対象四半期・単位を検査 | 13F表紙6件・先物建玉を本番確認。SECの直接取得は403 | 組入明細・制度範囲外のポジションおよび実際の約定 | [AT-G01-07](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G01-08 | 一部 | `gcfi/data.py`、`web/open-etf.mjs` | 日本財務省・CFTC・JPX | 財務省週次・先物建玉を継続。JPXの公式週次Excelを確認 | JPX公式利用条件と公開ページを照合 | JPX原典リンクのみ | JPXの商用二次利用には許可が必要。公開転載の許諾未確認 | [AT-G01-08](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G01-09 | 一部 | `gcfi/credit.py`、`gcfi/data.py`、`gcfi/liquidity.py` | 米連邦準備制度理事会・FRED・NY Fed | GZとEBPは各646か月（1973年1月〜2026年10月）。既存の為替・金利・レポを維持 | パーセントポイント・月末日・負値の検証 | GZ・EBPの取得と本番公開を照合 | VIXと格付別スプレッドの再配布可能なデータ、初回公表時間 | [AT-G01-09](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G02-01 | 一部 | `gcfi/data.py`、`gcfi/prospective.py`、`gcfi/open_etf.py`、`.github/workflows/update.yml` | ETFIQ・EDGAR・EIA・既存公的機関 | EDGARのシリーズ照合とEIAの定期取得を実装 | 本番2回の取得・HTTP 304・再登録防止。429時の再利用を隔離試験 | EIA・ETFの日次更新と定期公開を確認。EDGARは保存値 | 新規取引日が公表時に反映されることと、各許諾済みソースの個別障害からの復旧を継続確認 | [AT-G02-01](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G02-02 | 一部 | `gcfi/data.py`、`gcfi/open_etf.py`、`gcfi/eia.py` | 公的統計・ETFIQ・EIA | EIA約10年。44主要ETFの初回版を最大2,600観測日保持するアーカイブ | 初回版の保持とタイムスタンプを試験 | 初回版16日分とEIA約10年を本番確認 | 既存の株価および初回公表時刻付きETF履歴・廃止銘柄 | [AT-G02-02](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G02-03 | 一部 | `gcfi/data.py`、`gcfi/open_etf.py`、`gcfi/prospective.py` | 財務省・ETFIQ・SEC・EIA | 対象日2026-11-25、前向き初回観測2026-11-29T01:50:37Z。初回版37銘柄 | 前向き観測の全変更版を保持し、指定時点の旧版と改定版を再現する試験 | 最新エンドポイントのみ前向き台帳へ登録 | 過去に遡ったベンダー初回公表時刻、他ソースの同等の改定保存と実データによる改定検証 | [AT-G02-03](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G02-04 | 一部 | `gcfi/data.py`、`gcfi/build.py`、`gcfi/open_etf.py` | 各公的機関・ETFIQ | 出典付き観測・欠測・ETF推定 | 単位・観測・欠測を検証 | 鮮度・出典表示あり | 項目の横断統一と全ソースの遅延自動判定 | [AT-G02-04](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G02-05 | 一部 | `gcfi/open_etf.py`、`gcfi/etf_holdings.py`、`web/etf-ui.mjs`、`gcfi/patterns.py` | ETFIQ・SEC・NEXT FUNDS・ICI | 計算値のみ公開、東証CSVは端末内、ICIはリンク | 混合ライセンスの許可欄を検証 ETFIQ計算の総収益指数を帰属表示付きで利用し、市場ベンダーの価格・分配金を除外する試験を追加。 | 主要出典の引用表示 | 全ソースの条件変更自動監視 | [AT-G02-05](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G03-01 | 一部 | `gcfi/analysis.py`、`gcfi/etf_metrics.py` | 財務省・ETFIQ・SEC | 財務省の週窓、ETFの60日窓18銘柄 | 欠測窓を除外するテスト | 一部公開 | 全市場・全周期、多日率の分母カバレッジ | [AT-G03-01](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G03-02 | 一部 | `gcfi/analysis.py`、`gcfi/etf_metrics.py`、`web/etf-analysis.mjs` | 財務省・ETFIQ・NEXT FUNDS | ETF率、率の差、連続符号、Z、端末内NAV乖離 | 欠測・計算試験済み | 一部公開 | 価格・出来高乖離、分母の横断検証 | [AT-G03-02](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G03-03 | 一部 | `gcfi/mmf.py`、`gcfi/etf_metrics.py`、`web/open-etf.mjs`、`gcfi/reports.py` | SEC・財務省・ETFIQ | MMF比例配分、指数内反対符号、業種等集計 | 配分上限と指数除外を検証 日次・週次の地域／部門／サブセクター／戦略を集計し、ファンド間の直接移動の有無と区別する。 | 推定・同時発生と明示 | 裏付けある直接移動の収集、複数資産間の仮説拡張 | [AT-G03-03](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G03-04 | 一部 | `gcfi/open_etf.py`、`gcfi/etf_metrics.py`、`gcfi/data.py` | ETFIQ・CFTC | 倍率・往復取引・市場主体別建玉の一部 | 分類・除外を検証 | 一部公開 | 明示的なペア比較、税務・現物・大口分類と重複排除 | [AT-G03-04](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G04-01 | 一部 | `gcfi/etf_holdings.py`、`gcfi/sec_filings.py`、`data/public-nport-equity.json` | SEC EDGAR N-PORT・SECシリーズ対応表・ETFIQの提出番号 | 半導体・銀行・金融・医療・防衛・素材・エネルギー・日本株の実資料を検証。ローカル保存は11ETFの12明細 | 公式アクセッション・シリーズ・受理UTCを照合。403・429時は新規リクエストを停止 | SEC 403時に11 ETFの検証済み明細12件を本番配信 | 全産業・全ETFの探索、選定範囲外のファンド、取得障害の定期復旧 | [AT-G04-01](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G04-02 | 一部 | `gcfi/etf_holdings.py`、`gcfi/market_inputs.py`、`web/open-etf.mjs` | ETFIQ・SEC | 日本株明細の168行で有効な証券識別子を確認 | CUSIP/ISINの照合、推定寄与と符号・配分総額を検算 | 11月25日に9 ETFの推定フローを615証券へ配分。うちJP ISIN 168件 | 全産業・全ファンド、実際の取引と価格影響 | [AT-G04-02](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G04-03 | 一部 | `gcfi/market_inputs.py`、`web/open-etf.mjs`、`gcfi/market_reference.py` | 価格・売買代金の許諾済み登録口 | 適格実データ0件。集中度はSECとETFIQ実データ | 直前20営業日の売買代金比と欠測伝播、時価総額・価格変化の入出力を検査 台湾銘柄では現物売買代金と同日観測の主体別差額を照合。米国ETFに紐づく個別株の過去時点での価格反応は引き続き欠測。 | 欠測を表示するビルド | 取引所価格・売買代金・時価総額の再配布許諾とデータ取得。価格反応の独立検証 | [AT-G04-03](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G05-01 | 一部 | `gcfi/analysis.py`、`gcfi/backtest.py`、`gcfi/market_reference.py` | FRED・ETFIQ・適格市場入力 | 既存のFRED探索のみ。約定価格を使うETF本番検定0件 | 独立区間のPearson・Spearmanを1・3・5・10・20・60営業日別に試験 台湾の同日・先行相関を時点条件と最小サンプルで制限。 | ETF検定はNO TRADE | 実データ、ラグと複数対象の相関マトリックス | [AT-G05-01](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G05-02 | 一部 | `gcfi/analysis.py`、`gcfi/backtest.py` | FRED・ETFIQ・適格市場入力 | ETF本番の独立評価0件 | Ridge・決定木・RF・GB・平均アンサンブル・条件探索を同一枠で比較 | ETF検定はNO TRADE | 本番実データと複数レジーム・異常スコアの検証 | [AT-G05-02](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G05-03 | 一部 | `gcfi/backtest.py`、`web/etf-analysis.mjs`、`gcfi/patterns.py` | ETFIQ・NEXT FUNDS・適格市場入力 | 既存の東証端末内の探索のみ。ETF約定の実データ条件合格0件 | 学習期間だけで単独条件と2条件の組合せを探索 5現象の固定研究ルールを実装。時系列の末尾40％・非重複の参考成績を厳密な売買検証と別に掲載。 | ETF検定はNO TRADE | ショート・買い戻し・反発の現象別検定。マクロ、建玉、業績の時点適格入力 | [AT-G05-03](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G06-01 | 一部 | `gcfi/backtest.py`、`gcfi/open_etf.py`、`gcfi/prospective.py` | ETFIQ・適格市場入力 | 44主要ETFの初回版収録を拡張。実データ独立検証は0件 | 全6期間の非重複テスト区間、訓練側ラベルの利用可能時刻、時系列ウォークフォワードを試験。別系統の前向き検証で予測の事前固定・期限・実績確定を検査 | 過去検証と前向き観測を別に公開。適格市場データ0件、NO TRADE | 適格データと独立期間での実績 | [AT-G06-01](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G06-02 | 一部 | `gcfi/backtest.py`、`gcfi/forecast_gate.py`、`gcfi/market_inputs.py`、`gcfi/prospective.py` | ETFIQ・承認済みの約定入力用登録口 | ETF初回公表時刻確定0日、適格な約定価格登録0件 | 初回値と初回公表後のみの利用、始値オークション、執行可能FXのbid/ask、費用を試験。別系統の前向き検証で予測の事前固定・期限・実績確定を検査 | 過去検証と前向き観測を別に公開。適格市場データ0件、NO TRADE | 公開可能な市場データと時点記録、銘柄入替・上場廃止・配当/分割、長期の実測基盤 | [AT-G06-02](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G06-03 | 一部 | `gcfi/backtest.py`、`web/open-etf.mjs`、`gcfi/prospective.py` | ETFIQ・承認済みの約定入力用登録口 | 適格な実データの検定0件 | Wilson 95%、PF、ドローダウン、シャープ、ベンチマーク差を算出する試験。別系統の前向き検証で予測の事前固定・期限・実績確定を検査 | 過去検証と前向き観測を別に公開。適格市場データ0件、NO TRADE | 実データ、長期期間の成績と将来価格分布 | [AT-G06-03](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G06-04 | 一部 | `gcfi/backtest.py`、`web/open-etf.mjs`、`gcfi/prospective.py`、`gcfi/patterns.py` | ETFIQ・承認済みの約定入力用登録口 | 約定ベースの統計合格0件 | 価格のみ、価格＋出来高、フロー追加を同じ機会で比較。両方の比較で増分を要求し、全登録銘柄と期間にHolm補正。別系統の前向き検証で予測の事前固定・期限・実績確定を検査 参考研究をNO TRADEの判定に混入させない。 | 過去検証と前向き観測を別に公開。適格市場データ0件、NO TRADE | 実データ、時系列依存を含む追加検証と固定バージョンの独立検証 | [AT-G06-04](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G07-01 | 一部 | `web/open-etf.mjs`、`web/index.html` | JPX・NEXT FUNDS | 東証候補4銘柄と参照指数対応例 | 上場一覧を照合 | 一部公開 | 日本株・外国株全体、国内暗号資産・テーマ網羅 | [AT-G07-01](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G07-02 | 一部 | `gcfi/brokers.py`、`web/open-etf.mjs`、`gcfi/taiwan.py` | マネックス証券・楽天証券 | マネックス706件（資料日11月27日）、楽天15件（無料対象）のローカル取得 | 正確なコード・取得障害の単体試験合格 TSMの米国ADR取扱を台湾現物と区別し、2社の公開一覧を照合。 | 楽天の現物対象10銘柄を公開確認。マネックスは Actions の403時に監視集合と一致する保存済み4銘柄を公開確認 | マネックスの自動更新、日本株・個別外国株・全ETF・注文可否、継続運用 | [AT-G07-02](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G07-03 | 一部 | `web/index.html`、`web/open-etf.mjs` | JPX・ETFIQ | 監視対象、流入、ETF詳細 | 本番表示確認 | 監視のみ公開 | 検定合格候補と評価項目の検証 | [AT-G07-03](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G08-01 | 一部 | `web/index.html`、`web/style.css`、`tests/browser_check.py` | 公開サイト | iPhone 13相当の縦横試験 | ブラウザ試験済み | 既存UI公開 | 参考画像との照合、実機、用語の全画面対応 | [AT-G08-01](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G08-02 | 一部 | `web/open-etf.mjs`、`web/app.js`、`web/briefing.mjs` | ETFIQ・財務省・SEC | サブセクターと個別株の推定配分を再生に追加 | 最新の実データの日付別の集計をブラウザで確認対象 ファンドと分類を流出側・流入側に分けたサンキーを追加。線幅と粒子速度は表示範囲の金額に対応。 | iPhone 13相当の縦横・個別株モード・再生を検証 | 検証済み直接経路、全世界・全ファンド、全モードのサンキー | [AT-G08-02](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G08-03 | 一部 | `web/app.js`、`web/open-etf.mjs`、`web/etf-ui.mjs`、`web/briefing.mjs` | 財務省・ETFIQ・FRED・NEXT FUNDS | 週次ヒートマップ、ETF率、相関・散布 | 表示・操作確認 地域・業種・サブセクター・戦略の集計ヒートマップを追加。 | 一部公開 | 市場価格との同期、全指標・全対象の横断表示 | [AT-G08-03](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G08-04 | 一部 | `web/index.html`、`web/open-etf.mjs`、`web/briefing.mjs` | ETFIQ・SEC・EIA | 銘柄別のETF寄与、集中度、13F、ETF独立検証の欠測を表示 | iPhone相当の操作と日付ファイル取得を検査対象。前向き観測時刻と結果0件の画面を検査 ルール・リターン・失敗例と同日のレポート配信を統合。 | 前向き時刻・件数と出典の表示をWebKit縦横検証 | 実データによる予測結果・将来価格分布・リスクオン/オフ | [AT-G08-04](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G09-01 | 一部 | `.github/workflows/update.yml`、`gcfi/cloudflare.py`、`gcfi/data.py`、`gcfi/sec_filings.py`、`gcfi/eia.py` | GitHub Free・Cloudflare Pages Free・各配信元 | 情報源の公表時間帯を照合。SEC・EIAは別TTL、HTTP条件付き更新 | キャッシュと成果物の上限を検査。公開された2サイトを照合 | GitHub Pagesの公開後にフックを実行し、Cloudflare Pagesで同一データ版を確認 | 新周期全枠の連続実績、分単位データ源、恒常的な遅延通知 | [AT-G09-01](ACCEPTANCE_TESTS.md) の条件と基準版ログ。[2サイトの自動更新実行](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46416506535)。 |
| G09-02 | 一部 | `web/open-etf.mjs`、`web/etf-ui.mjs`、`.github/workflows/update.yml`、`gcfi/reports.py` | ETFIQ・NEXT FUNDS | 米国ETF自動表示、東証CSV選択 | 縦横・公開試験 既存の自動更新に日本語日次・週間Markdown、X共有用PNGを統合。 | 米国自動公開 | 東証と他全市場、異常時の復旧自動化 | [AT-G09-02](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G10-01 | 一部 | `tests/test_prospective.py`、`tests/test_integrated.py`、`gcfi/verify.py`、`gcfi/live_check.py`、`tests/test_briefing.py`、`tests/test_cloudflare.py`、`tests/test_monetization.py` | 実データ・試験用入力 | EIA・EDGARと既存データを統合ビルドで検証 | 公表時点、前向き観測、条件付きHTTP、許諾フィールド、検証期間、欠測・週次集計、配信ミラーの整合性と広告設定の分離を試験 | 現行データ版の単体・統合・WebKit縦横、両公開先のJSON 15件とMP4 3本の公開照合に合格 | 全44件の独立した受入合格、無人復旧と実機 | [AT-G10-01](ACCEPTANCE_TESTS.md)・[自動更新と公開ログ](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46416506535)。 |
| G10-02 | 一部 | `tests/browser_check.py`、`gcfi/live_check.py`、`.github/workflows/update.yml` | GitHub Pages・Actions | 定期公開・公開コミット照合・iPhone 13相当の縦横 | 実行ログあり | 本番17043bfと直前版での定期再公開をHTTPで照合 | 実機と新ソースを含む定期実行の追加証拠 | [AT-G10-02](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G10-03 | 完了 | `gcfi/audit.py`、`.github/workflows/update.yml` | 対象リポジトリ・CI | G01〜G11の固定44件を三台帳で維持 | ID削除と状況台帳の未更新を拒否する分岐を確認。実コミットの監査成功 | push と schedule で同じ台帳検査を実行 | なし | [push監査](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46210574339) ・ [定期監査](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46210580689) ・ AT-G10-03 |
| G11-01 | 完了 | `.github/workflows/update.yml`、`gcfi/verify.py`、`gcfi/cloudflare.py` | GitHub Free・Cloudflare Pages Free・公開データ | 対象の公開リポジトリに限定した標準Ubuntuと静的Pagesを使用。成果物は1日保存 | 実使用量と上限を照合。成果物超過の停止、キャッシュ保存抑止、圧縮したミラー転送を試験 | 公開リポジトリの標準無料ランナー、GitHub Pages、Cloudflare Pagesの静的配信 | なし | [本番の使用量・公開ログ](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46416506535)・[標準ランナーと容量の請求仕様](https://docs.github.com/en/billing/concepts/product-billing/github-actions) |
| G11-02 | 適合 | `gcfi/verify.py`、`web/open-etf.mjs`、`web/etf-analysis.mjs` | 全公開実データ | 推定・欠測・条件別仮説の区別 | 公開データ品質とNO TRADE試験 | 既存公開で適合 | 適合を全変更で再確認 | [AT-G11-02](ACCEPTANCE_TESTS.md) の条件と基準版ログ。現在の適合証拠を確認。 |
| G11-03 | 適合 | `.github/workflows/update.yml`、`gcfi/live_check.py` | 対象リポジトリ・GitHub Pages | 静的成果物、対象内のコミット履歴 | 作業範囲とワークフロー確認 | 対象内の公開のみ | 適合を全変更で再確認 | [AT-G11-03](ACCEPTANCE_TESTS.md) の条件と基準版ログ。現在の適合証拠を確認。 |
| G11-04 | 一部 | `gcfi/open_etf.py`、`gcfi/data.py`、`gcfi/brokers.py` | ETFIQ・SEC・ICI・運用会社・証券会社 | 許可フィールドのみ、原典リンクと照合情報 | 出典確認済み、継続検証対象 | 適用済み選定ソース | 全ソースの許諾棚卸し・変更検知 | [AT-G11-04](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |

### G07-02 の確認資料

- [マネックス証券の米国ETF案内](https://info.monex.co.jp/us-stock/etf.html) · [取扱照合用CSV](https://mxp1.monex.co.jp/pc/pdfroot/public/50/99/Monex_US_LIST.csv)。銘柄種別が ETF の行を照合。
- [楽天証券の現物買付手数料無料対象](https://www.rakuten-sec.co.jp/web/foreign/etf/etf-etn-reit/lineup/0-etf.html)。掲載された銘柄のみを確認し、別資料の信用取引は混ぜない。公開資料の照合範囲内で確認できた情報を表示し、注文の可否・口座要件は個々の証券会社が判断する。

### 2026-11-29 公開・退行検証

- [実装 13aa11d の実行ログ](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46204302735)。44件の台帳検査、Python 20件、ETF JavaScript 試験、iPhone 13 相当の縦横、公開コミット照合を確認。対象は G07-02、G10-01、G10-02、G10-03。
- G07-02 の本番データでは楽天の掲載対象10銘柄を照合。マネックスは GitHub Actions 内で HTTP 403。別の実行環境で公式 CSV から取得した6銘柄の掲載事実のみを取得日時・資料日付きで保存し、403 時に30日間まで期限付きで表示する。自動取得の成功とは扱わない。

- [実装 b036d3c の公開ログ](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46206173894)。台帳・Python 21件・JavaScript・縦横操作・公開照合が成功。公開JSONで楽天10銘柄とマネックスの保存済み4銘柄を確認し、両社にSPY・QQQの掲載記録がある。マネックスの資料日は2026-11-27。売買判定は NO TRADE。

### 資金波及と予測時点の検査

G04-02 の対象日を切り替え、ETF別の符号付き寄与を追跡できるようにした。公開前の検査では銘柄ごとの合計とETF別の日次フロー上限をそれぞれ検算する。G06-02 は初回取り込み値と後日改定を分ける。初回公表時刻と約定可能価格は未確認のため予測評価は NO TRADE。

G04-02 の実データ確認で、SEC 明細のダミー CUSIP が複数企業に付いていることを確認した。同一証券として扱わず、寄与計算から除外し件数を表示する。

- [実装 2891922 の公開ログ](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46207198940)。台帳44件、Python 23件、JS、iPhone 13相当の縦横と日付切替、公開版の照合に合格。G04-02 は 2026-11-23 の実データで両ETF寄与20銘柄、配分29銘柄、識別子不明2行の除外を本番JSONで照合済み。G06-02 は収録16日中、初回公表時刻確定0日・約定可能価格0件。全体の受入判定は変更しない。

### 統合版のデータ利用条件と依存関係

- ETF 日次初回版 → 公表・受信の時点確認 → 取引所の始値オークションと同時点の執行可能為替 → ウォークフォワードで手法を選択 → 非重複の独立区間で比較しHolm補正。対象を44主要ETFと6期間に固定し、初回版の収集履歴は最大2,600日。約定データが未登録のため実データによる検定は0件。初回ETF提供時刻を第一次公開として確認できていない。合成テストの結果を公開成績に含めない。
- ETFIQの提出番号 → SECのティッカー・シリーズ表 → EDGARの公式提出目録 → 受理日より後の推定フローを配分。SECアクセス障害時は直近200日の検証済み記録を維持する。HTTP 403または429の配信先への追加リクエストを同じ実行内で停止する。期限を超えた明細と純資産を超えるロング比率は配分から除外する。[SEC Fair Access](https://www.sec.gov/about/webmaster-frequently-asked-questions)
- 過去時点の取引所起点の価格・約定可能為替・公表版の揃う無料の公開再配布ソースは未確立。Coin Metricsの公開CSVはCC BY-NCで、現物参照レートでは始値約定を確認できない。Binance VisionはCC BY-NC-SAに加えて個人バックテストの用途を非本番に限定し、相場データフィードのホスティングにも別条件がある。 JPXは商用のデータ収集・二次利用に事前許可または契約が必要で、投資部門別の週次Excelを公開転載する権利は確認できていない。[Coin Metrics](https://github.com/coinmetrics/data/blob/master/LICENSE) · [Binance Vision](https://github.com/binance/binance-public-data/blob/master/TERMS_AND_CONDITIONS.md) · [JPX](https://www.jpx.co.jp/english/term-of-use/index.html)
- EIAの現物参考値は再利用条件を確認し、日次観測日と週次公表版を別に保存。暗号資産現物、東証ETF、空売り、6社以外の業績、全市場の株価・売買代金の取得は未解決。J-Quants API個人向けは二次配布不可で、無料プランには12週間の遅延がある。NYSEのオークション・約定履歴はライセンス契約の対象。[JPX 配信・二次配布の比較](https://www.jpx.co.jp/markets/paid-info-equities/historical/) · [JPX 無料プラン](https://www.jpx.co.jp/corporate/news/news-releases/6020/20250505-01.html) · [NYSE TAQ](https://www.nyse.com/market-data/historical/)。Form 13F の表紙で対象証券の報告額を照合し、空売りと期間内取引は対象外と明示する。[EIA](https://www.eia.gov/about/copyrights_reuse.php) · [SEC 13F](https://www.sec.gov/data-research/sec-markets-data/form-13f-data-sets)


### 2026-11-29 統合版の本番証拠

- GitHub Pages はコミット `17043bf` を配信。公開URLからHTML、ETF日次履歴、予測の初回版アーカイブ、日付別の配分、エネルギー・四半期業績の系列をHTTPで照合した。全4,243系列・853,547観測枠。統合ビルド、Python 30件、JavaScript 3件、iPhone 13相当のWebKit縦横、公開コミット照合に成功した。iPhone実機での受入は未実施。[本番](https://mike05102.github.io/global-capital-flow-intelligence/) · [公開ログ](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46211049650)
- 公開ETF履歴は3,152銘柄・16収録日。2026-11-25に安全に識別できた615証券へ9 ETFから推定配分。日本のISINは168件。EDGARの取得先ではHTTP 403を確認し、検証済みN-PORT 12明細（11 ETF）、13F表紙6件、取得日2026-11-29の四半期業績6社11系列を保存値として配信した。四半期業績の保存値は30日間有効。[本番ETFデータ](https://mike05102.github.io/global-capital-flow-intelligence/etf-open.json) · [日付別配分](https://mike05102.github.io/global-capital-flow-intelligence/lookthrough/2026-11-25.json)
- EIAのWTI、Brent、Henry Hubの実測参考値は最新観測2026-11-24。ETFの初回公表時刻確定0日、約定価格の適格登録0件、独立検定0件につきNO TRADE。手法の試験と、投資判断に使える優位性の実証を分けて記録した。[予測入力の公開アーカイブ](https://mike05102.github.io/global-capital-flow-intelligence/forecast-inputs.json)
- 4時間間隔へ変更後の直前版 `2ad7cee` は schedule イベントで起動し、出力4,232系列の本番再公開を確認。全6枠の長期稼働は継続確認対象。[定期ログ](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46210580689)

### 初回観測時刻に基づく前向き検証

- ETF提供元の初回公表を確認した過去検証と、GCFIの運用開始後に最新エンドポイントから初めて観測した版による前向き検証を分ける。前向き台帳には対象日・取得時刻・観測記録時刻・改定を記録し、同内容の再送と障害時の保存値は改定に数えない。過去のアーカイブを前向き観測に組み入れない。
- 前向き検証の対象は44 ETFと6期間。銘柄ごとの学習は確定済みの120観測以上を使い、3つの比較モデルの予測を対象取引所の始値20分以上前に固定する。約定価格・取引コスト・同時点の為替と非重複の独立期間を維持する。検定の比較群には入力不足の銘柄と期間も含め、Holmの5%基準を維持する。初回公表時刻や適格な約定データのない期間を投資実績として集計しない。
- IEX HISTの再配信条件は指定の帰属表示付きだが、公式ダウンロードページは直接配信停止を掲示し、公開機械取得URLはHTTP 403。HF Data Libraryの無料APIはアカウントと30日有効の鍵を要し、学術目的の規定とIEX取引のみという範囲がある。NYSEの始値と同時刻の円転約定を補う根拠は得られない。日銀の9時・17時JSTの公表スポットとECBの日次参考レートは時刻・約定条件が異なるため、執行評価には使わない。SECの最新一括版は公式配信先の HEAD で462,371,568バイト。四半期配信の保有明細で、執行データの仕様は含まない。[IEX HIST 利用条件](https://www.iex.io/legal/hist-data-terms) · [IEX 配信ページ](https://iextrading.com/trading/market-data/) · [HF 利用条件](https://hfdatalibrary.com/pages/terms) · [日銀の外国為替市況](https://www.boj.or.jp/statistics/market/forex/fxdaily/index.htm) · [ECB参考レート](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html) · [SEC Form N-PORT 一括版](https://www.sec.gov/data-research/sec-markets-data/form-n-port-data-sets)
- World Bankの月次履歴XLSXがHTTP 403のため、データカタログでCC BY 4.0と確認できる数値系列のうち、公式月報に掲載された月次集計を収集する。PDFは再配布しない。米連邦準備制度理事会の分析者が計算した信用指標の数値だけを取得し、第三者の生債券価格は扱わない。Cboeの公開歴史ページではVIXの本番再配布条件を確認できず、配信対象外とした。[World Bank データカタログ](https://datacatalog.worldbank.org/search/dataset/0038238/commodity-prices-history-and-projections) · [Board 利用条件](https://www.federalreserve.gov/disclaimer.htm) · [Cboe 配信条件](https://datashop.cboe.com/main-channel-end-of-day-summary)
- 標準ランナーは対象リポジトリが公開のときだけ起動。キャッシュと公開用成果物の上限はリポジトリ単位で適用する。所有者アカウント全体のGitHub Packages・他リポジトリの合算請求情報は取得しない。[GitHub Actionsの請求仕様](https://docs.github.com/en/billing/concepts/product-billing/github-actions) · [GitHub Pagesの制限](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits)


### 2026-11-29 前向き観測と代替データの公開証拠

- 本番コミット `06627c0` のETF前向き台帳と画面・配布JSONを照合。対象日11月25日の版を11月29日01:50:37 UTCに初回登録し、その版の収録37銘柄中36銘柄に適格な流入率があった。約定価格・執行可能為替に適格な市場データは0件で、予測登録・確定・評価とも0件。NO TRADE。[前向き台帳](https://mike05102.github.io/global-capital-flow-intelligence/prospective-etf.json) · [公開ログ](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46212826137)
- 本番は4,252系列・854,895観測枠。世界銀行の金・銀・銅、コメ・小麦・大豆・トウモロコシは3〜10月の月次平均。FRBの信用スプレッド・超過債券プレミアムは1973年1月〜2026年10月の各646観測。Python 36件、JavaScript 3件、iPhone 13相当のWebKit縦横を通過。実機の受入は未実施。[金の月次系列](https://mike05102.github.io/global-capital-flow-intelligence/series/wb-gold.json) · [GZの月次系列](https://mike05102.github.io/global-capital-flow-intelligence/series/fed-gz-spread.json)
- G11-01 は本番で既存成果物283,379,136バイトと次回圧縮見積16,766,386バイトを400 MiB以内で照合。既存キャッシュ300,727,019バイト、次回未圧縮50,404,771バイトを8 GiB以内で照合。上限を超える入力の隔離試験では、成果物は公開前に停止し、キャッシュは保存を抑止することを確認した。対象リポジトリで適用できる上限を受入対象とする。[容量の実行ログ](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46212826137)
- GitHub Actionsの同一コミットを再実行し、ETFIQのHTTP 304で累計照合2回、観測日1日、改定0回を確認。11月29日01:50:37 UTCの初回記録を保持し、2回目の照合時刻01:55:36 UTCは別欄に保存。本番JSONと再公開ログを照合した。[再実行ログ](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46213182171)

### 情報商品の実装優先順位とデータ利用判断

- 公開範囲を決める上流条件は、取得・分析・派生物の商用配信それぞれの利用許諾。公開構成ではETFIQ計算値と台湾政府の許諾済み項目を採用する。ETFIQの銘柄別総収益指数は帰属表示付きで掲載し、ベンダー終値・分配金・発行会社データは転載対象から外す。台湾系列は元の取引日、対象市場、通貨、取得日時を保持する。[ETFIQの利用条件](https://etfiq.com/license/) · [フロー算定方法](https://etfiq.com/methodology/flows) · [台湾政府オープンデータ利用条件](https://data.gov.tw/license)
- サーバー内分析＋派生結果のみの公開はその両方を許す契約が必要。MarketParquetの無料データは試用範囲で、商用利用は有償条件。端末内のJ-Quants個人利用は継続的な成果配信に許可が必要。今回の無料商用候補には含めない。執行可能な始値、米国の広範な株価・出来高、同時に約定できる円転、過去のETF公表時刻は引き続き上流の欠測。[MarketParquetの利用条件](https://marketparquet.com/license) · [J-Quantsの利用条件](https://jpx-jquants.com/ja/termsofservice)
- 初版の研究は固定ルールを用い、条件成立日から2収録日後に始まり5収録日後までの間の総収益指数の変化を参照する。保有窓が重複する標本を除外し、方向一致率とWilson 95％区間、負けた事例を掲載する。厳密な価格単独モデルと資金フロー追加モデルの比較、約定価格・費用を要する判定は既存の別系統で運用する。参考集計を投資実績・優位性の証拠には使わない。
- 資金の同時流入・流出と保有比率による推定配分は市場調査として扱う。日次記事をnote向けMarkdown、週間版をMarkdown、X向けをPNGで生成する。外部媒体への投稿と決済機能の分離を維持する。[金融庁の事業内容別ガイド](https://www.fsa.go.jp/policy/marketentry/guidebook/02.html)
- G05-03、G06-01、G06-02、G09-02の追加証拠。約定検証とは独立した参考研究で、最新の初回版を照合時に固定し、登録日より後の総収益指数を使って追跡する。結果確定までの状態と取得時刻をJSON・レポート・端末に表示する。GitHub Pagesは一般向けの無償公開に使い、販売用ホスティングや決済はこの構成の対象外とする。[GitHub Pages利用制限](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits)

### 2026-11-29 情報商品の本番証拠

- コミット `7b3a2f7` を公開し、本番のETF・台湾株のJSON、日次・週間Markdown、共有用PNGをすべてHTTP 200で照合した。ETFは3,152銘柄・16収録日。日次版の対象日は11月25日。有効2,771銘柄の推定純設定・交換は+4,723.3百万USD。台湾は11月27日のTWSE 1,310件、TPEx 1,006件、TPEx主体別差額との一致862件。[本番レポート](https://mike05102.github.io/global-capital-flow-intelligence/#briefing) · [公開ログ](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46234630570)
- 5現象の参考研究の非重複標本数は、急落後反発11、流入先行15、セクターローテーション6、個別株集中0、流出先行14。初回公表時刻・約定・コスト・円転の証明と最低標本数を満たす条件は0。全5条件が研究中、NO TRADEを維持。[日次記事](https://mike05102.github.io/global-capital-flow-intelligence/reports/note.md)
- 単体・統合チェック、Chromiumのモバイル縦横、iPhone 13相当のWebKit縦横と公開コミット照合に合格。GitHubの既存成果物316,527,060バイト、追加圧縮見積16,946,365バイトを400 MiB上限内で確認した。実機の操作試験と有償配信の確認は未実施。[本番テストログ](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46234630570)
- G07-02、G09-02、G10-01の障害試験。台湾株ADRの証券会社照会が継続してHTTP 403を返した場合、取得時刻のない未確認レコードを保持して次の公開を継続する回帰試験を追加。取得日のある取扱確認値は30日以内を保存値として扱う。G05-03の参考研究は発生時のフロー・総収益指数由来の特徴量を固定し、相対比較の両銘柄に出典を付与する。[障害時のログ](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46234909778)
- 公開版 `9e00f00` でPython 43件、JavaScript 3件、iPhone 13相当のWebKit縦横、実データのビルド、公開コミット照合に合格。マネックスの403を未確認として扱い、公開を継続した。ETF原系列から2,771銘柄の合計+4,723,262,315 USDを独立再計算し、日次・週間・画像のHTTP 200と一致を確認した。前向きの参考研究で4条件を照合し、IWMの流出1件を2026-11-29 06:58:01 UTCに登録。確定済み参考リターン0件、厳密検証の合格0件、NO TRADE。定期設定はUTCで4時間ごと。この版の定刻起動の実績は未照合。[公開ログ](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46235642520) · [公開データ](https://mike05102.github.io/global-capital-flow-intelligence/reports/index.json)

### 動画と新規候補探索の統合

- G05-03・G06-01・G06-03・G06-04。12 ETFと5種類の価格・フロー条件を組み合わせて60仮説を登録。前半55％で閾値を選択し、境界をまたぐ保有期間を除外して後半45％で価格単独条件と比較する。欠測を含む全登録条件にHolm補正を適用する。総収益指数から参考値を計算し、採用判定には初回公表時刻・費用・約定・円転の別途検証を要する。集計、理由、個別銘柄の出典、失敗例は `gcfi/discovery.py` から配信する。[ETFIQの利用条件](https://etfiq.com/license/)
- G08-01〜G08-04・G09-02・G10-01。動画では同日の流入・流出を独立した符号付き集計として描画。線幅はモード内の金額に対応し、粒子、投影カメラ、実際の収録日別ランキング、保有比率別の企業配分を切り替える。FFmpegとOpen JTalkを使い、映像のレート上限および公開素材26 MiB、生成工程10分の制限を設定した。公開初版は横・縦の短尺を1080p・30 fps、詳細版を720p・30 fpsとし、4K原版の生成・配布は未検証。モデル音声はMeiのCC BY 3.0に従ってクレジットを表示する。[音声モデルの利用条件](https://github.com/tsukumijima/pyopenjtalk-plus/blob/master/pyopenjtalk/htsvoice/LICENSE_mei_normal.htsvoice)
- 公開版 `35db2fb` で11月25日の実データから横・縦の40秒版と詳細180秒版を生成。MP4計21,126,165バイト、字幕などを含む公開素材計21,205,932バイト。3サイズのH.264/AAC、30 fps、HTTP 206、ダウンロード後のハッシュ、字幕と音声トラック、同一版の再利用を確認。Python 46件、JavaScript、iPhone 13相当のWebKit縦横およびChromiumのモバイル縦横での3本の実再生に合格。既存成果物と今回の見積は400 MiB以内。実機と4K原版は未検証。[動画一覧](https://mike05102.github.io/global-capital-flow-intelligence/#media) · [公開ログ](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46237717345)
- 60候補のうち14件を独立期間で集計。方向調整後平均が非正の10件は再検証の優先度を下げ、採用0件、NO TRADEを維持。SOXXの上昇＋推定流入条件は独立期間の非重複標本11件で方向一致率81.8％、平均+4.75％。30件基準、初回公表時刻、コスト、約定に関する実証が不足。[パターン研究レポート](https://mike05102.github.io/global-capital-flow-intelligence/reports/research.md)

### 分析優先と日本語音声の更新

- G03-02・G05-03・G06-01。流入率、流入率の加速度、連続流入、価格と流入率の標準化差、複数ETFの同時流入を登録する。既存の60候補を含む120候補を独立区間で評価する。日次SOXXの閾値を前向き観測に固定し、N-PORTの月次フローは提出日・対象月を保持する別コホートで評価する。`gcfi/discovery.py`、`gcfi/flow_history.py`。[ETFIQの流入算定](https://etfiq.com/methodology/flows)
- G02-05。提供元の基準が混在する純資産資料は実行環境内の一時キャッシュに保持し、ETFIQの計算値のみを流入率研究の分母に使用する。原資料をGitHubの永続キャッシュや公開データに含めない。
- G08-01・G08-02・G09-02。全形式の出力を1080p・30 fpsに統一。資金フローの異常値、同一指数で分かれた流入・流出、金額上位の順で当日特集を選ぶ。冒頭に特集を配置し、企業章には保有明細のファンド別推定寄与を表示する。商用利用を確認したオフラインのKokoro-82Mを対象に、金融用語辞書、音量処理、実音声と字幕の同期を実装する。生成モデルと設定はバージョン・SHA-256で固定。`gcfi/narration.py`、`gcfi/video_scene.py`。[Kokoroのライセンス](https://huggingface.co/hexgrad/Kokoro-82M/blob/main/LICENSE)
- G08-01・G10-01。本番の量子化音声に数値異常があり、一部の文が無音になった。Kokoroの高精度モデルで再生成し、非有限値・異常出力には予備音声を使う。エンコード前後で字幕区間すべての音声レベルと時刻を検査し、無音・クリップのある素材の公開と再利用を拒否する。[初回版の障害ログ](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46241274750)
- 2026-11-29に公開版 `3562f1e` を照合。Python 50件、JavaScript 3件、iPhone 13相当のWebKit縦横に合格。3本は1080p・30 fpsで計12,107,811バイト。公開先から取得し、HTTP 206、チェックサム、字幕全28区間の音声、クリップの有無、モバイル相当の縦横での再生と保存リンクを確認。全区間をKokoro-82Mで生成し、予備音声の使用は0文。旧Open JTalkと同じ4文を合成し、オフライン音声認識でSPY、QQQ、N-PORTの識別が改善。ほかの金融用語に誤認識が残り、聴感とiPhone実機は未評価。[本番動画](https://mike05102.github.io/global-capital-flow-intelligence/#media) · [公開ログ](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46242386021)
- 公開分析は120候補中37候補を独立期間で評価、採用0件。SOXXの流入率385日、月次フロー84か月（2019年7月〜2026年6月）、異なる提出日28件。月次の初期検証は非重複5件で平均+4.58％、同じ評価区間の価格条件のみの平均+6.71％。日次の上昇＋流入条件は11月25日分を前向き照合済みで、日次の適格標本数は未達。今回の映像・日次記事はIHIの11月25日推定流出2.30億米ドルと直前20収録日比−5.15σを主題にした。[研究データ](https://mike05102.github.io/global-capital-flow-intelligence/reports/research.json)

### 一つの発見を説明する動画の刷新

- G08-01〜G08-04・G10-01。1本で一つのETFを扱う。結論、資金の出入り、普段との比較、関連企業、過去の値動き、次の確認点の6章に統一。音声と字幕から強調先を決定し、関係が確認できない資金の相手先までは粒子を接続しない。企業別は対象ETFの保有比率による推定配分。事例は同じETFの同方向の資金変動から選び、値動きは対象日までの収録分を利用する。金額は億・万で表示し、円は観測日を明示する。`gcfi/video_evidence.py`、`gcfi/video_story.py`、`gcfi/video_scene.py`、`gcfi/video.py`。
- G11-01。対象公開リポジトリの標準ランナー条件、素材13 MiB上限、キャッシュ上限、旧成果物の期限を維持した。並行する更新履歴のため、対象リポジトリの一時成果物の運用上限を450,000,000バイトに設定し、GitHub Freeの500 MB枠内で照合する。予測に要する予約容量も公開前に加算する。[GitHub Actionsの利用枠](https://docs.github.com/en/actions/reference/limits) · [課金条件](https://docs.github.com/en/billing/concepts/product-billing/github-actions)
- G08-01。分かりやすい比較として冒頭に普段の変動に対する倍率を表示し、最後に資金フローだけで価格の方向を判断できないことを説明する。サイトの動画欄に対象を明記して、iPhone相当の試験で照合する。
- G08-01・G10-01。3分版の章の長さを、実際に生成した音声の長さと文数に合わせて配分する。一文の冒頭や最後に不要な長い無音が残らないようにし、資金の流れやグラフを読む間を説明の合間に配分する。
- 2026-11-29の公開版 `e30c24b` で、11月25日のIHIを主題とする全3本を公開。推定流出229,758,420米ドル、直前20収録日の絶対額中央値7,187,311米ドルの31.97倍。11月20日の観測為替による参考換算は約365億円。アボット等への配分は保有比率による推定。XHEの純設定ゼロは比較値。資金の相手先は未確認。過去の非重複類似13件は5営業日後に4件上昇、9件下落。直近の10月19日例は分配金込み+2.38％。[動画の根拠データ](https://mike05102.github.io/global-capital-flow-intelligence/reports/index.json)
- Python 53件、JavaScript 3件、iPhone 13相当のWebKit縦横、本番コミットの照合に合格。動画は全て1080p・30 fps、MP4計9,490,260バイト。公開MP4のHTTP 206、ハッシュ、6章と全28区間の字幕・音声を照合し、Chromiumのモバイル相当縦横で全3本の再生と保存リンクを確認した。公開用成果物は既存384,027,892バイトに対して次回見積26,092,753バイト。iPhone実機は未検証。[本番ログ](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46259857189)

### 価格反応と対照を加えた構造分析

- G03-02〜G03-04・G04-02・G05-03・G06-01・G06-04。固定12銘柄の推定純設定、ETF総収益、SPYの前日までの市場局面を同じ営業日に合わせる。流出耐性、流入時の上値の重さ、上下の先行・多社同方向・反転の8条件を、2026-04-01からの独立区間で比較する。同じ銘柄、局面、同日の価格反応が近い通常フローから対照を選び、保有期間・対照の再利用を除外する。各検定の30組基準と多重検定補正を維持。初回公表時刻、コスト、約定の再現ができない取引は研究用。`gcfi/structure.py`。
- G04-01〜G04-03。公表済み明細から対象ETFの寄与のみを取り出し、組入企業への推定配分の上位2社と中央値を比較する。対象セクター全体の資金移動や企業の実際の売買額の確認は引き続き未達。`gcfi/etf_holdings.py`、`gcfi/structure.py`。
- G08-01〜G08-04・G10-01。対象ETF、同業ETF、SPYの同日総収益を同じ枠に表示する。市場・価格方向を加えた類似事例を優先し、該当なしの場合は欠測を表示して資金変動だけが類似した事例と区別する。1080p・30 fps、日本語音声、一つのテーマを維持する。`gcfi/video_story.py`、`gcfi/video_scene.py`。
- G06-04。構造分析は既存のHolm補正と同じ計算を使う。対照組の不足で検定できない条件も事前に定めた8条件に含め、結果の補正値は欠測で表示する。8条件の補正係数を回帰試験で照合する。
- 2026-11-29に公開版 `5e789dd` を照合。12 ETFで4,376件の銘柄・日付の組を照合し、独立区間の対象は1,877件。8条件の非重複対照は1〜7組で30組基準に未達。採用0件でNO TRADE。投資判断への採用には、初回公表時刻と取引コスト・為替・約定を反映した評価が必要。[構造分析](https://mike05102.github.io/global-capital-flow-intelligence/reports/structure.md)
- 11月25日のIHIは推定流出229,758,420米ドル、同日の総収益はIHI +0.59％、同業ETF XHE +0.28％、SPY −0.29％。XHEの推定純設定は0米ドルで、IHIからの資金の相手先は未確認。市場局面と同日の値動きまで一致する過去事例は0件。IHIの開示保有明細で配分可能な45社のうち、上位2社が推定配分の絶対額の32.1％。企業別の実売買は未確認。[対象号の根拠データ](https://mike05102.github.io/global-capital-flow-intelligence/reports/index.json)
- Python 58件、JavaScript 3件、iPhone 13相当のWebKit縦横、モバイル相当のChromium縦横で全3本の再生と保存リンクを確認。公開MP4計9,563,468バイト、全29区間の字幕と音声、HTTP 206、チェックサム、1080p・30 fpsを照合。予備音声の使用は0文。既存成果物409,938,696バイトと今回見積26,169,454バイトは上限450,000,000バイト以内。iPhone実機は未検証。[本番ログ](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46261949664)

### トップの情報整理と日本語名称

- G03-01〜G03-04・G08-01〜G08-04。既存の色と文字組で、マップ、流入・流出の集計、ランキング、時系列、ヒートマップ、詳細分析を配置する。日付の再生を集計・ランキング・時系列で共有する。既存の分析と配布物に加え、従来のアンカーURLも詳細を開いて使用できる。検証結果の売買判定は詳細に残す。 `web/index.html`、`web/etf-overview.mjs`、`web/open-etf.mjs`。
- G02-05・G08-01。純資産はETFIQの算出フローと丸め済み流入率の比から概算する。絶対流入率が0.05％未満、符号不一致、欠測は円を描かず点で示す。ベース円の面積は起点純資産概算、輪はその概算にフローを加減した表示、リンクは仮想プールとの模式図。価格の参考は使用許諾のある分配金込み総収益指数。原典の純資産と取引所終値は配信対象外。 [ETFIQ利用条件](https://etfiq.com/license/) · [フロー算出方法](https://etfiq.com/methodology/flows)
- G01-02・G07-03・G08-04。ETFの正式名称と分類から日本語表示を毎回更新し、米国ETF、東証ETF、台湾の市場別銘柄で同じコードを混同しない。未確認の対象や日本語名を明示し、推測で補わない。レポート、既存動画の字幕・ラベル、個別詳細でも併記する。 `gcfi/names.py`、`gcfi/reports.py`、`gcfi/video_story.py`。
- G02-05・G10-01。構造分析Markdown単体からもETFIQの算出・対象日・原典を確認できるようにした。公開後の検査で通常の記事と構造分析の出典を照合する。
- 2026-11-29の公開版 `381ff1a` を照合。11月25日対象の全2,892銘柄のうち推定純設定を表示できるのは2,771、起点純資産を概算できるのは785、価格の参考となる総収益指数は24銘柄。16収録日、4,252系列・854,895観測。日本語名称は収録3,152銘柄で照合し、50は個別辞書、3,102は正式名称と分類による説明。確認できない個別株の日本語名は原表記とともに未確認を表示する。
- Python 60件、JavaScript 5件、iPhone 13相当のWebKit縦横、デスクトップとスマートフォン相当のChromium縦横の表示、詳細への直接リンク、公開動画3本の実再生と字幕の日本語名を確認。配布用Markdownの日本語名と出典、MP4のハッシュと全29字幕区間の音声を照合。iPhone実機は未検証。[公開ログ](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46266073659)
- 既存成果物418,916,586バイトと今回見積26,635,372バイトを上限450,000,000バイト以内で照合。旧公開で使用済みの一時成果物2件はZIP、SHA-256、内部の版を照合して退避した上でActions保管から整理し、保管量418,901,416バイトを確認。公開中の成果物と定期収集設定を維持。

### 連動するフローマップと市場動画

- G01-02・G02-01・G03-01〜G03-04。米国上場ETF日次スナップショットの保存上限を96収録日に拡張する。満期区分、暗号資産の現物・先物、商品サブセクターを出典分類と正式名称から細分化した。従来の国・地域・産業・サブセクター・資産・戦略の分類を維持。財務省週次、SEC月次、米財務省TICの投資主体内訳、FRBの四半期取引系列を、定義・対象日・取得時刻付きで比較する。異なる統計の合算と欠測のゼロ埋めを禁じる。 `gcfi/flow_dashboard.py`、`gcfi/names.py`。
- G02-05・G08-01〜G08-04。日次の起点純資産（AUM）概算は、丸め率が絶対値0.02％以上で符号が一致する時に算出。0.02〜0.04％は丸め幅も表示。SEC N-PORTから取得した実測の届出純資産はファンド詳細の別欄に表示する。塗り円・色輪・粒子の方向、円換算、平常比、連続日数、1・4・13週間の欠測と窓の基準を明示する。 `web/etf-overview.mjs`、`web/open-etf.mjs`。
- G08-01・G09-02・G10-01。既存のMP4配信を市場全体から始める6章へ更新した。日付が動く地図、地域・産業の上位と代表ファンド、前回からの変化、日次推移を実データで作る。前回差は両日の適格ファンドをそろえる。1080p・30 fps・Kokoro日本語音声、字幕、出典、自動検査を維持する。 `gcfi/video_market.py`、`gcfi/video.py`。
- G08-01・G10-01。日本語読み上げでは億・万の数字を漢字にして分かち、資金の方向は「流入しました」「流出しました」と読む。字幕・図では数値の符号と日本語名称を表示する。
- G02-03・G02-05・G09-02・G10-01。GitHub Actions環境ではFRBのCSVが時間切れ、SEC提出先が403を返した。別の実行環境で取得・照合できた公表済みの四半期5系列と、SECの実際の届出7銘柄の純資産・対象日・受理時刻を保存版として保持。稼働中は毎回の入手結果と照合し、四半期は取得障害時に前回の公開版と保存版のうち取得日の新しい系列を使用する。初回取得時刻を保持し、保存版であることを表示する。 `data/public-z1-flows.json`、`data/public-nport-assets.json`。[最初の障害ログ](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46311912899)
- G03-01。対象ファンドが日次版の収録対象外だった営業日でも、同じ提供元の個別履歴が当日単独の値を確認できる場合は期間累計に使用する。日次版に保留・複数日・欠測として明示された観測は、そのまま除外する。
- G02-01・G03-01。既存の構造研究が追加入手する日次個別履歴のうち、単一取引日を確認できたものを、出典URLと取得時刻付きでランキングにも供給する。旧スキーマの履歴は取得上限内で優先照合し、検証済みになるまで期間累計に使用しない。
- 2026-11-29の本番版 `d4407c5` を外部から照合。ETFは3,152銘柄、16収録日。11月25日対象の推定値2,771銘柄、起点純資産の概算802銘柄、SEC届出純資産7銘柄、満期区分265銘柄。日次個別補足を21銘柄で検証。1・4・13週間の全営業日を確認できた対象は2,233・19・19銘柄。SOXXの表示はそれぞれ+14.3、−36.7、+28.4億米ドル。公表系列は週次6、月次12、四半期5。四半期は取得障害から保存版に切り替え、最新対象日2026年6月30日を表示した。[本番公表データ](https://mike05102.github.io/global-capital-flow-intelligence/flow-context.json)
- 市場動画の対象は11月25日の推定純流入47.23億米ドル。前回との比較は両方の値がある2,505本で33.39億米ドル減。公開動画3本の1080p・30 fps、HTTP 206、ハッシュ、全30字幕区間の音声と再生を照合。Kokoroの予備音声使用は0文。短尺の自動文字起こしでは一部の金額が誤認識され、実機の聴感評価は未実施。[動画](https://mike05102.github.io/global-capital-flow-intelligence/#media)
- Python 64件、JavaScript 7件、iPhone 13相当WebKit縦横、公開サイト上のChromium縦横の操作と動画再生に合格。既存4,252系列・854,895観測を照合。既存成果物403,384,397バイトと今回見積27,420,070バイトは450,000,000バイトの上限以内。iPhone実機は未検証。[本番ログ](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46313579088)

### 初見向けの資金フロー概要と個別履歴

- G02-02・G02-03・G02-05・G03-01。ETFIQの許諾されたファンド別算出フローを出典URL、取得時刻付きで追加。公表一覧を照合し、24銘柄までの毎日取込と保持に対応。日次版で保留や複数営業日扱いの値は欠測のまま保持する。丸め済み流入率から同日の純資産を概算できない場合、ランキングでは直近28日以内の参考値を観測日付きで表示する。円の面積には対象日の値だけを使用する。
- G08-01〜G08-04・G10-01。入口に、主要な移動先と流出元、同じファンド同士での過去日比較、普段より大きな動きを追加。日本語の用語、モード、端末内のお気に入り・投資テーマ、地域・国から産業とテーマへの絞り込み、長短5期間の累積比較を実装。端末には利用者が選んだ登録内容だけを保存する。主要テーマは一つで集計し、分類根拠と関連テーマは銘柄詳細に表示する。
- G08-01・G09-02・G10-01。動画の比較に投資テーマと1・4・13週累積を追加し、いずれも実データに基づく。公表時刻を取得できない場合は未確認とする。
- G09-01・G09-02。全ソースの4時間間隔確認に加え、米国取引後の時間帯にETFIQの変化を毎時照合し、新しい観測や改定がある場合のみ全体更新する。公開成果物が無料運用上限に達した場合は定期公開を保留する。
- G08-01・G10-01。短尺の音声認識を使って読みづらい箇所を抽出し、増減の方向を平易な日本語で読むよう変更。億ドル規模の金額は音声で約を付け、字幕に集計値を表示する。日本語の閉じ括弧を行頭に送り込まない字幕折返しを追加。

- G09-01。ETFの照合には標準ライブラリだけで日次版を検証できる共通パーサーを使う。更新がない照合では科学計算ライブラリの導入、動画生成、公開成果物の追加を行わない。

### 最初の画面とマップの操作確認

- G03-01・G08-01〜G08-04。流入・流出が最も大きいファンドを冒頭で並べ、1・4・13週間で流入出の向きが異なる場合に、実例と時系列への導線を追加した。マップで選んだ銘柄がランキングの他ページにある場合は、その行を表示する。
- G10-01。先行本番版 `cfecea8` は2026-11-29対象日照合時点で、ETF3,152銘柄、日次推定2,771本、同日の純資産概算802本、別日参考1,368本。対象日11月25日の期間累積は1週2,265本、4・13・26週各125本、52週120本。GitHub Pagesのリリース照合、WebKit縦横、3形式の動画再生が合格。実際の初見利用者による評価は未実施。 https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46319081062

- G02-02・G02-03・G03-01・G08-01〜G08-04・G09-01・G10-01の本番証拠。公開コミット `c8d1af0` と公開JSONを照合。観測日2026-11-25、提供元照合2026-11-30 09:23 JST、新しい公表版なし、公表時刻は未確認。ファンド別補完は日次バッチで119から143銘柄に増えた。観測日の累積は1週2,270本、4・13・26週各150本、52週145本。同日の純資産概算802本、直近28日以内の別日参考1,368本。4週前比較は両日のデータがある151本。iPhone 13相当のWebKit縦横、最初の画面の両方向表示、マップ選択行と時系列への連動、本番照合に合格。44要件は台帳に維持。 https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46328243069
- G08-01・G09-02。1080p・30fps、横型40秒、縦型40秒、詳細3分。Kokoro-82Mの日本語音声付きで動画3本は合計約10.7 MB。先行リリースで再生成し、比較内容と生成条件が一致した今回の本番では検査済み動画を再利用した。新しい定時照合の初回実績、実機および初見利用者による理解度・購読意向は未確認。

### 情報源の鮮度・取得経路の見直し

- G01-02・G01-04・G01-06・G02-01〜G02-05。ECBの参照為替と米財務省の公式利回りを直接収集。円換算では観測日時点以前7日以内の公表済み観測のうち最も新しいものを使い、同日はFRBの直接参考値を優先。ETFの分配込み総収益指数の公開範囲はフローの日付から分離し、算出物だけを再配布する。台湾の公的ライセンス付き日次NAVと月次目安のファンド基本台帳を別に表示する。台帳の出表日は発行口数の観測日として扱わない。
- G02-02・G02-03・G03-01。ETFIQの米国ETF日次集計はlatestと公表一覧を照合する。基準版後の11月27日はNYSE短縮取引日で、11月26日は休場。調査時点のlatest、公表一覧、SPYの個別フローファイルはいずれも11月25日止まりで、11月27日版は供給元で未公開。運用会社別の純資産集計はライセンス付き算出値を使用し、収録された純資産の観測日範囲と日次フローの対象日を区別した。丸め率が0.01％の場合は参考範囲のみ表示し、マップの円には使わない。
- G02-05・G03-01。TickerInsideの日次ETFフローの実測取得対象日は11月11日で、履歴の定期抽出・大規模再公開は制限される。Taiwan MISの日次口数は政府開放データの対象との確認が取れず、運用会社サイト・データベンダーの元データも商用公開の許諾と検証材料がそろっていない。日次の独自推定は未掲載。別途、ETFIQが特定のSEC N-PORT届出と照合した月次額について推定日次合計との差を表示する。月次の差を日次誤差や実際の約定として表示しない。
- G08-01〜G08-04・G09-01・G09-02・G10-01。鮮度表、最新観測と休場・公表状況、実際に記録された最大48件の照合成功率を追加。データが更新された場合に限り米国・欧州の追加照合枠から全ビルドへ進む。日本・台湾および週次米国統計の収集枠と長期履歴の日次増分は別途維持する。トップに流入・流出TOP5、同一コホートによる産業・テーマの前回差、資金の符号反転、端末の登録分野を掲載する。

- G09-01・G10-01。日本財務省は週次CSVの6系列の最終期と値、CFTCは公式のTFFデータ配信日の最大観測日、台湾の2取引所は日次の観測日を照合し、対象窓の情報に更新があるときに集計を起動する。1日1回は履歴増分と定期・月次・四半期の保全枠を維持する。
- G10-01。TOP5とランキング表に同一ファンドが表示される場合も、既存の詳細分析をランキング行から開けることを確認するようブラウザ試験を更新。

- G02-01〜G02-05・G03-01・G08-01〜G08-04・G09-01・G10-01の本番証拠。公開版 `2465066` と公開JSONを照合。直近の米国取引終了日は2026-11-27。ETFIQの日次フローは両経路で2026-11-25、推定値2,771本、1営業日分を未収録。基準版のFRB米ドル／円は11月20日、FRB米国債10年と公開ETF総収益指数は11月25日。今回のECB参考換算・米財務省10年利回り・24本のETF総収益指数は11月27日。台湾の終値はTWSE 1,310件・TPEx 1,006件、投資主体別売買862件。NAVは136件が有効で、最終観測日は11月27日。ファンド別履歴補完は143→170本、累積は1週2,270→2,276、4・13・26週150→177本、52週145→172本。同日の純資産概算802本は従来と同じ。運用会社別の集計は異なる観測日を含む5,017本。初期計測ではETFIQ・ECB・米財務省は各2回中2回取得または未変更を確認。基準版は比較可能な取得成功率の系列がない。 https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46338243321
- G09-01・G10-01。73件のPython自動試験、2件のJavaScriptテストスイート、iPhone 13相当のWebKit縦横、本番の320・390・844pxでの鮮度・TOP5・詳細・お気に入り操作、MP4全3本の再生確認に合格。変更なしの実データ照合では更新判定がfalse。本番GitHub Actionsの照合専用実行では集計、動画生成、再公開が省略された。 https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46338991067

### 主要ETFの営業日速報

- G01-02・G01-04・G02-01〜G02-05・G03-01。基準版2465066の純設定・解約推定は、米国の直近終了日2026-11-27に対しETFIQの11月25日まで。暗号資産6種類について、運用会社公表の保有量の日次差を為替換算するCryptoKeyholeの無料日次表を追加した。再配布するのはCC BY 4.0の算出済み米ドル値で、運用会社の原本やNAV・受益権口数は含めない。実データ照合では54本中13本の参考値を11月27日分まで取得、35本は最新日の値を未収録、6本は利用できる観測なし。最新日の純設定推定は0本。同一ファンド・同一日の両手法の値は9本で照合できた。表示桁が0の値と未公表・対象外を区別する。[算出方法とライセンス](https://cryptokeyhole.com/methodology/#licence)
- G01-04・G02-05・G08-01。台湾店頭市場の政府開放データから債券ETF4本の11月27日分の投資主体別買い越し・売り越しを掲載する。売買の口数は取引所公表値。設定・解約推定および保有量変化とは別系列として表示する。[台湾政府データ](https://data.gov.tw/dataset/11856)
- G02-04・G08-01〜G08-04・G09-01・G10-01。トップの鮮度欄に最新日・遅延の切り替え、同日照合、銘柄詳細、出典を追加。米国取引後の追加時間帯に公開日次表を照合し、新しい日次値・同日改定、取得障害・復旧を検出する。HTTP条件付き取得と6情報源で最大24取引日分の保存版を使う。集約フローマップと動画は従来の純設定推定を使用。
- G02-05・G03-01・G11-04。BlackRock等のETF公式ページには確認可能な最新値があるが、原本を継続取得して有償商品で配信する条件は確認できていない。台湾MISの口数とNAVは、公開閲覧と商用再配信の許諾が異なる。ブラジルCVM/取引所のFundos.NETには日次設定・解約の届出があるが、無料で継続自動取得できる公式配信経路を確認できず、商用再配布を制限する民間ミラーは採用しなかった。SoSoValueのデータを使うTFTCは商用再配布の原提供者の許諾を確認できず、採用を保留。SPY、SOXX、AIQ、XLF、XLE、ITA、TLT、GLD等の最新日純設定と、分割等の調整に必要な連続した受益権口数・NAVを用いた独自推定は未収録。[台湾証券取引所利用条件](https://www.twse.com.tw/zh/terms/use.html) [Dados B3の手法](https://dadosb3.com/metodologia/etfs?lang=en) [SoSoValue配信条件](https://sosovalue.com/developer/legal/terms)

- G01-02・G01-04・G02-01〜G02-05・G03-01。台湾政府の無料開放データからTPExの日付付き発行口数（当日と前営業日）とSITCAの当日基準価額を結合し、差分口数×当日NAVで台湾ETFの純設定を独自推定。前営業日の調整後参考値が終値と異なる、口数・価格・NAVの比較に大きな段差がある、または日付がそろわない場合は推定を見送る。平日の休場を挟んで前の日付が確認できない場合も欠測にする。台湾ドル建て。米国ETFの参考値と台湾取引所の投資主体別売買とは別に掲載する。台北時間17時台に監視銘柄のNAVを追加照合する。初回実データは11月26日と27日の3本。00888（台湾ESG株）は−300万口×26.46台湾ドル＝−7,938万台湾ドル、00928（台湾店頭ESG株）は−50万口×21.54台湾ドル＝−1,077万台湾ドル、00877（中国5G関連株）は公式口数に変化なし。残りは対象日NAV未確認。[前営業日口数](https://data.gov.tw/dataset/11370) [当日口数](https://data.gov.tw/dataset/11371) [SITCA基準価額](https://data.gov.tw/dataset/11109)

- G02-01〜G02-05・G03-01・G08-01・G09-01・G10-01の本番証拠。公開コミット `b904aba` と本番JSONを照合した。米国の監視54本は、11月27日分の保有量変化の参考値13本、以前の観測のみ35本、利用可能な観測なし6本。ETFIQの最新日純設定推定は0本のまま。共通観測日の照合は9本。台湾では11月27日の独自推定3本と、台湾店頭市場の主体別売買4本を原典と照合した。Python 81件、JavaScript 2スイート、iPhone 13相当のWebKit縦横、本番Chromium 320・390・844pxの絞り込みと表示に合格。使用済み成果物316,446,950バイトと今回見積28,028,438バイトは公開上限内。[本番公開記録](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46342745665)
- G09-01・G10-01。公開後の実データ照合でCryptoKeyholeの6ページを再取得し、日次値・対象銘柄・取得状態の変更なしと判定。集計・動画生成・再公開を省いた。台湾NAVの同内容照合も実データで確認した。追加時刻での定時起動と、次の新規営業日による公開の実績は計測待ち。[照合専用実行](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46343400247)

### 無料公開の配信・集客

- G09-01・G10-01・G11-01。2026-11-30 21:17 JSTのデータ版 `e6a5749` をGitHub PagesとCloudflare Pagesで照合した。GitHub ActionsのフックをCloudflareが受理し、公開先から取得した市場データ・配信目録のJSON 15件とMP4 3件のSHA-256が一致。成果物とキャッシュは既存の無料運用上限を適用し、iPhone 13相当のWebKitの縦・横試験に合格した。[自動更新・本番実行ログ](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46416506535)
- G08-01・G09-01・G10-01・G11-01・G11-04。`gcfi/monetization.py` にCloudflare本番向けプライバシー情報、所有者が承認した楽天のテキストリンク、AdSense所有権確認用のメタタグと `ads.txt` を用意した。未設定、無効入力、原文の保持、広告配信タグを出力しないこと、データJSONの一致をローカル試験で確認した。所有者によるサイト登録・設定とAdSense審査は未実施。[設定手順](DISTRIBUTION_OPERATIONS.md#cloudflare本番の収益化設定)

- G09-01・G10-01・G11-01。Cloudflare同期パッケージを圧縮し、大容量資産を公開元からSHA-256照合付きで直接取得するようにした。2026-11-30の手動実行ではGitHub Pagesの公開が完了し、Cloudflare向けの全量複製が既存の無料運用予算で保留されたため、この転送方式を適用する。[初回実行記録](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46414522894)

- G09-01・G10-01・G11-01。GCFI専用Cloudflare PagesのGit連携向けに、同一コミットのGitHub Pages成果物を検証し転送するビルドを追加した。Cloudflareは既存の商用プレビュー機能を使って無広告・noindexで組み立てる。GitHub Pagesは既存の無料運用予算を先に確保する。日次・手動更新のCloudflare同期には当該プロジェクトのフックを利用できる。

- G09-01・G10-01。Google Search Consoleの所有権確認ファイルはコミット `9ba3ba1` の生成処理で毎回の公開成果物に含める。初回pushは台帳の未更新を検出した既存の監査で停止した。台帳を更新し、ビルド検証と公開後のHTTP取得で、所有者指定のファイル名と本文を照合する。

- G02-03〜G02-05・G08-01〜G08-04・G09-01・G10-01。ETFIQの算出済み推定を再集計し、国・産業・サブセクター・投資テーマ・個別ファンドの静的ページ、JSONとデータ定義、サイトマップ、OGP、RSS・Atom、外部埋め込みを生成する。3観測日以上と分類別の最低サンプル数を満たす対象を公開する。主画面は既存のデータ整合確認を維持する。市場の対象日と同日の動画、画像、SNS原稿を配信素材にまとめる。
- G08-01・G09-01・G10-01。iPhoneのホーム画面追加と端末保存のお気に入りに対応。画面を開いた際の更新照合と、外部リーダーへのRSS・Atom配信を整備。検索の所有確認、集約テレメトリー、広告配信および収益の実績は所有者設定後に計測する。
- G08-01・G09-01。SNS、外部埋め込み、RSS、Atomからの流入を区別できるUTMを付ける。同じ観測を再取得しただけの場合はお気に入りの更新通知を抑える。
- G10-01。共有画像の生成と検証に使う日本語フォントを、自動テストより前にインストールする。
- G11-01〜G11-04。GitHub Pagesは無広告の無料情報公開を継続。商用ホストの入力検証、非インデックスのプレビュー、審査済みリンクを表示する設定、AdSenseの確認ファイル準備、同意時だけのGA4、端末内の実測記録とCSV出力を追加した。所有者のアカウントへの操作・広告申請・契約を含まない。手順は [配信・収益測定の運用](DISTRIBUTION_OPERATIONS.md) に記録する。
- G02-03〜G02-05・G08-01〜G08-04・G09-01・G10-01の本番証拠。公開版 `4898087` を確認。観測日2026-11-25の実データから静的分析42ページ（全体1、国4、産業7、サブセクター2、テーマ8、ファンド20）、106の埋め込み、RSS・Atom各12件、SNS画像42枚・同日動画3本・投稿文4種を公開。全42ページの静的本文とJSONを照合し、本番の画面幅320・390・844pxでお気に入り、外部iframeの表示、縦型動画リンクを確認した。Python 85件、JavaScript 2スイート、iPhone 13相当WebKit縦横に合格。端末内CSV保存とPWAのオフライン案内も確認。今回の公開見積29,581,110バイトは既存容量との合算で上限以内。集客・収益実績、外部ホストでの稼働、iPhone実機でのホーム画面追加は未計測または未試験。[本番公開記録](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46367200819)

## 世界市場拡張・日英公開・集客

| ID | 状態 | 実装対象 | データソース | 実取得 | 検証 | 本番 | 課題 | 根拠 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| G12-01 | 一部 | `gcfi/world_markets.py` | ECB・Statistics Canada・World Bank・日米台既存元 | ECB月次19地域、カナダ月次2系列、WDI年次140経済を取得した。 | 原典の単位・符号・対象を照合し、ビルドで検証。 | `cc00a51` の該当公開資産を確認 | 指定市場すべての現地上場ETF・投資信託の日次公表値 | [AT-G12-01](ACCEPTANCE_TESTS.md) |
| G12-02 | 一部 | `gcfi/tpex_flows.py`,`gcfi/world_markets.py` | TPEx・SITCA・財務省ほか | 既存の台湾独自推定と公的統計を別系列で統合。 | 欠測と固有系列、日付、取得日時の試験。 | `cc00a51` の該当公開資産を確認 | 台湾以外の現地ETFでの同検証、重複上場排除の世界対応 | [AT-G12-02](ACCEPTANCE_TESTS.md) |
| G12-03 | 一部 | `web/world.mjs`,`gcfi/world_markets.py` | ETFIQ・公的統計・SEC | ETF分類と公式系列の表示を分離。 | 日付・尺度・前回差のテスト。 | `cc00a51` の該当公開資産を確認 | 十分な履歴と率の分母が無い系列、各国の投資主体比較 | [AT-G12-03](ACCEPTANCE_TESTS.md) |
| G12-04 | 一部 | `gcfi/world_site.py`,`web/world.mjs` | 各統計元・ETFIQ | 観測日・公表日・取得時刻の区分、データ範囲別表示。 | 保存済みデータと未収録を個別に表示。 | `cc00a51` の該当公開資産を確認 | 全ソースの初回公表時刻と公表遅延の自動照合 | [AT-G12-04](ACCEPTANCE_TESTS.md) |
| G12-05 | 一部 | `web/world.mjs`,`web/world.css`,`gcfi/world_site.py` | ETFIQ・公的統計 | ETF観測の4場面と日付変更を自動生成。 | iPhone相当WebKitの手順を追加。 | `cc00a51` の該当公開資産を確認 | 初見利用者による15〜30秒での理解評価 | [AT-G12-05](ACCEPTANCE_TESTS.md) |
| G12-06 | 一部 | `gcfi/world_site.py`,`web/world.mjs`,`tests/browser_check.py` | 実データと既存ダッシュボード | ダッシュボードに説明、検索、分析の導線。 | WebKitで基本操作と旧機能も検証する。 | `cc00a51` の該当公開資産を確認 | 初見ユーザーによる実地評価 | [AT-G12-06](ACCEPTANCE_TESTS.md) |
| G12-07 | 一部 | `gcfi/world_site.py`,`web/world.mjs` | 日英共通のJSON | トップ、公式統計、分析の基本機能とSEOページを日英化。 | 英語自動表示・手動切替・検索をWebKitで検証する。 | `cc00a51` の該当公開資産を確認 | 既存高度統計の全表示、全動画ナレーション、通知の完全日英化 | [AT-G12-07](ACCEPTANCE_TESTS.md) |
| G12-08 | 一部 | `gcfi/world_site.py`,`gcfi/cloudflare.py`,`gcfi/distribution.py` | 公式統計・ETFIQ | 市場の実データと既存ETFカタログで生成。 | canonical、hreflang、静的発見性を照合する。日英検索タイトル・説明・faviconの回帰確認待ち。 | `cc00a51` の該当公開資産を確認 | Google・Bing索引と実流入の継続計測 | [AT-G12-08](ACCEPTANCE_TESTS.md) |
| G12-09 | 一部 | `gcfi/distribution.py`,`gcfi/world_site.py`,`web/distribution.mjs` | ETFIQ・公的統計 | 旧配信と日本語共有を維持し英語投稿素材を生成。 | RSS/Atom ID、配信JSON、Power by GCFIを確認する。 | `cc00a51` の該当公開資産を確認 | 集客・広告の実績、英語の通知画面と計測管理 | [AT-G12-09](ACCEPTANCE_TESTS.md) |
| G12-10 | 一部 | `gcfi/video.py`,`gcfi/video_market.py`,`web/briefing.mjs`,`tests/browser_check.py` | ETFIQ・Kokoro・合成音 | 5場面29秒の縦型と計算値の字幕を生成。 | メディア検査と公開後の形式確認を行う。観測日が異なる収録版の説明表示・最新金額の非表示をWebKitで検査する。 | `cc00a51` の該当公開資産を確認 | 各SNSでの再生・視聴評価、完全英語化 | [AT-G12-10](ACCEPTANCE_TESTS.md) |
| G12-11 | 一部 | `gcfi/cloudflare.py`,`gcfi/monetization.py`,`gcfi/world_site.py` | GitHub Pages・Cloudflare Pages | 既存アカウント変数を引き継ぐ。 | 公開後に両先のハッシュを比較する。 | `cc00a51` の該当公開資産を確認 | 審査結果はGoogle側の判断待ち | [AT-G12-11](ACCEPTANCE_TESTS.md) |
| G12-12 | 一部 | `.github/workflows/update.yml`,`gcfi/audit.py` | 公開標準ランナー・Pages無料枠 | 追加要件を3台帳へ固定。 | 台帳照合・各種試験を実施する。 | `cc00a51` の該当公開資産を確認 | 本番の受入証拠を記録する | [AT-G12-12](ACCEPTANCE_TESTS.md) |

### 収録範囲と調査した代替経路

- ECB BPSは総経済・ポートフォリオ取引・ユーロ建ての対内負債純発生と対外資産純取得を別に取得する。ユーロ圏集計は加盟国系列と重複し、加算しない。国系列の参照範囲とユーロ圏域外系列の範囲は同一とは限らない。カナダはStatistics Canada表36-10-0028-01のカナダ証券と外国証券の月次純取引。公表日時をAPIから確定できない場合は空欄とする。[ECB](https://data.ecb.europa.eu/data/datasets/BPS) [Statistics Canada](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610002801)
- 年次の世界銀行WDIはIMFを含む公的原典の株式・ファンド持分の対内純流入。集計地域を国数に含めず、残高・国内上場ETFの設定額・日次価格とは区別する。最終更新日はデータセットの属性であり個々の観測の公表日には使わない。[WDI 指標と利用条件](https://data.worldbank.org/indicator/BX.PEF.TOTL.CD.WD)
- 日本は財務省の指定報告機関・週次、米国はTIC長期証券とFRB四半期、台湾はTPExの純売買と発行口数×NAV推定を独立系列で統合。主要市場のうち日々の現地上場ETF純設定を継続確認できる対象は米国上場と一部台湾上場。その他の市場は公的統計の収録状況を表示する。ETFの実取引・口数履歴・分割・重複上場の処理に必要な許諾がそろわない場合は日次フローを掲載しない。
- 香港の取引所再配布データはデータ製品とベンダー許諾を要する。日本のJPXでも対象の商用再配布権を確定していない。豪州ABSは四半期の金融勘定表13を自動取得して、総ポートフォリオ資産（符号を変換）と負債の純取引を掲載する。英国ONSでは公式カタログを取得できたが、安定したCSV経路を確認できずWDI年次を使用する。中国、香港、韓国、インド、シンガポール、スイス、ブラジル、中東ではWDI年次の個別収録を表示し、ローカル市場ETFを代替したかのように表示しない。日次口数の公表許諾・履歴・NAV・分割の同時確認は継続対象。[HKEXデータ許諾](https://www.hkex.com.hk/Global/Exchange/FAQ/Market-Data/Getting-Market-Data?sc_lang=en) [JPX利用条件](https://www.jpx.co.jp/english/term-of-use/index.html) [ONS国際収支](https://www.ons.gov.uk/economy/nationalaccounts/balanceofpayments/datasets/balanceofpayments) [ABS国際収支](https://www.abs.gov.au/statistics/economy/international-trade/balance-payments-and-international-investment-position-australia/latest-release)

- G12-01〜G12-05。欧州の現地籍ファンドをECB IVFの純発行で追加。月次・四半期でETF、株式・債券、ヘッジファンド、ファンド全体を分ける。ユーロ圏と個別国、ファンド全体と部分分類には重複があり、上場取引所とファンド籍も別に表示する。実取得でIVF 103系列、欧州籍ETFの月次は7か国とユーロ圏、四半期は8か国とユーロ圏。2026年9月のユーロ圏ETF純発行は約325億ユーロ。ブラジル中銀の月次ポートフォリオ証券対内・対外2系列を取得し、10月の対内純額88.32億米ドルを公表系列と照合。台湾のETF推定と主体別売買は銘柄・観測日ごとに90件まで保持する。地理図はNatural Earth公開データを軽量化し、未確認の移動経路を描かない。[ECB IVF](https://data.ecb.europa.eu/data/datasets/IVF) [ブラジル中銀](https://opendata.bcb.gov.br/dataset/22924-portfolio-investment---net-incurrence-of-liabilities---monthly---net) [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/)
- G12-06〜G12-09。日英の銘柄履歴、株式への推定配分、研究の標本数・信頼区間・失敗例、英語RSS・Atom・お気に入り・掲載済み観測の更新確認を追加。Cloudflare本番の任意の `GCFI_GA4_MEASUREMENT_ID` が設定され、閲覧者が同意した場合に集計できる。アカウント連携と実際の流入・索引・再訪の数値は未確認。英語字幕を全動画に添付し、日本語ナレーションを維持する。
- ブラジルCVMの日次報告はブラジルの投資信託で申込・解約を含む候補。ETF専用書類の対象・同一ファンドのクラス重複・遅延改訂とライセンスの付与を確定するため、この公開版ではブラジル中銀の月次証券フローを先に採用した。[CVM日次集計](https://dados.cvm.gov.br/dataset/fi-doc-inf_diario) [CVMファンド分類](https://dados.cvm.gov.br/dataset/fi-cad)

- G12-07・G12-11・G12-12。言語指定付きの既存URLを引き継ぐ。公開相当の実データで、Cloudflareの同期アーカイブは12,158,408から5,361,108バイトへ縮小した。大きい公開ファイルは10並列までで個別に取得し、SHA-256と長さを照合する。429が `Retry-After` を指定したときはその制限を守る。既存のGitHub成果物上限は450,000,000バイト。

### 世界市場版の本番受入証拠

- 2026-12-01 JST、GitHub PagesとCloudflare Pagesの各URLから `cc00a51` の同一データ版を再取得した。303系列、観測を収録した141の国・地域、収録状況を表示する142市場。市場・ファンド・鮮度等のJSONと地理データ、MP4、英語字幕を含む10資産のSHA-256が一致。公開データにはECBの証券投資・ファンド純発行、カナダ、豪州、ブラジル、日米台、WDIを収録した。[本番JSON](https://global-capital-flow-intelligence.pages.dev/world-markets.json)
- 日英トップ、地理図、分析・ウォッチリスト、日英RSS・Atomを本番確認。Cloudflareを正規URLとする151件のサイトマップ、埋め込みの帰属表示、GitHub PagesのSearch Console確認ファイルを照合した。CloudflareのAdSense確認タグと `ads.txt` を保持し、広告配信タグの不在を確認した。
- Python 100件、JavaScript 2スイート、iPhone 13相当のWebKit縦横に合格した。公開済みの縦型MP4を `ffprobe` で1080×1920・30fps・29秒・音声付きと確認。英語字幕の時刻、最後の案内、日英配信ページと照合した。公開後の旧トップ用検査を日英トップと既存分析の両方に対応させ、成果物を再生成せず再検証・再同期できる手動入口を追加した。[ビルド・端末試験](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46532088720)
- 韓国KRX・インドNSE・シンガポールSGXは商用再配布に適用されるデータ提供条件を確認。スイスSNBの統計サイトは一般の利用案内が非商用を対象とする。中国SSEの設定・解約様式、香港統計局の国際収支API、サウジ中銀月報も調査し、既存WDIと重複しない対象、再配布条件、機械読取での単位の確認を継続する。[KRX](https://openapi.krx.co.kr/contents/OPP/DATA/OPPDATA003.jsp) [NSE](https://www.nseindia.com/static/market-data/nse-data-policy) [SGX](https://www.datadirect.sgx.com/Market-Data-Policy) [SNB](https://data.snb.ch/en) [SSE](https://www.sse.com.cn/market/publicdata/) [香港統計局](https://www.censtatd.gov.hk/en/API.html) [サウジ中銀](https://www.sama.gov.sa/en-US/Statistics/Pages/MonthlyStatistics.aspx)

## G13 世界資金フロー情報基盤

| ID | 実装状況 | 実装対象ファイル | データソース | 実データ取得結果 | 検証結果 | 本番稼働状況 | 未解決課題 | 完了判定の根拠 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| G13-01 | 一部 | `gcfi/world_markets.py` | ECB BPS、香港統計局、豪ABS、カナダ統計局、ブラジル中銀、世界銀行 | ECB総額・持分160系列、債務80系列、香港12系列を実取得 | 頻度、符号、単位、原典を照合 | 両公開先の照合対象 | 世界同一定義の日次現地統計・投信・投資主体・相手国の未取得分 | 頻度・定義単位で範囲を表示し欠測を保持 |
| G13-02 | 一部 | `web/world.mjs` `web/market-measure.mjs` | world-markets.json | 変更前の月次は収録20市場で表示1、四半期は収録・表示とも1 | 各系列の最新、同日、画面の件数を回帰対象化 | 本番JSONと画面の一致を検証対象化 | 各本番で同じ版の確認 | 同一範囲で市場・系列・観測・最新日・表示数を照合 |
| G13-03 | 一部 | `gcfi/world_markets.py` `web/world.mjs` | ECB BPS、券種別ETF推定、世界銀行同年GDP | 年次株式投資と名目GDPを同年・同じ米ドル建てで接合 | 加算せず方向・券種・集計範囲を分離 | 比較パネルを公開対象化 | 相手国経路、市場時価総額比、全市場の資産別カバー | 比率の出典と各統計の集計単位を照合 |
| G13-04 | 一部 | `gcfi/flow_price.py` `web/world.mjs` | ETFIQ許諾済みフロー推定と総収益指数 | 同一ファンド・同一営業日の一致分を採用 | 象限、ゼロ・欠測、継続、先行方向を検証対象化 | 分析ターミナルを公開対象化 | 国・産業・個別株の同時系列拡張 | 同日接合と前20日の基準を再計算できる |
| G13-05 | 一部 | `gcfi/flow_price.py` `gcfi/reports.py` | ETFIQ、SPY総収益指数 | 逆方向の事例と同じ保有窓のSPYを接合 | 翌営業日、重複排除、欠測、低標本を検証対象化 | 各地の分析ターミナルを公開対象化 | 公表時刻、約定価格、費用、独立期間を含む有効性判定は別系統 | 記述統計として標本と限界を表示 |
| G13-06 | 一部 | `web/market-measure.mjs` `web/world.mjs` | 公式系列、FRB H.10、世界銀行 | 観測日近傍の公開FXを使用 | 未来のレート・単位差・欠測・期間穴を検証対象化 | 世界各国のパネルを公開対象化 | 日次ETFと個別株、価格の複数系列比較 | 同定義内で比較しFX不在は空欄 |
| G13-07 | 一部 | `gcfi/world_site.py` `web/world.mjs` `web/world.css` | 実測公的系列、ETF推定・総収益指数 | 既存地図とアニメーションに4象限散布図を統合 | iPhone相当の既存試験対象を拡張 | 日英両画面を公開対象化 | 初見ユーザー調査、追加図の操作と独自視点 | 既存導線の退行とモバイル操作を確認 |
| G13-08 | 一部 | `gcfi/world_markets.py` `gcfi/cloudflare.py` | 公的統計、既存収集、配信成果物 | 最新観測とAPI取得時刻を分離 | 失敗時の保存済み系列と無料容量制御を維持 | 自動更新経路を維持 | 原典が露出しない公表時刻と改定、全情報源別監視 | 不明な公表日を補完せず、制約を監査可能 |
| G13-09 | 一部 | `gcfi/video.py` `gcfi/world_site.py` | 実データの既存SNS版 | 既存動画と英語字幕を継承 | 既存動画検査を維持 | 既存導線を保持 | 市場・国・産業・資産別及び英語音声の完全自動生成 | 実データ変更を確認して映像を公開 |
| G13-10 | 一部 | `gcfi/world_site.py` `web/world.mjs` | 日英共通の公的系列と分析JSON | 新規比較・象限パネルは同一ソース | 日英表示を対照対象化 | 日英トップ・分析を公開対象化 | 旧詳細、字幕以外の英語音声とすべての配信 | 同じ操作と観測を双方で検証 |
| G13-11 | 一部 | `gcfi/audit.py` `gcfi/live_check.py` `.github/workflows/update.yml` | GitHub Pages、Cloudflare Pages | 署名付き公開コミット、同一成果物を照合対象化 | G13固定IDと既存台帳を監査 | 既存の認証・同意・広告設定に変更なし | 両公開先の版照合と全G13受入 | 実行ログ、画面、公開版を相互に照合 |

### 調査した代替の利用範囲

ECB BPSの四半期は月次を積み上げず公式Q系列を取得した。香港は統計局国際収支表315-37004の再利用条件とHKD単位を確認した。UK ONSのHHZDは資産と負債の差のため対内一覧には混ぜない。試行したIMF公開経路は404、Eurostatの無絞り込み経路は413だった。Censtatd・ECBの公表日を各観測のAPIが返さない場合、取得日時と別に欠測で示す。 [ECB BPS](https://data.ecb.europa.eu/data/datasets/BPS) [香港国際収支](https://www.censtatd.gov.hk/en/web_table.html?id=315-37004) [香港統計局の利用条件](https://www.censtatd.gov.hk/en/page_31.html) [ONS HHZD](https://www.ons.gov.uk/economy/nationalaccounts/balanceofpayments/timeseries/hhzd/pnbp) [世界銀行GDP](https://data.worldbank.org/indicator/NY.GDP.MKTP.CD) [FRB H.10](https://www.federalreserve.gov/releases/h10/)

### 実データによる公開前の照合

対象は対内の証券投資総額で、ユーロ圏集計と米国長期証券の別定義を除く。表示件数は新仕様の「各市場の最新」で数えた。同一日を指定した場合、月次2026-09-30は18市場、四半期2026-06-30は23市場だった。

| 頻度 | 収録市場・系列 | 有効観測 | 最新観測日 | 初期表示の対象市場 |
| --- | --- | --- | --- | --- |
| 月次 | 20 → 20 | 735 → 1,629 | 2026-10-31 → 2026-10-31 | 1 → 20 |
| 四半期 | 1 → 23 | 42 → 630 | 2026-06-30 → 2026-06-30 | 1 → 23 |

- 国際収支・ファンド・投資主体を含む世界市場カタログはローカル実データで572系列。米国TICの相手地域は米国の報告系列に保持し、相手地域自身の市場全体データとは数えない。日本の中長期債・短期債を週次の別系列で追加し、米国MMFは純設定と月末純資産を別タブにした。
- ETFIQの2026-11-27版では24本・7,337ファンド営業日を総収益指数と照合した。SOXXの一致は401日。流入かつ下落の後の5営業日標本は40件、流出かつ上昇の後は45件。翌取引日の終値相当を比較起点とする記述統計で、約定成績・売買推奨には使用しない。
- ECB・香港・ブラジルは平日11:17 UTCに直近4観測の公開版との差を確認する。更新の有無は取得日時を除いた値・観測日・暫定フラグで判定する。既存の市場・ETF・定期公開の動作を引き継ぐ。

### 英国・日本の公式統計と公開ビルドの復旧

- 英ONSの時系列JSONはHTTP 403だった。公式統計公報のダウンロード可能なExcel表Jを確認し、金融勘定の対内・対外、総額・株式・債務証券を1997年からの四半期・年次12系列として取得した。2026年4–6月の対内総額386億9,400万ポンドは表J.2と一致。資料の公表日と観測ごとの初回公表日時は別に保持する。 [ONS統計公報の表](https://www.ons.gov.uk/economy/nationalaccounts/balanceofpayments/datasets/balanceofpaymentsstatisticalbulletintables) [英国Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/)
- 日本の国際収支表6pi-1から対内・対外と総額・株式・債務を取得。1996年からの月次・年次を保持する。四半期は公式月次が3件揃うときだけ合計し、2026年7–9月は対外8151億円と対内−7兆4047億円の差が財務省の四半期金融収支表の証券投資と一致した。6pi-2では預金取扱機関、一般政府、保険、運用会社など7投資主体の月次系列を統合した。従来の指定報告機関の週次統計とは別系列。 [財務省6pi](https://www.mof.go.jp/english/policy/international_policy/reference/balance_of_payments/ebppi.htm) [財務省四半期表](https://www.mof.go.jp/policy/international_policy/reference/balance_of_payments/bpnet.htm)
- 先行ビルドで複数通貨のFRED CSVが接続タイムアウトして公開を停止した。従来の取得キーを維持し、香港ドルを独立取得にした。香港ドルはFRB H.10を優先し、障害時は同日のECB USD/EURとHKD/EURから算出する。FRED共通系列は検証済み公開履歴までフォールバックし、観測日と元の取得日時を保持する。 [先行ビルド](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46571747743)

### カナダ四半期・豪州の公表直後取得とモバイル試験

- カナダ統計局の四半期金融勘定を照合。全相手国の対内・対外、株式と債券の6系列と、米国・英国・日本の相手国別6系列を追加した。2026年7–9月の対内全体は239億7,300万カナダドル。相手国別は別タブで表示する。 [カナダ統計局表36-10-0472-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610047201)
- 豪ABSの2026年7–9月版は2026-12-01 00:30 UTC公表。配信目録を更新し、対内436億4,200万豪ドルを原表で確認した。豪州の四半期公表月にはシドニー11:30の直後をカバーする追加照合を行い、未更新なら再集計を要求しない。 [ABS観測版](https://www.abs.gov.au/statistics/economy/international-trade/balance-payments-and-international-investment-position-australia/sep-2026)
- iPhone WebKitで観測・比較操作を追加した際、HTTPのローカル検査環境で画面遷移とService Worker再登録が競合した。配信ページのオフライン登録をHTTPSの読込完了後に行い、登録済みの場合は再利用する。データのネットワーク取得と端末のお気に入りは従来どおり。 [再現ログ](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46572916354)

### 公開後の実測（df57616、2026-12-01 04:14:47 UTC）

対内証券投資総額のみを対象とし、ユーロ圏集計と米国TICの長期証券など別指標を除外した。発行・公表版が異なる市場を最新順の一日だけで除外する問題を修正し、共通観測日も選べる。

| 頻度 | 比較可能市場・系列 | 有効観測 | 最新観測日 | 初期画面の市場数 |
| --- | --- | --- | --- | --- |
| 月次 | 20・20 → 21・21 | 735 → 1,998 | 2026-10-31 → 2026-10-31 | 1 → 21 |
| 四半期 | 1・1 → 26・26 | 42 → 1,055 | 2026-06-30 → 2026-09-30 | 1 → 26 |

- 両公開先のブラウザー表示で月次2026-09-30は19市場、四半期2026-06-30は26市場。各市場の最新と共通観測日のカード件数を公開JSONと照合した。サイト全体では621系列。ETFと総収益指数の照合は24本、7,337ファンド営業日、SOXXは401日。
- Python 106件・JavaScript 10件、Mac/iPhoneのSafariエンジンに相当するWebKitのiPhone 13縦横、成果物検証、公開試験に合格。両公開先で観測・分析・字幕等11資産と縦型MP4の完全一致を確認。CloudflareのGA4 ID、同意設定、AdSense所有権タグ・ads.txt、GitHub PagesのSearch Console確認ファイルを照合。GAの同意試験は送信先をテスト内で置換し、公開の集計に算入していない。 [Actions](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46573814855) [Cloudflare観測JSON](https://global-capital-flow-intelligence.pages.dev/world-markets.json) [分析画面](https://global-capital-flow-intelligence.pages.dev/analysis/#flow-price-panel)
- Cloudflareの元のGit連携は公開に成功した。同じ版でDeploy HookがHTTP 304を返した場合のみ、両公開先のコミットと版の生成時刻で再デプロイ不要を確認する。新設の公的統計確認枠で新規リリースがある場合は無料枠内でCloudflareも同期対象にする。新しいcron枠の初回自動起動は未観測。

## G14 初見利用者向けの地域・資産フロー

| ID | 実装状況 | 実装対象ファイル | データソース | 実データ取得結果 | 検証結果 | 本番稼働状況 | 未解決課題 | 完了判定の根拠 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| G14-01 | 一部 | `gcfi/rotation_site.py` `web/rotation-ui.mjs` | ETFIQ、財務省・日本銀行、カナダ統計局 | 2026-11-27までの5営業日で国債ETFの推定純流入27.87億米ドル、暗号資産ETFの推定純流出25.35億米ドル | 3場面、再生、停止、軽減設定を検査 | 日英トップを公開対象化 | 5秒理解の初見利用者評価 | 初期HTMLだけで日本語・英語の主な方向が読める |
| G14-02 | 一部 | `gcfi/rotation.py` `web/rotation-ui.mjs` | 財務省の速報表VI・VII、カナダ統計局36-10-0472 | 日本の2026年9月速報に基づく相手地域14件、相手国52件。カナダ2026年7〜9月の6件 | 買い越し・売り越し、相手不明の分岐を検査 | 日英の地域画面を公開対象化 | 週次やETFの相手先は収録外、最終保有者・送金経路も不明 | 公表上の相手先と純取引を表示 |
| G14-03 | 一部 | `gcfi/rotation.py` `web/rotation-ui.mjs` | ETFIQ、日銀・財務省、ECB、SEC Form N-MFP | ETF8区分、日欧各2区分、米国MMF3分類 | 5取引日の各日が存在し同じ銘柄で前週差を計算 | 日英の資産画面を公開対象化 | 同じ取引主体の資産間移動と米欧日統一分類は未確認 | 日次・5営業日・月次を独立表示し欠測は空欄 |
| G14-04 | 一部 | `gcfi/world_site.py` `web/world.css` `web/rotation-ui.mjs` | 既存のETF検索、公的市場、分類 | 日英の本編と専用画面を生成 | iPhone相当の新しい操作を追加 | 本番導線を監視対象化 | 人による理解度・読みやすさの評価 | ランキング、出典、既存詳細が操作できる |
| G14-05 | 一部 | `gcfi/rotation.py` `gcfi/world_markets.py` | 日本・カナダ公的相手国統計、ECBファンド発行 | 日本の月次速報をPDFから取得し、有効な相手区分のみ採用 | 年月、単位、12列、対象方向を照合 | 既存ビルドの定期更新で反映 | 一部市場の現地上場ETF、相手国の履歴・頻度 | 別地域と通貨を合計せず個別の出典に接続 |
| G14-06 | 一部 | `gcfi/world_site.py` `gcfi/live_check.py` `tests/browser_check.py` | 公開成果物と更新ワークフロー | 既存版と新規JSONを照合対象化 | 固定要件・単体とiPhone相当を確認 | 既存2サイトの公開と照合を実行 | 新版の両公開先を確認 | 同一のコミットとデータ・操作を検査 |

[財務省の相手国速報](https://www.mof.go.jp/policy/international_policy/reference/balance_of_payments/preliminary/bppi202609.pdf) [カナダ統計局の四半期金融勘定](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610047201)

日英のダイジェストは、同じ実データから24秒・1920×1080・30fpsのMP4も生成する。表示に使う観測日・金額・銘柄が一致する版はハッシュを照合してメディアを再利用する。トップでは軽量な無音のアニメーションが自動再生し、動画ファイルは利用者が展開して再生・保存できる。

### G14 公開後の確認

公開版 `c186ca3` は両サイトで同じ2026-12-01 05:06:20 UTCの成果物を配信。資産・地域データ、既存の市場統計と分析を含む8資産がバイト単位で一致した。両公開先で日英トップ、相手先付きと相手先不明の切り替え、8資産、詳細ページを操作した。Cloudflareでは「すべて表示」、カナダ四半期、週次の接続なしを追加照合した。公開された日英MP4は24秒、1080p、30fps。

ActionsのPython 110件、JavaScript 10件、iPhone 13 WebKit縦横、GitHub Pages公開検査とCloudflare Pagesデプロイに合格。320px幅でも日英トップと両専用画面に横スクロールは発生しなかった。Search Console、GA4とAdSense所有権の公開設定を確認。初見利用者による5秒での理解度は未測定。 [Actions](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46580174052) [本番](https://global-capital-flow-intelligence.pages.dev/) [公開データ](https://global-capital-flow-intelligence.pages.dev/flow-rotation.json)

## G15 動的マップの復元と世界市場の拡張

| ID | 実装状況 | 実装ファイル | データソース | 実データ取得 | 検証結果 | 本番稼働 | 未解決課題 | 判定根拠 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| G15-01 | 完了 | `gcfi/atlas_site.py`、`web/atlas.mjs`、`web/etf-overview.mjs` | ETFIQ・既存保有明細 | 実データで円・日付を描画 | 日英・iPhone縦横と320pxの操作を確認 | 両Pagesで動作（d0fd354） | なし | 円・分類・日付・再生・ランキングと時系列の連動。[GitHub Actionsの本番試験](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46667147788) |
| G15-02 | 完了 | `gcfi/world_site.py`、`web/world.mjs` | ETFIQ・各公的統計 | 同一公開データを利用 | 日英の順序、既存分析と動画への導線を照合 | 両本番で動作（7e87aee） | なし | [本番検査](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46617717574) |
| G15-03 | 一部 | `gcfi/data.py`、`gcfi/world_markets.py`、`gcfi/rotation.py`、`web/rotation-ui.mjs` | 米財務省TIC、ECB、財務省、カナダ統計局 | ECB固定構成21か国・相手先19、TIC取引・残高・公表評価変動 | 観測定義と方向を別検査 | 両本番で動作（7e87aee） | 未収録市場・相手先の継続調査 | 残高の接続は無方向。評価額は棒グラフ |
| G15-04 | 一部 | `gcfi/rotation.py`、`gcfi/world_markets.py`、`web/rotation-ui.mjs` | ETFIQ・SEC・ECB・財務省・OECD | OECD共通基準の四半期46市場・月次韓国、日次週次ETF、月次MMF・欧州投信・日本証券投資、台湾中銀四半期・台湾店頭ETF | AUMがある部分標本の率を区別。台湾中銀Q3の対内−56.62億米ドルと対外＋135.20億米ドルを原表で照合 | 両本番で動作（7e87aee） | 同一定義の月次50・四半期100、現地日次 | IMF PIPは商用再配布に書面許諾が必要。相手先付き取引と横断比較を分離 |
| G15-05 | 一部 | `gcfi/patterns.py`、`gcfi/flow_price.py`、`gcfi/reports.py` | ETFIQの使用条件に沿う収益指数 | 本番でETF517本・20,418組を結合 | 6条件を6期間で記述検証し、欠測と重複保有窓を除外 | 両本番で動作（7e87aee） | 海外指数・個別株、MMFと海外投資主体の時間整合、複合条件の独立評価 | 取得本数と価格・フロー結合数を分け、標本不足と記述統計の限界を表示 |
| G15-06 | 一部 | `web/atlas.mjs`、`gcfi/atlas_site.py` | 公開可能なETF組入明細 | 既存の推定配分をマップに連結 | 推定ラベルと詳細導線を検査 | 両本番で動作（7e87aee） | 企業の世界横断分類・日本取扱の範囲 | 既存の保有明細がある対象のみ |
| G15-07 | 一部 | `gcfi/rotation.py`、`web/rotation-ui.mjs`、`web/atlas.mjs` | 各元系列の公表履歴 | 取得済みの観測から最大18回の再生用フレームを生成 | 対象期間とモバイルの操作を検査 | 両本番で動作（7e87aee） | 指定可能な履歴の拡大 | 欠測は欠測として保持 |
| G15-08 | 一部 | `AGENTS.md`、`gcfi/live_check.py`、`tests/browser_check.py` | 両公開版・CI | 公開時の実データを照合 | CIおよび日英WebKitの回帰検査 | 両本番で動作（7e87aee） | 初見利用者テストと320px限定の修正版公開 | 既存版比較と公開アセットの検査 |

G15の四半期表示は収録拡充により初期36件を超える。受入試験では利用者と同じ「さらに表示」を操作し、選択した同一四半期のドイツと香港を比較する。初回CIで検出されたページ分割を試験手順に反映した。

版 `2791263` をCloudflare Pages / GitHub Pagesで照合。両サイトで生成時刻は 2026-12-01 09:21:16 UTC、観測と分析JSON、描画コード、日英動画など13資産が同一。対内証券投資の月次22市場・2,076観測（最新は2026年10月）、四半期51市場・1,705観測（最新は2026年Q3）。OECDの同一定義・米ドル建てでは2026年Q1に46市場、Q2に45市場を比較できる。米国ETFフローと総収益指数は517本・20,418組を結合。112件のPython試験、10件のJavaScript試験とiPhone相当の日英縦横に合格。 [Actions](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46614674360)

台湾中銀の四半期原表を取得し、証券投資の対内・対外と株式・債券の内訳を導入。台湾の最新営業日のNAVが揃わない場合、取得済み推計の観測日と取引データの最終日を別々に表示する。代替のEurostat月次APIは限定照会でもHTTP 413の非同期応答となり追加収録を保留した。BISの銀行越境ポジションは銀行部門の残高系列として別指標に相当する。 [台湾中銀原表](https://www.cbc.gov.tw/public/data/EBOOKXLS/169_BP02_A4L.pdf) [台湾中銀データ利用条件](https://www.cbc.gov.tw/en/cp-958-40419-F8209-2.html)

### G15 本番確認（7e87aee）

両公開先のリビジョンと生成時刻（2026-12-01 09:36:58 UTC）、主要データ・描画コード・日英MP4の13資産を照合した。Python 114件、JavaScript 10件、iPhone 13相当のWebKit縦横、GitHub Pages公開検査に合格。Cloudflareで既存の計測・広告確認、GitHub PagesでSearch Console確認ファイルを照合した。 [Actions](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46617717574) [Cloudflare Pages](https://global-capital-flow-intelligence.pages.dev/) [GitHub Pages](https://mike05102.github.io/global-capital-flow-intelligence/)

対内証券投資は月次21→22市場・2,076観測（最新は2026年10月）、四半期26→52市場・1,713観測（最新は2026年Q3）。OECDの同一定義・米ドル建ては2026年Q1で46市場、Q2で45市場。相手先付き取引は米財務省TICが2026年9月の31相手先・62方向別観測、ECBが2026年Q2の19相手先。台湾ETFは基準価額と口数の揃った11月30日の3銘柄を表示し、12月1日の取引データの日付と区別する。 [世界統計](https://global-capital-flow-intelligence.pages.dev/world-markets.json) [地域・資産](https://global-capital-flow-intelligence.pages.dev/flow-rotation.json)

追加の320px英語試験で、評価額と台湾ETFの長い選択肢が表示幅を超えることを検出した。選択欄を収める修正を日英の320px WebKitで再検証した。公開枠の上限450 MBは維持し、次の既存公式更新枠で未反映のコードがある場合はブラウザー試験と公開を自動再試行する。修正版の公開は未確認。

## G16 金融端末の表示と操作

| ID | 実装状況 | 実装ファイル | データソース | 実データ取得 | 検証結果 | 本番稼働 | 未解決課題 | 判定根拠 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| G16-01 | 完了 | `web/terminal.css`、`gcfi/terminal_site.py`、`web/fund-directory.mjs` | ETFIQ公表フローと許諾済み総収益指数、台湾の公表価格・NAV | 米国・台湾上場ETFと市場別観測日 | 承認画像と新旧のiPhone相当表示を目視比較。日本語390pxの全体表示行が1から5 | 両Pagesで動作（9ffcc9b） | なし | 左右の流入出、地域・資産のゼロ基準、日英多列表示。[両本番への同期記録](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46747534686) |
| G16-02 | 一部 | `gcfi/fund_directory.py`、`web/fund-directory.mjs` | ETFIQ、SEC、TWSE、TPEx、SITCA | 米国3,164、台湾証券取引所218、台湾店頭市場110。総収益指数517、終値履歴323、NAV196 | 全収録銘柄のIDと、日次フロー、台湾終値とNAVを公開原データに照合 | 両Pagesで動作（d0fd354） | 米国の配布許諾済み終値・NAVと一部の日本語説明が未収録 | 指数、価格、純資産の根拠を表示 |
| G16-03 | 一部 | `web/fund-directory-model.mjs`、`tests/fund-directory.test.mjs` | 各市場の観測履歴 | 完全な営業日を満たす期間を算出 | 欠測、ゼロ、任意期間、通貨別順位、検索・絞り込み・お気に入りを検査 | 両Pagesで動作（d0fd354） | 長期履歴の不足銘柄 | 欠測日を積算に使用しない |
| G16-04 | 完了 | `gcfi/world_site.py`、`gcfi/terminal_site.py` | 日次ETF推定 | 符号別の観測額を集計 | ホームの三指標を日次集計に照合。320pxとPCで日英の全9導線を操作 | 両Pagesで動作（9ffcc9b） | なし | 集計対象、観測日、推定の表示と、三指標の一致。[GitHub Actionsの本番試験](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46667147788) |
| G16-05 | 完了 | `tests/browser_check.py`、`tests/browser_directory.py` | 実データ公開版 | 既存の分析と分離して追加 | 日英の六幅、検索・タップと、iPhone相当縦横の既存機能を回帰検査 | 両Pagesで動作（9ffcc9b） | なし | 旧マップ、地域・資産、世界統計、分析517本、日英動画、72枚の比較画像。[GitHub Actionsの本番試験](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46667147788) |
| G16-06 | 完了 | `gcfi/live_check.py`、`gcfi/audit.py` | GitHub Actions、両Pages | 既存の無料パイプラインを利用 | 変更前後72枚、主要データ・表示アセット13点、GA4・AdSense・検索確認を照合 | 両Pagesで動作（9ffcc9b） | なし | 両Pagesの同一リビジョンと生成日時、127件の自動テスト、既存無料枠停止条件。[GitHub Actionsの本番試験](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46667147788) |
| G16-07 | 一部 | `gcfi/etf_source.py`、`gcfi/probe_etf.py`、`gcfi/fund_directory.py`、`gcfi/fresh_sources.py`、`web/fund-directory-model.mjs` | ETFIQ、CryptoKeyhole、米財務省、ブラジル中銀 | 優先8本の総収益指数11月30日、米国債・PTAX 12月1日、ETH指数11月30日 | ETFIQ優先8本の純設定は11月27日まで。IBITに独立推定11月30日。個別ファンド・JSON・CSV・日付指定を照合 | 両Pages `a34e76c` | SPY、QQQ、SOXX、SMH、IHI、GLD、TLTの適格な独立日次フロー。IBIT 12月1日分 | 許諾済みデータのみを保持し、価格日付をフローから分離 |
| G16-08 | 一部 | `gcfi/tpex_flows.py`、`gcfi/taiwan.py`、`gcfi/world_markets.py`、`gcfi/release_windows.py` | 台湾店頭市場、SITCA、台湾証券取引所 | 11月30日103本、12月1日3本の推定を公式の連続口数・同日NAVから再現 | 11月30日の本番収録3→106本。12月1日の台湾株・ETFの終値1,310行と1,008行、TPEx主体別889行を確認 | 両Pages `a34e76c` | 台湾以外の現地口数、分割・分配日の公式調整係数が適格な日次データで未収録 | 補完対象日、比較日、取引所の典拠、取得日時を保持。欠測と観測されたゼロを区別 |
| G16-09 | 一部 | `gcfi/market_calendar.py`、`gcfi/source_health.py`、`gcfi/world_site.py`、`.github/workflows/update.yml` | NYSE、ETFIQ、ブラジル中銀、米財務省、台湾の公的統計 | 開場・短縮取引・取引終了からの遅延を別管理 | 本番生成時の最新NYSE営業日は12月1日。最初の未収録営業日11月30日の取引終了から25.74時間、24時間目標は未達 | 両Pages `a34e76c` | 全主要ETFのフロー24時間目標および世界の市場別営業日の網羅 | 休場・公表未確認・取り逃し・取得障害を区別。GCFI生成時刻は公表日時に流用しない |
| G16-10 | 一部 | `gcfi/independent_flows.py` | ETFIQ、CryptoKeyhole、運用会社・取引所の公表資料 | 優先25本中23本に外部観測、12月1日対象は0本 | 最新営業日と対象日を照合。公開可能な米国の日次口数・NAV独自算出0本 | 両Pages `411e61b` | 優先25本の日次口数・NAVの適格な組み合わせ | 基準版 `a34e76c` から米国独自算出0→0、収録済みの外部依存は23/23 |
| G16-11 | 一部 | `gcfi/unit_flows.py`、`gcfi/tpex_flows.py`、`gcfi/world_markets.py`、`tests/test_unit_flows.py` | TPEx、SITCA、ETFIQ | 11月30日は累計106本、12月1日は3本。12月1日00877は−500,000口×26.04 TWD | 通貨と観測日を照合。分割係数、未知の異常、原典改訂と初回取得保持を単体検査 | 両Pages `411e61b` | 実市場の許諾済み分割係数、取引カレンダーに基づく休場明け補完、ETFIQ比較標本0件 | 実データで推定を再計算。誤差は欠測 |
| G16-12 | 一部 | `gcfi/probe_etf.py`、`gcfi/world_markets.py`、`gcfi/independent_flows.py`、`tests/browser_check.py` | TPEx、SITCA、ECB、FRB | TPExの海外投資家日次純売買108銘柄、台湾店頭市場の投資主体別売買金額3系列。ECBの公式ETF発行・解約・金融取引・残高75系列。FRBの資産側取引1系列を開発環境で取得 | ECBは2026-09-30、月次・四半期とも7カ国とユーロ圏を同一期間で照合。FRBは開発環境で2026-06-30まで検算 | 両Pages `411e61b` で台湾・ECBを確認。FRBは本番0系列 | 台湾以外での銘柄別独自日次推定、全市場24時間公開目標、FRBの本番取得タイムアウト | ETF発行・資産側取引・二次市場純売買を別に収録 |
| G16-13 | 一部 | `web/japan-links.mjs`、`web/fund-directory.mjs`、`web/fund-directory-model.mjs`、`gcfi/directory_release.py` | JPX、東京エレクトロン、既存の証券会社掲載判定、ETFIQ | 現行の米国ETFデータで8本に国内関連商品の対応。楽天の公開一覧10本、マネックスの保存済み資料4本 | 最新観測日に限定した流入・流出、平常比と連続営業日の反転を検査。現行実データでWebKit日本語320px・英語390pxに合格 | 公開待ち | 無料の成果物保存枠、国内商品の追加対応 | 現行版と一致する成果物から指定の静的ファイルのみ更新し、出典と取得日時を明記する |

前回の幅320px英語フィルター修正 `79ca612` は無料枠が空いた後の手動再実行で公開した。両Pagesで同じ生成時刻 2026-12-01 14:03:07 UTC を確認済み。G16の一覧とナビゲーションは既存の動的マップとは独立した追加である。 [前回修正版の実行記録](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46662195347)

市場別に観測の最終日が異なるため、任意期間の終了日が対象市場の収録最終日を超える場合、期間累計と騰落率は欠測として表示する。実データの日次照合に加え、期間の末尾が未収録の場合を単体試験に追加した。

ファンド一覧の公開検査は標準ライブラリーのみで実行する。初回の `373a9bb` は検査時に生成専用ライブラリーを読み込み、GitHub Pages公開後の検査で止まった。依存を生成処理へ移した `d0fd354` で新規ビルドから公開まで再実行し、両Pagesで同じ生成日時 2026-12-01 14:28:54 UTC と主要13ファイルの一致を確認した。 [GitHub Actionsの本番試験](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46667147788)

ホームの米国上場ETF日次フローは11月27日観測の2,845本。流入160.51億米ドル、流出89.13億米ドル、差引純流入71.38億米ドルの推定を両サイトの表示と照合した。台湾証券取引所は11月30日、台湾店頭市場は12月1日が最新観測日。従来のフローと価格の分析は517本、20,414組。日英六幅のCloudflare公開版で検索と絞り込みによる一覧の再描画は検査環境で最大25 ms。 日英の一覧は計測を拒否しても操作でき、計測タグへの外部通信が発生しないことを確認した。 [Cloudflare版ファンド一覧](https://global-capital-flow-intelligence.pages.dev/funds/)・[GitHub Pages版ファンド一覧](https://mike05102.github.io/global-capital-flow-intelligence/funds/)

所有者の承認画像と `d0fd354` をiPhone 13相当の幅390pxで目視比較した。旧版は上部ダイジェストが初期画面の多くを占め、ファンド一覧はカード1件分だった。黒・濃紺の面、シアンの操作部、緑／赤と符号による左右ランキング、横に視線を移す銘柄行を追加した。地域カードは米国上場ETFの投資対象分類を集計し、相手国が確認できる証券取引の詳細画面とは表示上も分ける。騰落と小型チャートは許諾済みの同日総収益指数を使用し、未収録を保持する。旧型のダイジェスト、動的マップ、地域・資産詳細は同じ順序で参照できる。

公開前のWebKit試験で、Canvasのサイズ監視中に描画してリサイズ通知が再発行されるケースを検出した。監視中は次フレームを予約するだけにし、描画バッファーの縦横が変わる場合だけ寸法を書き換える。

過去履歴と詳細チャートを開いたまま幅320pxに変える試験では、日本語・英語の長い選択肢がコントロール幅を押し広げていた。選択欄を表示領域内で縮められるようにし、回転後も欠測、データ選択肢、グラフを保持する。

19:25 UTCのGitHub Pages公開版は転送パッケージを省いて無料保存枠内に収めた。転送パッケージのURLが404を返す場合は、同一リポジトリの `pages-mirror-transfer` ブランチを参照できる。GitHub Pagesで確認したリビジョンと生成日時に一致するパッケージだけを受け付け、各ファイルの長さとチェックサムも引き続き照合する。

本番 `9ffcc9b` は両Pagesで生成日時 2026-12-01 19:25:22 UTC と主要16ファイルが一致。390 × 844pxのiPhone 13相当で、最初の画面に全体が収まるファンド行は日本語1→5、英語1→4。変更前後のホーム、一覧、行の展開、動的マップ、地域・資産とPC多列を日英で撮影した。左右ランキング、地域・資産および6ファンドの日次フローと騰落を公開中の観測レコードに照合。公開済み成果物をWebKit 18.4で再取得・検証し、日英の320／375／390／430／768／1440pxとiPhone相当の縦横が合格。日英の詳細分析を縦横から320pxへ切り替える4ケースで、はみ出しなし。さらに、両本番の320pxでマップ・地域間・資産・比較可能なOECD市場表示を確認した。 [両本番への同期記録](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46747534686)

### データ鮮度の緊急調査・取得結果

- 12月1日21～22時UTCの調査では、ETFIQの公表一覧、latest JSON／CSV、優先8本の個別ファンドフロー、同じフローを参照する公開スプレッドシートの経路は11月27日で一致。日付指定の11月30日・12月1日はHTTP 404。米国ETF2,845本の基準日は11月27日。IBITの独立推定11月30日は −420.6百万米ドルで、既存サイトも収録していた。価格系列は8本すべて11月30日の許諾済み総収益指数を取得。提供元の生終値・NAV・保有明細は配信ライセンスの対象外。 [ETFIQ 公開データ](https://etfiq.com/data/) [ETFIQ 利用条件](https://etfiq.com/license/) [CryptoKeyhole 手法と利用条件](https://cryptokeyhole.com/methodology/#licence)
- IHI・SOXX・TLT・IBITのBlackRock、SPY・GLDのState Street系、QQQのInvesco、SMHのVanEckを確認。発行会社のNAV・口数の閲覧と商用再配布は別条件で、連続した公式日次値・商用再配布許諾・分割履歴をまとめて満たす無料経路は確定しなかった。SEC N-PORTは月次の対象データを後日提供する照合用。日本の財務省は週次、TICは月次、ECB・台湾中銀の証券投資は公表頻度別の系列。JPXの閲覧統計、CVMの詳細月次アーカイブ（試行HTTP 403）、データ由来の商用条件が揃わない民間ミラーは未追加。 [iShares SOXX](https://www.ishares.com/us/products/239705/ISHARES-PHLX-SEMICONDUCTOR-ETF) [State Street GLD](https://www.ssga.com/us/en/individual/etfs/spdr-gold-shares-gld) [VanEck SMH](https://www.vaneck.com/us/en/investments/semiconductor-etf-smh/overview) [SEC N-PORT](https://www.sec.gov/data-research/sec-markets-data/form-n-port-data-sets) [JPX 投資主体別](https://www.jpx.co.jp/english/markets/statistics-equities/investor-type/index.html) [CVM 投信日次](https://dados.cvm.gov.br/dataset/fi-doc-inf_diario)
- ETFIQ以外の推定サービスでは、TickerInsideの独自フローは照会ごとの商用利用と帰属表示付き掲載を許す一方、スケジュールによる継続的な抽出と保存を制限する。確認時に一般公開ページの対象は11月11日。ETF Investmentsは平常時のフロー遅延を2営業日と明記。ORTEX、Intrinio、市場データ製品は継続商用配信を無償で賄う根拠が得られなかった。東証はNAVを日次で、口数を月末時点で案内しており、両者の公表頻度が異なる。 [TickerInside 履歴利用条件](https://tickerinside.com/legal/#history) [TickerInside フロー](https://tickerinside.com/etf-flows/) [ETF Investments FAQ](https://etf.investments/faq.html) [ORTEX データ製品](https://public.ortex.com/data/etf-data) [JPX 基準価額・受益権口数](https://www.jpx.co.jp/english/equities/products/etfs/base-price/index.html)
- TWSEは11月30日から12月1日に前進し、正常化後1,310行（ETF218）。TPExの価格1,008行と投資主体別889行は12月1日を確認した。TPExの11月30日の推定は3本から103本。12月1日はNAVの対象日が一致した3本。取得時点で残りの大半のNAVは11月30日分だった。分割公表表を照会したが、発行口数と価格・基準価額を同じ単位に変換できる適格な構造化データを確認できず、権利調整・急変のある行は欠測のままにした。 [TPEx 公式履歴](https://data.gov.tw/dataset/11370) [SITCA 日次NAV](https://data.gov.tw/dataset/11109) [TPEx 分割復帰](https://www.tpex.org.tw/zh-tw/announce/market/etf-split/reference.html)
- 米財務省の旧CSVはHTTP 404。公式の新JSONで12月1日の10年CMT利回り5.06％と、公表時刻20:46:43.083 UTCを確認した。ブラジル中銀PTAXは12月1日の売値5.5686 BRL/USD、CryptoKeyholeの再利用可能なETH独自価格指数は11月30日UTC確定値1,665.49 USD/ETH。未確定日は取り込まない。金はGLDの総収益指数と既存の世界銀行月次参考値の別系列。NBPの日次金価格は取得できたが商用再配布条件を確定できず、Coin Metricsの無料コミュニティ系は非営利条件で対象外。 [米財務省公式JSON](https://home.treasury.gov/api/rates/daily_treasury_yield_curve/current.json) [ブラジル中銀 PTAX](https://opendata.bcb.gov.br/dataset/american-dollar-bid-and-offer-daily-rates) [CryptoKeyhole ETH](https://cryptokeyhole.com/ethereum-price-history/) [価格指数の利用条件](https://cryptokeyhole.com/data-access/) [NBP API](https://api.nbp.pl/) [Coin Metrics 利用条件](https://coinmetrics.io/community-network-data/)
- 公開用の実データ生成をローカルで検証し、4,237系列・855,531観測、ETF日次17版・3,164本の成果物を照合した。Python 121試験とJavaScript 4スイートが合格。WebKitで日英の幅320px、iPhone相当390 × 844pxと844 × 390pxを確認し、鮮度表を開閉してもページ幅がはみ出さず、マップ・地域間・資産・価格分析・世界統計に到達できることを確認した。
- GitHub ActionsのWebKit 18.4では、条件付き分析を開いたまま320pxへ変えた際にページ幅の検査が失敗した。条件、銘柄、日付の選択欄を利用可能幅で決まるグリッドに配置し、モバイルでは縦に並べる。幅検査にははみ出し箇所を記録して再実行する。 [初回実行記録](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46761012163)
- `a34e76c` は2026-12-01 22:44:22 UTC生成。GitHub Actionsで121件のPython試験、4件のJavaScriptスイート、WebKit 18.4の六幅とiPhone相当縦横が合格し、22:49 UTCに両Pagesへの公開処理が完了した。公開中の主要22ファイル（分析データ、鮮度、地図、ファンド一覧、日英動画）がバイト単位で一致した。さらに両URLの日英をiPhone相当のWebKitで開き、鮮度表、ファンド検索、動的マップ、地域・資産パネルを操作した。公開用設定、広告の配信停止状態、検索確認ファイルも照合した。公開版の価格・フロー整合は518本・20,439組。 [合格した公開実行](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46762305230) [Cloudflareの鮮度表示](https://global-capital-flow-intelligence.pages.dev/#source-timing) [GitHub Pagesの鮮度表示](https://mike05102.github.io/global-capital-flow-intelligence/#source-timing)
- 公開版比較。ETFIQの米国ETF日次フローは11月27日・2,845本のまま。取得成功42/42→44/44回でも、公表範囲は更新されなかった。米国の総収益指数の一覧は11月27日→11月30日。対象8本すべての更新を確認した。台湾証券取引所の終値は11月30日→12月1日・1,310行。両版の生成時点で取引終了から37時間55分→17時間14分、取得成功12/12→13/13回。台湾店頭ETFの11月30日分は103本を今回再計算し、既存3本と合わせて106本を公開した。米財務省10年利回りは11月30日→12月1日、取得成功40/42→42/44回。PTAXとETH価格指数は初回公開まで各2/2回。 [両本番共通の鮮度データ](https://global-capital-flow-intelligence.pages.dev/market-freshness.json)
- 2026-12-02 00:14 UTCに取得経路のみ再実行。ETFIQは11月27日が最新のまま。11月30日・12月1日の日付指定は再照合でもHTTP 404。ETHの独立系列は12月1日UTC確定値1,663.52 USDを検出した。この実行は取得試験のみで、公開中のETH系列の対象日は11月30日。次回の自動公開は既存の無料保存枠判定に従う。 [本番公開後の取得試験](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46776991250)

### 独自ETFフロー候補の利用条件と照合結果

米国の優先25本は同一営業日の発行済み口数、1口あたりNAV、両入力を使った商用公開の許諾がすべて確認できた経路から登録する。2026年12月2日時点で、確認結果は次のとおり。

| 運用会社・市場 | 確認した経路と導入判断 |
| --- | --- |
| BlackRock | IVV、SOXX、IHI、SLV、TLT、IEF、HYG、LQD、IBIT、EEM、EFA、EWJ、FXI、INDA。指定FTPの規約で匿名・非価格分析等に限定された利用がある。価格入力を使った外部分析には制限があるため、NAVを用いる公開推定は登録保留。 [iShares FDF規約](https://www.ishares.com/us/literature/holdings/fdf-terms-of-use.pdf) |
| Vanguard | VOO、VTI。公式ページのNAV、純資産等を確認。連続日の日付付き口数と商用利用許諾の組み合わせを確認できず保留。 [Vanguard VOO](https://advisors.vanguard.com/investments/products/voo/vanguard-sp-500-etf) · [Vanguard VTI](https://advisors.vanguard.com/investments/products/vti/vanguard-total-stock-market-etf) |
| State Street | SPY、XLE、XLF、XLK、XLVの公式日次NAV・商品資料を調査。米国サイトの製品データには商用利用の明示許諾を確認できず保留。GLDサイトは無許可の商用利用・派生物作成を制限する。 [SPY](https://www.ssga.com/us/en/intermediary/etfs/state-street-spdr-sp-500-etf-trust-spy) · [SPDR Gold利用条件](https://www.spdrgoldshares.com/terms-and-conditions/) |
| Invesco | QQQの公式情報・日次NAV。サイト利用条件は個人・非商用に限定し、派生利用と抽出にも条件がある。 [Invesco利用条件](https://www.invesco.com/us/en/resources/terms-of-use.html) |
| VanEck | SMHのNAVと保有明細。連続日の総口数とNAVを商用公開に使える許諾付き経路は未確認。 [VanEck SMH](https://www.vaneck.com/us/en/investments/semiconductor-etf-smh/overview/) |
| Fidelity | FBTCのNAVを公開。連続日の発行済み口数の取得と商用再利用は許諾未確認。 [Fidelity FBTC](https://digital.fidelity.com/prgw/digital/research/quote?symbol=FBTC) |
| WisdomTree・JPMorgan | WisdomTreeのデータ利用にはライセンスが必要と規約に記載。JPMorganの米国JEPIと欧州UCITSを確認。UCITSページのNAV・口数についても連続日を自動取得する商用再利用の条件は未確認。 [WisdomTree規約](https://www.wisdomtree.com/us/terms) · [JPMorgan米国](https://am.jpmorgan.com/us/en/asset-management/adv/products/jpmorgan-equity-premium-income-etf-46641q332/) · [JPMorgan UCITS](https://am.jpmorgan.com/lu/en/asset-management/per/products/jpm-us-equity-premium-income-active-ucits-etf-usd-dist-ie000u5mjoz6) |
| ProShares・Direxion・Global X | ProSharesの公開サイトの利用は非商用。DirexionとGlobal Xの公式資料を候補とし、許諾が確認できる日次の総口数・NAV経路は未確認。 [ProShares利用条件](https://www.proshares.com/legal/terms-and-conditions) · [Direxion市場価格とNAV](https://www.direxion.com/education/etf-market-pricing) · [Global Xファンド](https://www.globalxetfs.com/funds/) |
| 日本・野村AM・大和AM | JPXの基準価額と受益権口数の現行公表、野村AMの基準価額算出、大和AMの公式分割資料と日次バスケットを確認。公開されるPCFは設定バスケットであり、日次の総口数を検証できる許諾付き系列は未確認。 [JPX公表](https://www.jpx.co.jp/english/equities/products/etfs/base-price/index.html) · [JPX利用条件](https://www.jpx.co.jp/english/term-of-use/index.html) · [野村AM](https://nextfunds.jp/faq/) · [大和AMの分割](https://www.daiwa-am.co.jp/etf/knowledge/etf_0029/) |
| 台湾 | TPEx口数、SITCAのNAV、投資主体別純売買を取得。TWSE公式MISの口数候補は政府公開ライセンスの適用範囲と口数の確定対象日を未確認。市場全体の主体別売買額は別の政府オープンデータで確認し、銘柄別純売買口数とは別に取得する。分割調整の係数は適格経路を確認中。 [TPEx日次](https://data.gov.tw/dataset/11371) · [TPEx履歴](https://data.gov.tw/dataset/11370) · [NAV](https://data.gov.tw/dataset/11109) · [主体別売買口数](https://data.gov.tw/dataset/11856) · [主体別売買総額](https://data.gov.tw/dataset/11743) · [TPEx利用条件](https://www.tpex.org.tw/en-us/gtsm_disclaimer.html) |
| 欧州・米国公式集計 | ECBの月次・四半期の純発行と別に、総発行・解約・金融取引・残高を取得。FRBのETF部門の四半期資産取引は開発環境で別系列として取得。本番ランナーではタイムアウトにより欠測。いずれも銘柄別の日次推定の外部依存率には算入しない。 [ECB公式ETF統計](https://data.ecb.europa.eu/data/data-categories/non-bank-financial-corporations/investment-funds/exchange-traded-funds) · [ECB利用条件](https://www.ecb.europa.eu/services/using-our-site/disclaimer/html/index.en.html) · [FRB公式系列](https://fred.stlouisfed.org/series/BOGZ1FU564090005Q) · [FRB利用条件](https://www.federalreserve.gov/disclaimer.htm) |
| その他の市場 | 韓国FSCのETF相場データは非商用かつ改変不可。香港の取引データ、豪州のASX月次、カナダの市場配信は各ライセンスの範囲を確認できるまで保留。インドAMFIのNAVに対応する履歴口数が未確保。ブラジルCVMの日次投信オープンデータは申告書体系と取得経路を調査。CVM連携のZIP取得は検証環境で403、B3の公開画面の自動抽出は制限あり。 [韓国の利用条件](https://www.data.go.kr/catalog/15094806/openapi.json) · [HKEX市場データ](https://www.hkex.com.hk/Global/Exchange/FAQ/Market-Data/Getting-Market-Data?sc_lang=en) · [ASX月次](https://www.asx.com.au/issuers/investment-products/asx-investment-products-monthly-report) · [カナダETF協会](https://cetfa.ca/faq/) · [AMFI](https://www.amfiindia.com/net-asset-value) · [CVM](https://dados.cvm.gov.br/dataset/fi-doc-inf_diario) · [B3](https://www.b3.com.br/pt_br/dados/hub-de-dados-publicos/) |

同一日・同一通貨で独自推定とETFIQが重なる標本がないため、平均絶対誤差は欠測。台湾の24時間内の件数は取引終了から初回取得までの測定値で、公表遅延とは区別する。取引終了から本番公開までの時間は本番を観測して記録する。

台湾店頭市場の市場全体では12月1日に外国・中国本土投資家が664.83億台湾ドルの買付、585.03億台湾ドルの売付を行い、79.80億台湾ドルの買い越し。投資信託、証券会社自己取引と別系列で蓄積し、二重計上を避ける。 [公式日次API](https://www.tpex.org.tw/openapi/v1/tpex_3insti_summary)


### 独自ETFフローの本番比較

| 測定対象 | 基準版 `a34e76c` | 公開版 `411e61b` |
| --- | --- | --- |
| 米国の優先25本 | ETFIQの最新観測は11月27日。直近の12月1日分0本、独自算出0本、外部のみ23/23本 | 同じ。外部参考を含む収録23/25本。最初の未収録営業日11月30日の取引終了から、生成時点で25.74→29.30時間。ETFIQとの共通標本0件 |
| 台湾店頭ETF独自フロー | 11月30日は106本、12月1日は3本。12月1日分は取引終了から17時間20分以内にGitHub Pagesで公開 | 各日同数。元の初回取得時刻を保持し、2日分の口数・同日NAV・通貨を公開JSONから照合可能 |
| 台湾店頭市場の外国人集計 | 対応する市場全体の買付額・売付額・買越額の系列0 | 12月1日を含む投資主体別3系列。外国・中国本土投資家は買付664.83億、売付585.03億、買越79.80億台湾ドル。市場終了からGitHub Pages公開まで21時間06分、Cloudflare Pagesで21時間09分以内に公開を確認 |
| 欧州ECB ETF統計 | 今回の4種類の追加系列0 | 総発行・解約・受益証券の金融取引・受益証券残高75系列。2026年9月の月次、2026年第3四半期ともに7カ国とユーロ圏を同一対象期間で比較 |
| 米FRBのETF部門資産取引 | 0系列 | 開発環境では2026年第2四半期の5,434.08億米ドルを照合。本番ランナーはFREDの読み込みがタイムアウトし0系列 |

両公開先の生成時刻は 2026-12-02 02:17:53 UTC、公開リビジョンは `411e61bc689a9325912346f85638ad5b682e6492`。新規ページ、出典、独自推定の再計算、検証標本数、主要23ファイルの完全一致を公開環境で検査した。両サイトでiPhone 13相当WebKitの日英操作を確認した。Python 126件、JavaScript 14件と、iPhone相当WebKit縦横・日英6幅の回帰試験はGitHub Actionsで合格した。保存枠ガードが追加同期用ファイルを省いたため、公開済みの同じ成果物を照合し、既存の専用転送ブランチとDeploy Hookで同期した。 [公開・回帰試験](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46793428478) · [同期実行](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46796399380) · [Cloudflare](https://global-capital-flow-intelligence.pages.dev/independent-flows/) · [GitHub Pages](https://mike05102.github.io/global-capital-flow-intelligence/independent-flows/)

### ファンド一覧の軽量改善

収録済みの証券会社掲載情報では、楽天証券の現物買付手数料無料の掲載分は10本、マネックス証券の2026年11月27日保存済み資料は4本。ETFIQの12月1日分の日付指定はHTTP 404、台湾店頭市場の公式日次は公開済みと同じ12月1日だった。現行米国フローの観測日は11月27日。 [JPXの上場ETF](https://www.jpx.co.jp/equities/products/etfs/issues/01.html) · [東京エレクトロン](https://www.tel.co.jp/ir/stocks/info/)

差分公開は現行公開版と一致する `github-pages` 成果物から一覧関連の静的ファイルと証券会社情報だけを更新する。市場観測、画像、動画は元のバイト列と生成時刻を保持する。

- G12-12（2026-12-03）。ETFIQの毎時確認をファンド一覧の公開待ちから分離。市場データ更新が検出された場合は両公開先を同期する。11月30日版の提供元実測は2,655銘柄、純流入5,813,273,103 USD。受入は両本番の観測日を照合する。
- G12-12（2026-12-03）。データ更新時は公開済み動画・ポスターを検証して引き継ぎ、生成は明示した手動更新で行う。配信画面は動画の収録日を保持する。

### 2026-12-07 SEO変更の記録

- G12-08: 1c6f326、f939a889 の日英トップ・日本語ETFタイトル、favicon変更を記録。前回push監査は台帳同時更新漏れで失敗。今回英語ETFタイトルと説明を改善し、監査を維持する。テスト・公開未確認。

### 2026-12-07 収録動画の表示修正

- G12-10 / G10-01: [失敗ログ](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/47727576720) の94要件監査・127 Python試験は通過。WebKitで保存済み動画と最新レポートの日付不一致時に説明が空になる不具合を修正。収録日の表示と最新金額の混同防止を試験に追加。新版の合格・公開は未確認。
