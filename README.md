# Global Capital Flow Intelligence

GCFI は、日本語で公的統計を閲覧・分析できる金融ダッシュボードです。静的な HTML・JavaScript と Python の更新処理で構成し、DB、課金 API、秘密情報、売買機能を使用しません。

## 現在の収録範囲

| 出典 | 収録内容 | 公表頻度 |
| --- | --- | --- |
| [財務省](https://www.mof.go.jp/english/policy/international_policy/reference/itn_transactions_in_securities/index.htm) | 指定報告機関による対外・対内の株式・ファンド持分、中長期債、短期債の純取引額。億円から円に換算 | 週次 |
| [米財務省 TIC](https://home.treasury.gov/data/treasury-international-capital-tic-system) | 米国と諸地域の長期証券の純取引額と保有残高。取引は SLT の2023年2月以降 | 月次 |
| [CFTC](https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalCompressed/index.htm) | TFF・Disaggregated の先物のみ。市場・報告主体別の買い、売り、ネット、総建玉 | 週次 |
| [FRB / FRED](https://fred.stlouisfed.org/) | H.10 為替参考値 7 系列、H.15 米国金利 4 系列 | 為替は週次公表、金利は日次 |

財務省、CFTC、FRB は直近約10年を収録します。TIC は旧 Form S との系列断絶をまたいで接続せず、国・地域集計の重複を避けるため合算しません。市場監視の系列数には同一 CFTC 契約の主体別系列と過去のみの系列が含まれます。ETF やファンドのフローは欠測として表示します。図の日本／海外は財務省の報告区分で、経由国や追跡可能な送金を示すものではありません。CFTC の建玉は枚数であり、資金額に換算しません。

財務省の統計は [PDL 1.0 の省別注記](https://www.mof.go.jp/english/about_mof/notice/index.html) に従い出典を表示し、表示単位への換算を明記します。為替・金利には FRB が作成した系列のみを用い、[FRED の利用条件](https://fred.stlouisfed.org/legal/) と各系列へのリンクを表示します。データごとの出典、対象日、取得日、確認できた公表日を保持します。未確認の公表時刻や純資産・流入率は空欄です。

## 検証方法と売買判定

米ドル／円の探索では、14暦日以上遅らせた参照値から特徴量を計算し、1、3、5、10、20、60観測日の前方リターンを比較します。ロジスティック回帰、決定木、Random Forest、Gradient Boosting、平均アンサンブルを比較します。期間内でラベルを重複させず、評価境界以後に終了する学習ラベルを除外します。前方分割で開発し、最後の20%を独立評価します。モデルと予測期間で Holm 補正を適用し、Wilson 区間と往復10 bps 仮定の損益を表示します。

条件の閾値は開発区間で探索し、固定した条件を独立区間で集計します。過去の初回公表時刻、改定履歴、実際の約定やスワップは確認できていません。モデル結果は探索用途で、全体の判定は NO TRADE です。売買可能性の確認、現在の予測、ETF 保有明細を用いた需要推定、真の point-in-time 検証は未実装です。

## ローカル実行

Python 3.12 を使用します。

```sh
python -m pip install -r requirements.txt
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python -m unittest discover -s tests -v
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python -m gcfi.build
python -m gcfi.verify dist
python -m http.server --directory dist 8000
```

ビルドは実データを取得します。HTTP キャッシュ、条件付きリクエスト、容量制限、タイムアウト、再試行、重複検査を備えます。取得または整合性検査に失敗した更新は公開されません。生成物の `dist/` と HTTP キャッシュは Git にコミットしません。

## 公開と iPhone からの管理

対象リポジトリの **Settings → Pages → Build and deployment → Source** で **GitHub Actions** を選択します。次に **Actions → GCFI データ更新と公開 → Run workflow** を実行します。既定ブランチへの push と1日4回のスケジュールでも起動します。GitHub の cron は遅延することがあり、公開リポジトリに60日間活動がなければスケジュールが自動停止することがあります。停止時は Actions 画面で再有効化します。実際のデータ公表周期は取得試行とは別に表示します。

GitHub Free の公開リポジトリ用 Pages と標準 GitHub-hosted runner のみを使用します。後者に有料の大型ランナーは指定していません。秘密情報や外部サービスの契約設定は不要です。

米国 MMF パネルは SEC の Form N-MFP 公表集計（表 2.1、3.9）を参照します。純設定額は申込額と解約額の差です。流入率の分母には前月末純資産を使用します。推定ローテーションは重複しない内訳間の同月フローを比例配分した表示で、移動先の観測を意味しません。自動取得失敗時は、SEC から取得済みの公表値を取得日時付きで表示します。保存時点から120日を超えた場合は欠測を表示します。

米ドル流動性パネルは FRB H.6（個人向け MMF の季節調整前月平均残高）と NY Fed（営業日別リバースレポ落札額）を独立表示します。いずれも純設定額に合算しません。ICI の週次残高は公表元へのリンクを掲載します。財務省の週次ネットワークと MMF の月次推定図は、全収録期間に共通する線幅尺度で過去日付と比較できます。

## 個別 ETF リサーチ

NEXT FUNDS の公式商品ページでダウンロードできるヒストリカル CSV を、公開サイトの ETF リサーチ欄に読み込むと、ブラウザー内で推定・検証します。複数の CSV を同時に選択できます。発行済口数の差に当日の NAV を掛けて推定純設定額を計算し、前日純資産で割った値を流入率とします。口数が欠測している日、純資産との整合性を満たさない日、および未調整の分割が疑われる日は推定から除外します。ファンド間の直接移動は表しません。

公式 CSV と個別分析結果は入力した端末に留まります。運用会社の公開ファイルを GitHub Pages から再配布せず、自動取得による日次更新も行いません。[野村アセットマネジメント サイトポリシー](https://www.nomura-am.co.jp/goriyou.html)

分析では分配金再投資 NAV を使い、1・3・5・10・20・60観測日を比較します。NAV モメンタムと変動水準を用いる条件、および流入率を加えた条件を、同一のデータを使って比較します。開発期間で閾値を選び、後半25%の独立期間では固定します。特徴量と評価開始を2観測日離し、各期間内のリターン区間を重複させず、独立期間との境界にかかる開発サンプルを除きます。勝率の Wilson 95% 区間、想定往復10 bps 控除後の平均損益、銘柄内の Holm 補正を報告します。初回の公表時刻、上場廃止銘柄、取引所価格と約定条件は未検証のため、結果は NO TRADE です。
