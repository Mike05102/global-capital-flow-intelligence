# GCFIの公開・集客・収益測定

検索と一般公開の正規URLは [Cloudflare Pages](https://global-capital-flow-intelligence.pages.dev/)。[GitHub Pages](https://mike05102.github.io/global-capital-flow-intelligence/) でもデータを更新し、旧URLから閲覧できる。既存の取得・集計・動画生成のたびに検索用ページ、画像、RSS、Atom、エージェント用カタログも更新される。SNSアカウントの接続や自動投稿には別途所有者の承認が必要。

## 集客の確認

| 項目 | 設定と測定 |
| --- | --- |
| Google検索 | [Search Console](https://search.google.com/search-console) に現在の公開URLをURLプレフィックス型で登録し、HTMLタグの値をリポジトリの Actions Variables の `GCFI_GOOGLE_VERIFICATION` に設定する。GCFIデータ更新と公開を手動実行し、確認後に `sitemap.xml` を送信する。表示回数・クリックは検索パフォーマンスで測る。 |
| Bing検索 | [Bing Webmaster Tools](https://www.bing.com/webmasters/) で確認済みSearch Consoleのプロパティを取り込むか、HTMLタグの値を `GCFI_BING_VERIFICATION` に設定する。所有確認後にサイトマップを送信する。 |
| AI検索・エージェント | [データガイド](https://mike05102.github.io/global-capital-flow-intelligence/data-guide/) と [カタログ](https://mike05102.github.io/global-capital-flow-intelligence/discovery.json) を公開する。静的ページには出典、観測日、推定方法とJSONを併記する。`llms.txt` は案内ファイルとして扱う。 |
| 場所別の流入 | SNS投稿文のリンクには媒体ごとのUTMが付く。埋め込みにはGCFIのリンクとETFIQ原典が表示される。配信先のブログからの流入は公開サイトの計測で参照元を確認する。 |
| 訪問・再訪・共有 | 承認後の商用アーティファクトでは、訪問者が許可したブラウザーだけでGA4を稼働できる。表示回数、セッション、参照元、再訪を区別する。共有は `gcfi_share_action` イベントで、ネイティブ共有操作、リンクコピー、Xの投稿画面を開いた操作を測る。 |
| 収入 | AdSenseの実績、楽天・証券会社の承認済み成果、スポンサー入金をそれぞれの管理画面・入金記録で確認する。期間をそろえて [集客・収益の測定](https://mike05102.github.io/global-capital-flow-intelligence/measurement/) に実測値を登録し、端末内で保存・CSV出力できる。 |

GitHub Pagesはプロジェクト単位で提供されるため、当リポジトリは `mike05102.github.io` のホスト直下の robots.txt を管理できない。検索サービスの所有確認にはURLプレフィックス型を使い、当プロジェクトにあるサイトマップを直接提出する。検索の表示回数と計測サービスの訪問回数は指標が異なる。検索登録や掲載順位の確定時期は各サービスに依存する。

[Googleのサイトマップ案内](https://developers.google.com/search/docs/crawling-indexing/sitemaps/overview) [Bing Webmaster Tools](https://www.bing.com/webmasters/)

## 商用公開の準備と切り替え

GitHub Pagesの公式条件では、オンライン事業、電子商取引や商業取引を主目的とするサイトの無料ホスティングが制限される。現在のPagesは無広告の情報公開に使い、広告・スポンサー・成果報酬は承認後に商用公開環境で有効にする。

本番はCloudflare Pagesの静的無料プラン。無料枠のファイル数2万件、1ファイル25MiBをローカルで検証する。R2・KV・Workers Functionsは不要。Netlify Freeは公式に商用プロジェクトを許容するが、利用クレジット超過時に当月は停止するため、頻繁な更新と動画配信に使う場合は帯域・デプロイ消費を確認する。拡張プランや追加データは購入しない。

### Cloudflare Pages専用プロジェクト

対象は [GCFIのCloudflare Pages](https://global-capital-flow-intelligence.pages.dev/) 。Git連携先は `Mike05102/global-capital-flow-intelligence`、Production branch は `main`、Framework preset は `None`、Root directory はリポジトリ直下。

| 項目 | 入力値 |
| --- | --- |
| Build command | `python3 -m gcfi.cloudflare build` |
| Build output directory | `dist-cloudflare` |

Git連携ビルドは同一コミットのGitHub Pages公開まで待ち、その公開版の静的ファイルをSHA-256付きで取得する。展開・検証後に `gcfi.commercial.prepare` で無広告の並行公開用成果物を組み立てる。公開を確認できない場合、Cloudflareビルドは失敗として既存の公開を保つ。世界市場を含む版ではCloudflareのURLを日英の正規URLとする。Cloudflare本番ではサイトマップ掲載対象だけをインデックス対象にし、埋め込み、内部計測、プライバシー等は `noindex` を維持する。GitHub Pages側の正規URLも同一のCloudflareルートを指す。GitHub Pagesの無料運用予算に余裕があるときだけ同期用ファイルを追加する。

同期用の圧縮ファイルには小さい資産をまとめる。大きい動画やJSONは同じ公開版のGitHub Pagesから直接取得してSHA-256で照合し、保管の重複を減らす。Cloudflare専用の収益化コードと台帳・手順だけが変更された場合は、既存の検証済みデータ版を使う。

無料保存枠の都合で同期用ファイルが公開されないときは、公開済みのGitHub Pages成果物を `python -m gcfi.cloudflare pack` で検証・再梱包し、同じリポジトリの `pages-mirror-transfer` ブランチの `cloudflare-export/` 配下へ配置する。既存の公開検証と同期を `published_revision` を指定して手動実行する。CloudflareはGitHub Pagesの公開リビジョンと生成日時に一致するパッケージを使用する。通常の同期用ファイルが利用できるときはGitHub Pagesから取得する。

上の設定で `main` のpushによる公開が動く。Gitコミットを伴わないデータ更新もCloudflareに反映する場合は、当該Cloudflareプロジェクトの `main` 用Deploy Hookを発行し、このGCFIリポジトリのActionsシークレット `GCFI_CLOUDFLARE_DEPLOY_HOOK` にだけ登録する。毎時41分（UTC）にETFIQの公開日・内容を照合する。新しい版がなければ、この毎時確認ではビルドや成果物の保存を行わない。GitHub Pages公開後、同期ファイルが無料枠内で用意できた場合にCloudflareの再ビルドを要求し、両サイトの観測日を確認する。市場データの公開時は公開済みの動画とポスターを収録日つきで再利用する。新しい動画・ポスターの制作が必要なときは手動実行で `regenerate_media` を指定する。

[Cloudflareのビルド設定](https://developers.cloudflare.com/pages/configuration/build-configuration/) [Deploy Hookの設定](https://developers.cloudflare.com/pages/configuration/deploy-hooks/)

### ローカルでの商用候補確認

```bash
python -m gcfi.commercial dist /tmp/gcfi-preview --base https://YOUR-APP.pages.dev
```

このコマンドはローカル準備のみ。プレビューのページは既存URLをcanonicalに保ち、全体に `noindex` が付く。旧サイトは公開したまま、静的ルート、JSON、RSS、動画、モバイル横幅と新旧の対応表を確認する。切り替えは同じパスを維持し、できる限り恒久リダイレクトを使う。GitHub Pages側でHTTPリダイレクトを設定できる範囲を確認し、対応できない場合は旧URLに新しい正規URLと移転先へのリンクを置く。検索プロパティとサイトマップの切り替えはその後に行う。新サイトの公開・更新確認までは旧版を残す。

商用候補に所有者が同意し、リンク等の承認を確認したら、所有者承認と個別掲載承認の記録を含むローカル設定から `--activate --approved-config` 付きで成果物を作れる。設定には `owner_approved`、`placements` の各要素として `kind`（rakuten、broker、sponsor）、`label`、`url`、`approved`、`approval_ref`、任意の `expires` を指定する。実行はHTTPSの別ホストに限る。任意の `adsense_publisher` は承認済みの `pub-...`、`analytics` は承認済みのGA4測定ID。アカウントの資格情報や審査資料はリポジトリ外で扱う。広告は「広告・PR」に集約し、スポンサー・提携リンクを `rel=sponsored` として出力する。

[GitHub Pagesの利用制限](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits) [Cloudflare Pagesの制限](https://developers.cloudflare.com/pages/platform/limits/) [Netlify Freeの商用用途](https://www.netlify.com/blog/introducing-netlify-free-plan/) [Googleの移行手順](https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes)

### Cloudflare本番の収益化設定

設定先はGCFI専用Cloudflare Pagesの **Settings → Variables and Secrets → Production**。設定は次回の本番公開で反映する。広告リンクと所有権確認の設定はどちらも任意。入力が空のときは無広告のまま配信する。

1. **楽天アフィリエイト**。既存アカウントのサイト情報に `https://global-capital-flow-intelligence.pages.dev/` を登録する。「テキストのみ」で生成されたHTTPSのHTMLを、掲載を承認したときに `GCFI_RAKUTEN_APPROVED_HTML` へ貼り付ける。次回公開時に元のHTMLのまま専用ページへ掲載し、「広告・PR」と報酬の可能性を表示する。[サイト情報の登録](https://affiliate.rakuten.co.jp/user/sites) [楽天アフィリエイトの掲載条件](https://affiliate.rakuten.co.jp/guideline/rule/)
2. **Google AdSense**。AdSenseの「サイト」に `global-capital-flow-intelligence.pages.dev` を追加し、パブリッシャーID `pub-…` を `GCFI_ADSENSE_PUBLISHER` へ設定する。次回公開でトップの確認メタタグと `/ads.txt` が反映されたら、AdSenseで「メタタグ」を選んで確認し、「審査をリクエスト」を押す。広告配信タグと必要な同意設定は審査後に別途承認する。[サイト追加と所有権確認](https://support.google.com/adsense/answer/12169212?hl=ja) [パブリッシャーIDの確認](https://support.google.com/adsense/answer/105516?hl=ja)

Cloudflareの本番トップからプライバシー情報を確認できる。広告の入力形式が無効な場合は該当設定だけを見送り、市場データの更新を続ける。GitHub Pagesにはこれらの設定を渡さない。

### その他の所有者設定

集客計測を始める場合は、GoogleとBingのサイト所有確認を行う。HTMLタグの値はGCFIのActions Variablesに設定する。GA4を使う場合は、所有者が商用サイトのウェブデータストリームで計測を承認し、Cloudflare本番の `GCFI_GA4_MEASUREMENT_ID` に設定する。同意した閲覧者の操作のみを集計する。端末内の共有操作はブラウザーをまたいだ集計とは区別する。証券会社のプログラムは各社の提携条件を確認する。

## iPhoneでの更新確認

Safariの共有メニューから「ホーム画面に追加」。アプリを開き直したとき、お気に入りの観測日・金額・収録状況の変化を表示する。ブラウザーが閉じている間の通知はRSS／Atomリーダーで設定できる。iOSのブラウザー通知をアプリから送るには、ホーム画面への追加とユーザー操作による許可のほか、購読情報を管理する送信サービスが必要。

[WebKitのWeb Push仕様](https://webkit.org/blog/13878/web-push-for-web-apps-on-ios-and-ipados/)
