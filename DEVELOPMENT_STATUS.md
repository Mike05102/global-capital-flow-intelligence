# GCFI 開発状況

全体判定は **未完成 / NO TRADE**。下表の状態は個々の要件を対象とする。「一部」は実装があっても受入条件を満たす証拠が不足している状態。「未着手」は有効な実装や実データがない状態。「適合」は現在の絶対条件の運用適合で、将来の変更ごとに再確認する。「完了」は受入テスト合格と現行本番の証拠がそろった場合に限る。

公開済みの基準版は [c9f52c1](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46202541089)。[定期実行実績](https://github.com/Mike05102/global-capital-flow-intelligence/actions/runs/46167633454) は前のリリースの証拠。今回の変更では作業中に得たローカルの結果と、公開後に記録する結果を区別する。

## 変更時の運用

コード、データ、画面、テスト、ワークフローを変更する各コミットで、この台帳の該当IDと実装・テスト・未解決欄を更新する。仕様または合格条件を変える場合は対応する台帳も更新する。公開前に合格や本番稼働を記録せず、公開確認後にコミットと実行ログを追記する。

| ID | 状態 | 実装対象ファイル | データソース | 実データ取得結果 | 検証結果 | 本番稼働 | 未解決課題 | 完了判定の根拠 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| G01-01 | 一部 | `gcfi/open_etf.py`、`gcfi/etf_metrics.py` | ETFIQ・財務省・TIC | 3,152銘柄中3,128銘柄は分類対応 | 分類・本番確認済み | 米国上場ETFと公的集計を配信 | 世界全市場、全銘柄の指数・倍率、300区分の実証 | [AT-G01-01](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G01-02 | 一部 | `gcfi/open_etf.py`、`web/etf-analysis.mjs` | ETFIQ・NEXT FUNDS | 2,771銘柄の日次推定、東証12銘柄のCSV試験 | 米国自動取得と東証読込を確認 | 米国自動・東証端末内 | 東証の許諾済み自動取得、米国以外のファンド、価格 | [AT-G01-02](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G01-03 | 未着手 | — | — | 未取得 | 未実施 | 未稼働 | 再配布可能な市場データ・開示・取引日の統合 | [AT-G01-03](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G01-04 | 一部 | `gcfi/data.py` | 米財務省 TIC・FRB H.15・財務省 | 国債・機関債・社債等の月次、米国債2・10・30年 | 実データ試験済み | 一部公開 | 満期・格付別の純流入、世界市場 | [AT-G01-04](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G01-05 | 一部 | `gcfi/data.py`、`gcfi/open_etf.py` | CFTC・ETFIQ | 商品先物建玉、暗号資産関連ETF推定フロー | 実データ試験済み | 一部公開 | 現物価格、現物フロー、国内暗号資産取引所データ | [AT-G01-05](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G01-06 | 一部 | `gcfi/mmf.py`、`gcfi/liquidity.py` | SEC N-MFP・FRB H.6・NY Fed・ICI | SEC 10分類、H.6個人残高、NY Fed落札額 | SEC 403の保存値、別指標の取得を確認 | 米国集計公開 | 個別MMFの自動収集、SEC最新値、ICIは原典参照 | [AT-G01-06](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G01-07 | 一部 | `gcfi/data.py` | CFTC | 資産運用者など主体別建玉 | 実データ試験済み | 先物建玉のみ公開 | SEC 13F、個別ヘッジファンド、報告範囲・遅延・投資主体制約 | [AT-G01-07](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G01-08 | 一部 | `gcfi/data.py` | 財務省・CFTC | 財務省週次6系列、CFTC主体別系列 | 単位・欠測を検証 | 財務省とCFTC公開 | JPX投資部門別売買を未取得 | [AT-G01-08](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G01-09 | 一部 | `gcfi/data.py`、`gcfi/liquidity.py` | FRB H.10/H.15・NY Fed | FRED為替・国債金利、NY Fedリバースレポ | 取得・キャッシュ復旧確認 | 一部公開 | VIX・信用スプレッド、その再配布条件 | [AT-G01-09](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G02-01 | 一部 | `gcfi/data.py`、`gcfi/open_etf.py`、`.github/workflows/update.yml` | ETFIQほか | ETF履歴7→13日を本番検証 | キャッシュ・差分確認済み | 1日4回のパイプライン | 全データの自動化、ソース別のスケジューラ | [AT-G02-01](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G02-02 | 一部 | `gcfi/data.py`、`gcfi/open_etf.py` | 公的統計・ETFIQ | 公的系列約10年、市場横断16日、個別最長400観測日 | 収録期間を検証 | 一部公開 | 全市場の長期日次、廃止銘柄も含む履歴 | [AT-G02-02](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G02-03 | 一部 | `gcfi/data.py`、`gcfi/open_etf.py`、`gcfi/etf_holdings.py` | 財務省・ETFIQ・SEC | ETF初回取得・初回値、SEC受理UTC | 改定時の初回値保存を検証 | 取得時刻等を一部公開 | 初回公表の正確な時刻、改定全版、全出典での公表履歴 | [AT-G02-03](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G02-04 | 一部 | `gcfi/data.py`、`gcfi/build.py`、`gcfi/open_etf.py` | 各公的機関・ETFIQ | 出典付き観測・欠測・ETF推定 | 単位・観測・欠測を検証 | 鮮度・出典表示あり | 項目の横断統一と全ソースの遅延自動判定 | [AT-G02-04](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G02-05 | 一部 | `gcfi/open_etf.py`、`gcfi/etf_holdings.py`、`web/etf-ui.mjs` | ETFIQ・SEC・NEXT FUNDS・ICI | 計算値のみ公開、東証CSVは端末内、ICIはリンク | 混合ライセンスの許可欄を検証 | 主要出典の引用表示 | 全ソースの条件変更自動監視 | [AT-G02-05](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G03-01 | 一部 | `gcfi/analysis.py`、`gcfi/etf_metrics.py` | 財務省・ETFIQ・SEC | 財務省の週窓、ETFの60日窓18銘柄 | 欠測窓を除外するテスト | 一部公開 | 全市場・全周期、多日率の分母カバレッジ | [AT-G03-01](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G03-02 | 一部 | `gcfi/analysis.py`、`gcfi/etf_metrics.py`、`web/etf-analysis.mjs` | 財務省・ETFIQ・NEXT FUNDS | ETF率、率の差、連続符号、Z、端末内NAV乖離 | 欠測・計算試験済み | 一部公開 | 価格・出来高乖離、分母の横断検証 | [AT-G03-02](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G03-03 | 一部 | `gcfi/mmf.py`、`gcfi/etf_metrics.py`、`web/open-etf.mjs` | SEC・財務省・ETFIQ | MMF比例配分、指数内反対符号、業種等集計 | 配分上限と指数除外を検証 | 推定・同時発生と明示 | 裏付けある直接移動の収集、複数資産間の仮説拡張 | [AT-G03-03](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G03-04 | 一部 | `gcfi/open_etf.py`、`gcfi/etf_metrics.py`、`gcfi/data.py` | ETFIQ・CFTC | 倍率・往復取引・市場主体別建玉の一部 | 分類・除外を検証 | 一部公開 | 明示的なペア比較、税務・現物・大口分類と重複排除 | [AT-G03-04](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G04-01 | 一部 | `gcfi/etf_holdings.py`、`data/public-nport-equity.json` | SEC EDGAR N-PORT | 半導体3ETFの公開明細を収録 | 受理日時カットオフ試験 | 保存型パイロット公開 | 全業種、最新提出書類の自動探索・蓄積 | [AT-G04-01](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G04-02 | 一部 | `gcfi/etf_holdings.py`、`web/open-etf.mjs` | ETFIQ・SEC | SOXX・SMHが同時に適格な2026-11-23を含む履歴を検証 | 受理時刻・同一証券の寄与・重複・上限を検証 | 本番2891922で履歴16日分を確認 | 全産業の明細取得は G04-01、識別子欠測は除外し、海外株の代替識別子と区分拡大を別途検証 | [AT-G04-02](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G04-03 | 未着手 | — | — | 未取得 | 未実施 | 未稼働 | 約定価格・市場出来高・時価総額の利用権 | [AT-G04-03](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G05-01 | 一部 | `gcfi/analysis.py`、`web/etf-analysis.mjs` | FRED・NEXT FUNDS | 米ドル／円と東証CSVの探索 | 時系列探索試験 | 参考結果公開 | 約定価格・ETFフローを使った世界横断検証 | [AT-G05-01](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G05-02 | 一部 | `gcfi/analysis.py`、`web/etf-analysis.mjs` | FRED・NEXT FUNDS | 為替4モデルと平均、ETF条件探索 | 自動計算テスト | 参考検証公開 | 回帰の統一評価、汎用レジーム・異常、実市場フロー入力 | [AT-G05-02](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G05-03 | 一部 | `web/etf-analysis.mjs`、`gcfi/analysis.py` | NEXT FUNDS・FRED | 東証12銘柄37比較、補正p最小0.078 | 独立区間・経験的比較を確認 | 端末内探索公開 | 現象別ラベル・出来高・業績・金利・為替・建玉を組み合わせる | [AT-G05-03](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G06-01 | 一部 | `gcfi/analysis.py`、`web/etf-analysis.mjs` | FRED・NEXT FUNDS | 為替時系列分割と東証NAV独立区間 | 境界・区間重複を試験 | 探索版公開 | 約定営業日・ETFフロー時点を使う完全検証 | [AT-G06-01](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G06-02 | 一部 | `gcfi/analysis.py`、`web/etf-analysis.mjs`、`gcfi/open_etf.py` | FRED・NEXT FUNDS・ETFIQ | 固定コスト仮定、取得時刻と初回値。今回初回値選択・取得後のみの照合を追加 | 未来ラベルと後日の改定値の排除を試験 | 探索版公開 | 初回公表・改定完全履歴、実コスト、為替、上場廃止 | [AT-G06-02](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G06-03 | 一部 | `gcfi/analysis.py`、`web/etf-analysis.mjs` | FRED・NEXT FUNDS | 為替参考に全指標、東証NAVに一部 | 指標・Wilson・DDを検証 | 参考結果公開 | 約定ベース・全モデル同一評価 | [AT-G06-03](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G06-04 | 一部 | `gcfi/analysis.py`、`web/etf-analysis.mjs`、`web/open-etf.mjs` | NEXT FUNDS・FRED | 東証NAV 37組で有意な増分なし | Holmと比較を検証 | NO TRADE公開 | 約定ベース、銘柄横断のファミリー、多重検定の全設計 | [AT-G06-04](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G07-01 | 一部 | `web/open-etf.mjs`、`web/index.html` | JPX・NEXT FUNDS | 東証候補4銘柄と参照指数対応例 | 上場一覧を照合 | 一部公開 | 日本株・外国株全体、国内暗号資産・テーマ網羅 | [AT-G07-01](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G07-02 | 一部 | `gcfi/brokers.py`、`web/open-etf.mjs` | マネックス証券・楽天証券 | マネックス706件（資料日11月27日）、楽天15件（無料対象）のローカル取得 | 正確なコード・取得障害の単体試験合格 | 楽天の現物対象10銘柄を公開確認。マネックスは Actions の403時に監視集合と一致する保存済み4銘柄を公開確認 | マネックスの自動更新、日本株・個別外国株・全ETF・注文可否、継続運用 | [AT-G07-02](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G07-03 | 一部 | `web/index.html`、`web/open-etf.mjs` | JPX・ETFIQ | 監視対象、流入、ETF詳細 | 本番表示確認 | 監視のみ公開 | 検定合格候補と評価項目の検証 | [AT-G07-03](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G08-01 | 一部 | `web/index.html`、`web/style.css`、`tests/browser_check.py` | 公開サイト | iPhone 13相当の縦横試験 | ブラウザ試験済み | 既存UI公開 | 参考画像との照合、実機、用語の全画面対応 | [AT-G08-01](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G08-02 | 一部 | `web/open-etf.mjs`、`web/app.js` | ETFIQ・財務省・SEC | 実データで期間切替と動的図 | ブラウザ操作試験 | 既存モード稼働 | 個別株・全地域・サブセクター切替の拡張、検証済直接経路 | [AT-G08-02](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G08-03 | 一部 | `web/app.js`、`web/open-etf.mjs`、`web/etf-ui.mjs` | 財務省・ETFIQ・FRED・NEXT FUNDS | 週次ヒートマップ、ETF率、相関・散布 | 表示・操作確認 | 一部公開 | 市場価格との同期、全指標・全対象の横断表示 | [AT-G08-03](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G08-04 | 一部 | `web/index.html`、`web/app.js`、`web/open-etf.mjs` | 複数の取得済み出典 | 系列・ファンド詳細、検証、鮮度、監視ランキング | 公開・UI試験 | 一部公開 | 個別株詳細、確率・分布・比較、リスクオン／オフ | [AT-G08-04](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G09-01 | 一部 | `.github/workflows/update.yml`、`gcfi/data.py`、`gcfi/open_etf.py` | 各配信元 | 1日4回の定期実行実績 | 定期公開ログあり | 暫定日次運用 | 分単位ソース・ソース別起動、無料枠・レート計測 | [AT-G09-01](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G09-02 | 一部 | `web/open-etf.mjs`、`web/etf-ui.mjs`、`.github/workflows/update.yml` | ETFIQ・NEXT FUNDS | 米国ETF自動表示、東証CSV選択 | 縦横・公開試験 | 米国自動公開 | 東証と他全市場、異常時の復旧自動化 | [AT-G09-02](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G10-01 | 一部 | `tests/test_gcfi.py`、`tests/test_open_etf.py`、`gcfi/verify.py` | 公開ソースと合成テスト入力 | 既存単体と実データ、FRED復旧 | CI一部検証 | 新機能ごとのビルド稼働 | 全要件に紐づく統合・障害・独立統計試験 | [AT-G10-01](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G10-02 | 一部 | `tests/browser_check.py`、`gcfi/live_check.py`、`.github/workflows/update.yml` | GitHub Pages・Actions | 定期成功とiPhone 13相当、最新コミット照合 | 実行ログあり | 本番稼働 | 実機と新ソースを含む定期実行の追加証拠 | [AT-G10-02](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G10-03 | 一部 | `gcfi/audit.py`、`.github/workflows/update.yml` | リポジトリ・CI | 今回三台帳を監査 | 整合性検査と自動CI | 今回の運用適用を検証対象 | 毎回運用と全要件合否の積み上げ | [AT-G10-03](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
| G11-01 | 一部 | `.github/workflows/update.yml`、`gcfi/verify.py` | GitHub Free・公開データ | 公開標準runner・Pages、容量上限 | 既存更新で追加サービスなし | 無料構成運用 | 全ソース・将来利用量での無料枠証拠 | [AT-G11-01](ACCEPTANCE_TESTS.md) の条件と基準版ログ。全条件の合格証拠待ち。 |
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
