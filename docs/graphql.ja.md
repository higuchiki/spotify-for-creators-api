# GraphQL API リファレンス

**エンドポイント：** `POST https://creators-graph.spotify.com/v2/graph-pq`

GraphQL API は、アナリティクス・コメント・投票・トランスクリプト・チャプターのほか、
Spotify for Creators の新機能の大半を支えている。anchor.fm REST API と同じ Bearer
トークンを使う。

!!! danger "2026年10月から Persisted Query が必須"
    2026-09-28 から 2026-10-01 の間に、このエンドポイントは生の GraphQL クエリ文字列を
    受け付けなくなった。今は **公式 Web アプリが登録したドキュメント**だけを実行し、
    `operationName` + `sha256Hash` で指定する。アドホックなクエリ、独自のフィールド選択、
    スキーマのイントロスペクションは、すべて拒否される。このページのうち、その日付より前に
    生のクエリで検証した内容は **スキーマ資料**として残している — 今日それを呼ぶには、
    同じフィールドを選択している登録済みの操作が必要になる。

---

## リクエスト形式 { #request-format }

```json
{
  "operationName": "getShowMetadata",
  "variables": { "showUri": "spotify:show:YOUR_SHOW_ID" },
  "extensions": {
    "persistedQuery": {
      "version": 1,
      "sha256Hash": "<64-hex hash of the registered document>"
    }
  }
}
```

- `query` フィールドは送らない。拡張と一緒に `"query": ""` を送ると、2026-11-09 は
  `400 Failed to parse payload` が返り、2026-12-24 は同じリクエストが受理された。
  挙動が安定しないので、このフィールドは付けない。
- ハッシュが固定するのは**ドキュメント**であって、変数ではない。登録済みドキュメントが
  宣言している変数は自由に設定できる — たとえば `getEpisodeTotalByMetric` や
  `getShowTopEpisodesByMetric` の `$metricType` には、指標 enum の任意の値を渡せる。
- フィールドの追加や削除はできない。欲しいフィールドを選択している登録済みドキュメントが
  なければ、そのフィールドには到達できない。

### サーバーの応答

| 送ったもの | 結果 |
|----------|------|
| 生の `query` 文字列（拡張なし） | `{"errors":[{"message":"PersistedQueryIdMissing", …}]}` |
| 自分のクエリから自分で計算したハッシュを付けた拡張 | `{"errors":[{"message":"Persisted query not found","extensions":{"classification":"PersistedQueryNotFound"}}]}` |
| 拡張**と** `"query": ""` | 2026-11-09 は HTTP 400 `Failed to parse payload`、2026-12-24 は受理（通常のレスポンス） |
| 登録済みの `operationName` + 登録済みのハッシュ | 通常の `{"data": …}` レスポンス |

認証には影響しない。`PersistedQuery*` エラーは認証エラーでは**ない** — Bearer トークンは
受理されている。

!!! warning "失敗した呼び出しが空の結果に見える"
    これらのエラーは `errors` 配列として返り、HTTP 200 で `data` キーがないことも多い。
    `resp.json().get("data", {})… or 0` のように書いたコードは、「呼び出しが拒否された」を
    黙って「値は 0」に変えてしまう。必ず先に `errors` を確認し、「取得に失敗」と「ゼロ」を
    区別すること。

### ハッシュの入手先 { #where-the-hashes-come-from }

登録済みドキュメント — クエリ AST 全体と**ハッシュ** — は、Web アプリの JavaScript
バンドルの中に入っていて、**ログインなしで**配信されている。

| 領域 | 入口ページ（匿名でも HTTP 200） | ドキュメントを持つバンドル | 操作数（2026-12-09） |
|------|-----------------------------------|---------------------------|--------------------|
| アナリティクス | `https://creators.spotify.com/analytics/show` | `microfrontend-analytics-cdn.spotifycdn.com/analytics/_next/static/chunks/pages/_app-*.js` | 101 |
| コメント／投票 | `https://creators.spotify.com/interactivity/show` | `microfrontend-interactivity-cdn.spotifycdn.com/interactivity/_next/static/chunks/<number>-*.js`（`pages/_app` ではない — すべてのチャンクを走査する） | 36 |
| そのほか全部（エピソードエディタ・設定・収益化） | `https://creators.spotify.com/pod/dashboard/home` | `d1rx8vrt2hn1hc.cloudfront.net/builds/bundle-*.js` | 116 |

異なる操作は合計 245 件（query 185・mutation 60。いくつかの名前は複数のバンドルに現れる）。
変数付きの完全な一覧は[操作一覧](operations.md)ページにある。

各ドキュメントは、圧縮されたソース中で次の形で現れる。

```
{__meta__:{hash:"<sha256>"},kind:"Document",definitions:[{kind:"OperationDefinition",operation:"query",name:{kind:"Name",value:"getShowMetadata"}, …
```

最小限の抽出スクリプト：

```python
import re, requests

UA = {"User-Agent": "Mozilla/5.0"}
DOC = re.compile(
    r'__meta__:\{hash:"([0-9a-f]{64})"\},kind:"Document",definitions:\[\{'
    r'kind:"OperationDefinition",operation:"(?:query|mutation)",'
    r'name:\{kind:"Name",value:"(\w+)"'
)

def discover(page, chunk_pattern):
    html = requests.get(page, headers=UA, timeout=30).text
    hashes = {}
    for url in sorted(set(re.findall(chunk_pattern, html))):
        js = requests.get(url, headers=UA, timeout=120).text
        for sha, name in DOC.findall(js):
            hashes.setdefault(name, sha)
    return hashes

analytics = discover(
    "https://creators.spotify.com/analytics/show",
    r'https://[a-z0-9.-]+/analytics/_next/static/chunks/[^"\' ]+\.js',
)
```

リポジトリには、より完全な版
[`tools/s4c_pq.py`](https://github.com/higuchiki/spotify-for-creators-api/blob/main/tools/s4c_pq.py)
が入っている。3つのバンドルすべてに対応し、登録済みドキュメントを読みやすい GraphQL として
表示することもできる。

```bash
python tools/s4c_pq.py list                  # every operation with its variables
python tools/s4c_pq.py show getShowMetadata  # the registered document as GraphQL text
python tools/s4c_pq.py hashes > hashes.json  # {"operationName": "sha256", ...}
```

### ハッシュは入れ替わる

Spotify がそのドキュメントを変更するたびにハッシュは変わり、バンドルのファイル名も
Web アプリのリリースごとに変わる（アナリティクスの `_app` チャンクは 2026-11-09 には
`_app-d1051031f30691f4.js`、2026-12-09 には `_app-28d3091f9f688d7b.js` だった）。
ハッシュを恒久的にハードコードしないこと。堅牢なクライアントは次のようにする。

1. ローカルに `operationName → hash` の対応表を持つ。
2. `PersistedQueryNotFound` が返ったら、公開バンドルから**一度だけ**再抽出して再試行する。
3. バンドルから消えた操作は、削除されたものとして扱う。

### Python から登録済みの操作を呼ぶ

```python
import requests

GRAPHQL_URL = "https://creators-graph.spotify.com/v2/graph-pq"

def graphql(bearer, hashes, operation, variables):
    r = requests.post(
        GRAPHQL_URL,
        json={
            "operationName": operation,
            "variables": variables,
            "extensions": {
                "persistedQuery": {"version": 1, "sha256Hash": hashes[operation]}
            },
        },
        headers={
            "Authorization": f"Bearer {bearer}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        timeout=30,
    )
    r.raise_for_status()
    body = r.json()
    if body.get("errors"):
        raise RuntimeError(f"{operation}: {body['errors']}")
    return body["data"]

data = graphql(bearer, analytics, "getShowMetadata",
               {"showUri": "spotify:show:YOUR_SHOW_ID"})
```

---

## 共通ヘッダー

```python
headers = {
    "Authorization": f"Bearer {bearer}",
    "Content-Type": "application/json",
    "Accept": "application/json",
}
```

---

## 以降のページの読み方

このあとに続く内容は3種類あり、今日の時点での確からしさが異なる。

| 種類 | 場所 | 2026年10月の変更後の状態 |
|------|------|--------------------------|
| ブラウザトラフィックやバンドルから得た**操作名** | [オペレーション一覧](#operations-reference) | 名前が[操作一覧](operations.md)にまだ載っていれば呼べる。† の付いた名前は登録から外れている |
| 2026年6〜7月にライブで検証した**ネストしたアドホックなクエリ**（`query { showByShowUri { analytics(…) } }`） | [アナリティクス Query](#analytics-queries-verified)、`SHOW_SEGMENTED_AUDIENCE` などの節 | **書かれたとおりには送れなくなった。** 登録済みドキュメントの土台になっているスキーマを説明するものとして残っている |
| `mutation pinComment($commentUri: CommentUri!)` のような**シグネチャ** | コメントと投票の節 | 登録済みドキュメントの操作名と変数定義（選択フィールドは省略）。示した変数を付けて Persisted Query として送る |

どの操作についても、現在の正確なテキストは
`python tools/s4c_pq.py show <operationName>` で確認する。

---

## オペレーション一覧 { #operations-reference }

以下の表は、注釈付きで選んだ一部。† = 2026年5〜6月に取得したが、
**2026-12-09 時点ではどの公開バンドルにも無い**（改名・他の操作への統合・削除のいずれか）。
網羅的な生成リストは[操作一覧](operations.md)。

### ショーレベルの Query

ショーのアナリティクスページを開いたときに呼ばれる。

| 操作 | 種別 | 説明 |
|------|------|------|
| `getShowData` | query | ショーの基本情報 |
| `getShowTopEpisodes` | query | トップエピソードのランキング |
| `getShowTopClips` | query | トップクリップのランキング |
| `getShowAudienceAllPlatformsStats` † | query | 全プラットフォームの視聴統計 |
| `getShowAudienceAllPlatformsGeoStats` † | query | 地域別の視聴統計 |
| `getShowAudienceDemographicsStats` † | query | オーディエンスの属性 |
| `getShowAudienceDiscoveryStats` † | query | 発見経路の統計 |
| `getShowImpressionsSourcesStats` | query | ソース別のインプレッション |
| `getShowImpressionsTrendStats` | query | インプレッションの推移 |
| `getShowSmartlinksStats` | query | スマートリンクの統計 |
| `getShowChaptersOptIn` | query | チャプター機能のオプトイン状態 |
| `getShowPreviewsOptIn` | query | プレビュー機能のオプトイン状態 |
| `getShowTranscriptsOptIn` | query | トランスクリプト機能のオプトイン状態 |

### アナリティクス — 概要タブ

| 操作 | 種別 | 説明 |
|------|------|------|
| `getShowOnSpotifyStats` † | query | ショーの Spotify 統計（日付範囲の変更で発火） |
| `getShowOnSpotifyStatsNRT` † | query | ほぼリアルタイムの Spotify 統計 |
| `getShowOverviewStatsNRT` | query | ほぼリアルタイムのショー全体の統計 |
| `getPublishedEpisodeCount` | query | 公開済みエピソード数 |
| `getShowMetadata` | query | ショーのメタデータ＋全期間の再生数合計（2026年6月追加） |
| `getShowAllPlatformsStats` | query | 全プラットフォームの streams+downloads の平均（2026年6月追加） |
| `getShowAllPlatformsStatsNRT` | query | 全期間の streams+downloads の合計（2026年6月追加） |
| `getShowStreams` | query | Spotify ストリームの日次時系列（2026年6月追加） |
| `getShowStreamsNRT` | query | 期間内の Spotify ストリーム合計（2026年6月追加） |
| `getShowStreamsAndDownloadsDaily` | query | 全プラットフォームの streams+downloads を日次／週次／月次で（2026年6月追加） |
| `getPerformanceStats` | query | 再生数＋オーディエンス＋フォロワーの日次時系列（2026年6月追加） |
| `getPerformanceStatsNRT` | query | 再生数＋オーディエンス＋フォロワー数の合計と前期比（2026年6月追加） |
| `getShowTopEpisodesByImpressions` | query | ソース別内訳付きの、インプレッション順トップエピソード（2026年6月追加） |
| `getShowTopEpisodesByMetric` | query | 任意の EpisodeAnalyticsMetricType でのトップエピソード（2026年6月追加） |
| `getShowEpisodesByMetric` | query | エピソードごとの指標付き、ページング付きエピソード一覧（2026年6月追加） |
| `hasVideoEpisodes` | query | ショーに動画エピソードがあるか（2026年6月追加） |
| `getPermissionsForShow` | query | ショーに対する制作者の権限（2026年6月追加） |

### アナリティクス — エンゲージメントタブ（新規：2026年6月）

| 操作 | 種別 | 説明 |
|------|------|------|
| `getEngagementStats` | query | 視聴時間・平均視聴時間・コメント・フォロワー増減（日次時系列） |
| `getEngagementStatsNRT` | query | 視聴時間と平均視聴時間の合計と前期比 |
| `getEpisodeCompletionRates` | query | 最新10エピソードごとの完全再生率（7日間のウィンドウ） |
| `getShowRetention` | query | 前週比リテンション率の週次時系列 |
| `getEpisodeTimeSeriesByMetric` | query | 任意の EpisodeAnalyticsMetricType での、単一エピソードの時系列 |

### アナリティクス — オーディエンスタブ

| 操作 | 種別 | 説明 |
|------|------|------|
| `getShowAudienceDemographicsStats` † | query | 年齢・性別の内訳 |
| `getShowAudienceAllPlatformsGeoStats` † | query | 全プラットフォームの地域別内訳 |
| `getShowAudienceAllPlatformsStats` † | query | プラットフォーム横断の統計 |
| `getShowSegmentedAudienceTotal` | query | 新規／リピートのリスナー合計（2026年5月） |
| `getShowSegmentedAudience` | query | 合計**と**日次時系列を1つのドキュメントで（`…TimeSeries` 操作の後継） |
| `getShowPlaysByAge` / `getShowPlaysByGender` / `getShowPlaysByGeo` | query | 属性と地域の内訳（† の属性・地域の操作の後継） |
| `getShowPlaysAndDownloadsByGeo` / `getShowPlaysAndDownloadsPlatformsStats` | query | 全プラットフォームの地域と、アプリ／デバイスの内訳 |
| `getShowSegmentedAudienceTimeSeries` † | query | 新規／リピートのリスナーの日次時系列（2026年5月） |
| `getAudienceGrowthTimeSeries` † | query | コアファン／育成中／新規オーディエンスの日次時系列（2026年6月） |
| `getAudienceGrowthMetricSummary` † | query | コアファン指標のサマリーと前期比（2026年6月） |
| `getAudienceGrowthInsights` † | query | コアファンのインサイト：全体オーディエンスと比べたリテンションと視聴時間（2026年6月） |

### アナリティクス — ディスカバリータブ（新規：2026年6月）

| 操作 | 種別 | 説明 |
|------|------|------|
| `getShowDiscoveryFunnelStats` | query | Impressions → Plays → 平均完了率のファネルと転換率（2026年5月） |

### アナリティクス — ベンチマーク（新規：2026年6月）

| 操作 | 種別 | 説明 |
|------|------|------|
| `getBenchmarkTotal` | query | ショーとベンチマークのパーセンタイルの比較（合計、任意の BenchmarkMetricType） |
| `getBenchmarkTimeSeries` | query | ショーとベンチマークのパーセンタイルの時系列比較 |

### アナリティクス — AI インサイト（新規：2026年6月）

| 操作 | 種別 | 説明 |
|------|------|------|
| `generateAnalyticsInsight` | mutation | AI インサイトの生成を開始 |
| `getAnalyticsInsight` | query | ID で指定した生成済み AI インサイトを取得 |
| `submitAnalyticsInsightFeedback` | mutation | インサイトへの高評価／低評価のフィードバックを送信 |

### エピソードレベルの Query

エピソード詳細ページとアナリティクスページから呼ばれる。

| 操作 | 種別 | 説明 |
|------|------|------|
| `getEpisodeThumbnail` | query | エピソードのサムネイル URL |
| `getEpisodeChapters` | query | チャプターのデータ |
| `getEpisodeChaptersOptIn` | query | チャプター機能のオプトイン状態 |
| `getEpisodePreviews` | query | プレビュークリップのデータ |
| `getEpisodeTranscript` | query | トランスクリプトのテキスト |
| `getEpisodeTranscriptAvailability` | query | トランスクリプトが利用できるか |
| `getEpisodeTranscriptsOptIn` | query | トランスクリプト機能のオプトイン状態 |
| `getGuestsByEpisodeUri` | query | ゲストの情報 |
| `getTopicsByEpisodeUri` | query | トピックタグ |
| `getCrossContentLinksByEpisodeUri` | query | クロスコンテンツリンク |
| `getPollForEpisode` | query | 投票のデータ |
| `getCommentsForEpisode` | query | エピソードのコメント |
| `getCommentsOnForEpisode` | query | コメントが有効かどうか |
| `getBlockedUsersForShow` | query | ブロックしたユーザーの一覧 |
| `getEpisodePlaysTotal` | query | エピソードの再生数合計 |
| `getFeatureEligibility` | query | 機能の利用資格チェック（エピソード詳細ページから） |

### エピソード一覧ページ

| 操作 | 種別 | 説明 |
|------|------|------|
| `WebGetIndexedEpisodeList` | query | インデックス付きエピソード一覧 |
| `getEpisodesForShow` | query | ショーのエピソード一覧（投票ページで使用） |

**`getEpisodesForShow` の変数の例：**
```json
{
  "showUri": "spotify:show:YOUR_SHOW_ID",
  "pageSize": 15,
  "pageToken": ""
}
```

### エピソード作成・設定ページ

| 操作 | 種別 | 説明 |
|------|------|------|
| `getChaptersEligibility` | query | チャプターを使えるかどうか |
| `createEpisodeSmartlink` | mutation | エピソードのスマートリンクを作成 |
| `getEverboardingModal` | query | Everboarding モーダルの状態 |
| `getLatestCommentsForShow` | query | ショーの最新コメント（ダッシュボードホームのウィジェット）。変数：`showUri`・`primaryFilters`・`typeFilters`・`showCommentsPageSize` |
| `getShowsForUser` / `WebGetUserShows` | query | サインイン中のユーザーが管理できるすべてのショー — [下記](#getshowsforuser-list-all-shows-for-the-authenticated-user)を参照 |
| `updateEpisodeChapters`、`updateEpisodeChaptersOptIn`、`updateShowChaptersOptIn` | mutation | チャプター編集とオプトイン（名前はバンドルから。未実行） |
| `updateEpisodeTranscriptKnownKeywords`、`updateEpisodeTranscriptsOptIn`、`updateShowTranscriptsOptIn` | mutation | トランスクリプトのキーワード一覧とオプトイン（名前はバンドルから。未実行） |
| `updateCommentsOnForEpisode` | mutation | エピソード単位のコメント ON/OFF（名前はバンドルから。未実行） |
| `createBlockedWords` / `deleteBlockedWord` | mutation | コメントモデレーション用のブロックワード一覧（名前はバンドルから。未実行） |

### コメントページの Query

| 操作 | 種別 | 説明 |
|------|------|------|
| `getCommentsAcrossEpisodes` | query | 全エピソードを横断したすべてのコメント — [番組横断コメントの取得](#get-comments-for-a-show-cross-episode)を参照 |
| `getEpisodesWithSearch` | query | エピソード検索（コメントのフィルタ用） |
| `getEpisodesWithInfiniteScroll` | query | コメントページ用のページング付きエピソード一覧 |
| `getCommentSummariesByShow` / `getCommentsSummaryForEpisode` | query | AI によるコメント要約 |
| `GetCommentOrReply` | query | URI で指定した1件のコメントまたは返信 |
| `getReactionsListForComment` | query | コメントへのリアクション |
| `getTranslatedComment` | query | コメントの機械翻訳 |
| `createTopLevelComment` | mutation | ショーとしてトップレベルのコメントを投稿（`episodeUri`・`commentStr`） |
| `commentReactByCommentUri` / `unreactToComment` | mutation | ショーとしてコメントにリアクション |
| `markAllEpisodesAsRead` / `markEpisodeAsRead` / `markShowCommentsAsRead` / `markCommentSummariesAsSeen` | mutation | 未読状態の整理 |
| `unblockUserForShow` | mutation | `blockUserForShow` の逆（`showUri`・`username`） |

---

## アナリティクス Query（実測確定） { #analytics-queries-verified }

> 2026-06-11 に、本番ショーに対するスキーマのイントロスペクションとライブクエリで検証した。
> **過去の記録：** この節の生のクエリは、Persisted Query が必須になった時点（2026年10月）で
> 動かなくなった。登録済みドキュメントを見る限り、ここで説明しているスキーマは変わっていない。

### アーキテクチャ：アナリティクスはネストフィールド（トップレベル操作ではない）

`getPerformanceStats` のような操作名は、トップレベルの Query フィールドではなく
**登録済みドキュメントの名前**である。それらのドキュメントはどれも、同じネスト構造で
データに到達している。

- ショーレベル：`showByShowUri` → `Show.analytics(getShowAnalyticsRequest: …)`
- エピソードレベル（古いドキュメント）：`episodeByUri` → `Episode.analytics(getEpisodePlayCountRequest: …)`
- エピソードレベル（現行のアナリティクスのドキュメント）：`coreEpisode(coreEpisodeRequest: …)` → `analyticsBatch(batchGetEpisodeAnalyticsItem: …)`

!!! warning "イントロスペクションとアドホックなクエリは使えなくなった"
    2026年6月の時点では、`/v2/graph-pq` は完全なクエリ文字列と標準のイントロスペクションを
    受け付けていた。今はどちらも拒否される（`PersistedQueryIdMissing`）。ある指標を取るには、
    その指標を要求している登録済みの操作を探す — 指標を変数で受け取る `…ByMetric` 系の
    操作が最も融通が利く。

    | 操作 | 変数 |
    |------|------|
    | `getEpisodeTotalByMetric` | `episodeUri`、`metricType`、`window` |
    | `getEpisodeTimeSeriesByMetric` | `episodeUri`、`metricType`、`window`、`aggregationType`、`customDateRange` |
    | `getShowTopEpisodesByMetric` | `showUri`、`metricType`、`dateRangeWindow`、`customDateRange` |
    | `getShowEpisodesByMetric` | エピソードごとに指標を1つ付けた、ページング付きのエピソード一覧 |

### ショーレベルのアナリティクス

ネストしたリクエストの形（スキーマ資料 — 生のクエリとしては送れない）：

```graphql
query {
  showByShowUri(getShowByShowUriRequest: { showUri: "spotify:show:YOUR_SHOW_ID" }) {
    analytics(getShowAnalyticsRequest: {
      showAnalyticsMetricType: SHOW_STREAMS_AND_DOWNLOADS,
      aggregationType: AGGREGATION_TYPE_TOTAL,
      window: WINDOW_ALL_TIME
    }) {
      type
      startDate
      endDate
      followerCount
      analyticsValue {
        analyticsValue {
          __typename
          ... on SingleValueLong { value }
          ... on AudienceValue { totalAudienceSize foregroundAudienceSize foregroundAudiencePercent }
          ... on TimeSeriesValue {
            points {
              date
              value {
                ... on CountValueLong { value }
                ... on RatioValueFloat { value }
              }
            }
          }
        }
      }
    }
  }
}
```

`showUri` は `ShowUri` スカラー — 文字列 `"spotify:show:YOUR_SHOW_ID"` を渡す。

#### `ShowAnalyticsMetricType`（主要な値）

| enum 値 | 実際に測っているもの |
|--------|---------------------|
| `SHOW_PLAYS` | **Spotify のみ**の再生数（podcasters API の Spotify のみの starts 合計と一致） |
| `SHOW_STREAMS` | **Spotify のみ**のストリーム数（60秒以上の再生） |
| `SHOW_STREAMS_AND_DOWNLOADS` | **全プラットフォーム**の streams + downloads — ダッシュボードの「全プラットフォーム」の数字と一致 |
| `SHOW_PLAYS_AND_OFF_PLATFORM_DOWNLOADS` | **全プラットフォーム**の plays + downloads — 2026年6月以降のダッシュボードの看板指標。`SHOW_PLAYS_AND_DOWNLOADS` の現行名 |
| `SHOW_PLAYS_AND_OFF_PLATFORM_DOWNLOADS_AUDIENCE` | 上記の全プラットフォームのオーディエンス |
| `SHOW_PLAYS_AUDIENCE` | Spotify のみのオーディエンス |
| `SHOW_OFF_PLATFORM_DOWNLOADS_AUDIENCE` | プラットフォーム外ダウンロードのオーディエンス |
| `SHOW_PLAYS_AND_DOWNLOADS` | `SHOW_PLAYS_AND_OFF_PLATFORM_DOWNLOADS` の旧名。登録済みのドキュメントではもう使われていない |
| `SHOW_ALL_PLATFORMS_LISTENERS` | 全プラットフォームのユニークリスナー — **enum から削除された**（2026-11-09 確認）。`SHOW_PLAYS_AND_OFF_PLATFORM_DOWNLOADS_AUDIENCE` を使う |
| `SHOW_DOWNLOAD_LISTENERS` | ダウンロードのリスナー |
| `SHOW_OFF_PLATFORM_DOWNLOADS` | プラットフォーム外のダウンロード（RSS アプリなど） |
| `SHOW_LISTENERS` | ユニークリスナー（Spotify 範囲） |
| `SHOW_FOLLOWERS` | フォロワー数 |
| `AUDIENCE_SIZE` | オーディエンス規模（`AudienceValue` を返す） |

!!! warning "指標名は紛らわしい"
    汎用的な名前に反して、`SHOW_PLAYS` は私たちのテストでは podcasters API の
    **Spotify のみ**の starts 合計と一致した — 全プラットフォームの数字では*ない*。
    本当の全プラットフォームの数字は `*_AND_DOWNLOADS` 系の指標である。テスト用ショーでは、
    全プラットフォームの合計（`SHOW_STREAMS_AND_DOWNLOADS`）は Spotify のみの合計の
    およそ **1.6倍**だった。

!!! info "2026-06-11 に再生数の定義が変更された（30秒／AMP 標準）"
    上のテストは、Spotify のプラットフォーム変更と同じ 2026-06-11 に実施した。変更の
    発効前に走らせたのか後なのかは記録がない。この変更で
    再生は **30秒以上の視聴**（AMP 業界標準）と再定義され、ダッシュボードの看板指標は
    **Plays + Downloads** になった（Streams + Downloads は「参照用」）。上で述べた
    数値の関係（たとえば `SHOW_PLAYS` ≒ starts 合計）は、新しい定義では成り立たない
    可能性がある — [更新履歴](changelog.md)を参照。

!!! info "2026年11月に見つかった指標名の変更"
    同じエピソードを新旧どちらの名前で取っても、値は同一だった（2026-11-09）。

    | 旧名 | 現行名 |
    |------|--------|
    | `SHOW_PLAYS_AND_DOWNLOADS` | `SHOW_PLAYS_AND_OFF_PLATFORM_DOWNLOADS` |
    | `EPISODE_PLAYS_AND_DOWNLOADS` | `EPISODE_PLAYS_AND_OFF_PLATFORM_DOWNLOADS` |
    | `EPISODE_ALL_PLATFORMS_LISTENERS` | `EPISODE_PLAYS_AND_OFF_PLATFORM_DOWNLOADS_AUDIENCE` |

    同じ日のほかの観測：

    - 全プラットフォームの日次 plays + downloads = 日次 `SHOW_PLAYS` + 日次
      `SHOW_OFF_PLATFORM_DOWNLOADS`（どちらも `getPerformanceStats` が返す）。
      30日分の合計は、`getPerformanceStatsNRT` の30日合計と一致した。
    - `SHOW_IMPRESSIONS_FUNNEL`（Reached / Interested / Consumed）は、**登録済みの
      どのドキュメントも要求していない**ため、もう取得できない。
      `getShowDiscoveryFunnelStats` が後継で、完了率に加えてインプレッション数と
      再生数の**カウント**も返すようになった。
    - このページの表にしか出てこず、登録済みのどのドキュメントにも無い指標
      （たとえば `SHOW_LISTENERS`・`SHOW_DOWNLOAD_LISTENERS`・`AUDIENCE_SIZE`・
      `SHOW_WINDOWED_AVERAGE_COMPLETION_RATE`）は、指標を変数として受け取る操作を通してしか
      到達できない — しかも enum にまだ含まれていればの話で、これは再確認していない。

!!! tip "1回の呼び出しでエピソードごとのループが要らなくなる"
    全エピソードの `EPISODE_STREAMS_AND_DOWNLOADS` の合計は `SHOW_STREAMS_AND_DOWNLOADS` と
    等しい（私たちのテストでは 0.01% 未満の差で一致）。ショー全体の全プラットフォーム合計が
    欲しければ、ショーレベルの呼び出し1回で足りる — エピソードをループする必要はない。

#### `AggregationType`

| 値 | 説明 |
|----|------|
| `AGGREGATION_TYPE_TOTAL` | ウィンドウ全体の合計 |
| `AGGREGATION_TYPE_DAILY` | 日次の時系列 |
| `AGGREGATION_TYPE_WEEKLY` | 週次の時系列 |
| `AGGREGATION_TYPE_MONTHLY` | 月次の時系列 |

#### `AnalyticsWindow`

| 値 | 説明 |
|----|------|
| `WINDOW_ALL_TIME` | 全期間 |
| `WINDOW_LAST_SEVEN_DAYS` | 直近7日 |
| `WINDOW_LAST_THIRTY_DAYS` | 直近30日 |
| `WINDOW_LAST_NINETY_DAYS` | 直近90日 |
| `WINDOW_YEAR_TO_DATE` | 年初から現在まで |
| `WINDOW_CUSTOM` | 任意の範囲（`customDateRange: { startDate, endDate }` を渡す） |

### エピソードレベルのアナリティクス

ネストしたリクエストの形（スキーマ資料 — 生のクエリとしては送れない）：

```graphql
query {
  episodeByUri(getEpisodeRequest: { episodeUri: "spotify:episode:YOUR_EPISODE_ID" }) {
    title
    analytics(getEpisodePlayCountRequest: {
      episodeAnalyticsMetricType: EPISODE_STREAMS_AND_DOWNLOADS,
      aggregationType: AGGREGATION_TYPE_TOTAL,
      window: WINDOW_ALL_TIME
    }) {
      analyticsValue {
        analyticsValue {
          __typename
          ... on SingleValueLong { value }
        }
      }
    }
    analyticsStarts {
      startsCount  # Spotify-only starts (no arguments)
    }
  }
}
```

`episodeUri` は `EpisodeUri` スカラー — `"spotify:episode:YOUR_EPISODE_ID"` を渡す。

#### `EpisodeAnalyticsMetricType`（主要な値）

| enum 値 | 実際に測っているもの |
|--------|---------------------|
| `EPISODE_PLAYS` | 再生数（私たちのテストでは Spotify 範囲） |
| `EPISODE_STREAMS` | ストリーム数、60秒以上（Spotify のみ） |
| `EPISODE_LISTENERS` | ユニークリスナー |
| `EPISODE_ALL_PLATFORMS_LISTENERS` | 全プラットフォームのユニークリスナー — `EPISODE_PLAYS_AND_OFF_PLATFORM_DOWNLOADS_AUDIENCE` の旧名 |
| `EPISODE_STREAMS_AND_DOWNLOADS` | **全プラットフォーム**の streams + downloads |
| `EPISODE_PLAYS_AND_DOWNLOADS` | 全プラットフォームの plays + downloads — `EPISODE_PLAYS_AND_OFF_PLATFORM_DOWNLOADS` の旧名 |
| `EPISODE_PLAYS_AND_OFF_PLATFORM_DOWNLOADS` | **全プラットフォーム**の plays + downloads（現行名） |
| `EPISODE_PLAYS_AND_OFF_PLATFORM_DOWNLOADS_AUDIENCE` | 全プラットフォームのオーディエンス（現行名） |
| `EPISODE_PLAYS_AUDIENCE` | Spotify のみのオーディエンス |
| `EPISODE_PLAYS_BY_AGE` / `EPISODE_PLAYS_BY_GENDER` | 属性の内訳 |
| `EPISODE_COMMENTS` | コメント数 |
| `EPISODE_OFF_PLATFORM_DOWNLOADS` | プラットフォーム外のダウンロード |
| `EPISODE_DOWNLOAD_LISTENERS` | ダウンロードのリスナー |
| `EPISODE_PERFORMANCE` | オーディエンスのリテンション |

テスト用ショーの最近のエピソードでは、`EPISODE_STREAMS_AND_DOWNLOADS` は Spotify のみの
starts のおよそ **2.5倍**だった — RSS 配信のプラットフォーム（Apple Podcasts など）が、
初期の再生の大半を占めることがある。

---

## コメント Query

コメント関連の操作の大半は **interactivity** バンドルにある。番組・エピソード単位の設定
（`updateIsCommentsEnabledForShowByShowUri`・`updateModerationPolicy`・`getCommentsOnForEpisode`・
`updateCommentsOnForEpisode`）と `getLatestCommentsForShow` は **dashboard** バンドルにある
（[ハッシュの入手先](#where-the-hashes-come-from)を参照）。
コメントと投票の節にある GraphQL のスニペットは、登録済みドキュメントの**シグネチャ**
（操作名と変数定義・2026-12-09 時点）だけを示している。操作名にその変数を付けて Persisted Query として送る。

### エピソードのコメント取得

```graphql
# 登録済みドキュメントのシグネチャ。全文: python tools/s4c_pq.py show getCommentsForEpisode
query getCommentsForEpisode(
  $episodeUri: EpisodeUri!,
  $primaryFilters: [ListCommentPrimaryFilter!]!,
  $commentTypesFilters: [ListCommentTypeFilter!]!,
  $secondaryFilters: [ListCommentSecondaryFilter!]!,
  $repliesFilter: [ListCommentPrimaryFilter!]!,
  $pageSize: Int!,
  $pageToken: String
)
```

**`primaryFilters` の値：**

| 値 | 意味 |
|----|------|
| `LIST_COMMENT_PRIMARY_FILTER_PUBLISHED` | 公開済みのコメント |
| `LIST_COMMENT_PRIMARY_FILTER_NEEDS_REVIEW` | 審査待ちのコメント |

**`commentTypesFilters` の値：**

| 値 | 意味 |
|----|------|
| `LIST_COMMENT_TYPE_FILTER_ROOT` | ルート（トップレベル）のコメント |
| `LIST_COMMENT_TYPE_FILTER_REPLY` | 返信のコメント |

登録済みの変数の型（2026-12-09）：`$episodeUri: EpisodeUri!`、
`$primaryFilters: [ListCommentPrimaryFilter!]!`、
`$commentTypesFilters: [ListCommentTypeFilter!]!`、
`$secondaryFilters: [ListCommentSecondaryFilter!]!`、
`$repliesFilter: [ListCommentPrimaryFilter!]!`、`$pageSize: Int!`、
`$pageToken: String`（省略可 — ページを進めるには前回のレスポンスの
`nextPageToken` を渡す）。

**変数の例（全コメントの取得）：**
```json
{
  "episodeUri": "spotify:episode:1xouj0WrH2klavXKzDWZbq",
  "primaryFilters": [
    "LIST_COMMENT_PRIMARY_FILTER_PUBLISHED",
    "LIST_COMMENT_PRIMARY_FILTER_NEEDS_REVIEW"
  ],
  "commentTypesFilters": [
    "LIST_COMMENT_TYPE_FILTER_ROOT",
    "LIST_COMMENT_TYPE_FILTER_REPLY"
  ],
  "secondaryFilters": [],
  "repliesFilter": [
    "LIST_COMMENT_PRIMARY_FILTER_PUBLISHED",
    "LIST_COMMENT_PRIMARY_FILTER_NEEDS_REVIEW"
  ],
  "pageSize": 15
}
```

### 番組横断のコメント取得（全エピソード） { #get-comments-for-a-show-cross-episode }

*スキーマは 2026-06-23 に検証、2026-07-27 に訂正。Persisted Query での経路は
2026-11-09 に追加。*

`Show.showComments` を読む登録済みの操作は2つある。

| 操作 | バンドル | 変数 | 用途 |
|------|---------|------|------|
| `getCommentsAcrossEpisodes` | interactivity | `showUri`、`primaryFilters`、`commentTypeFilters`、`secondaryFilters`、`repliesFilter`、`pageSize`、`pageToken` | コメントページ全体 — ページング可、投稿者メタデータ・モデレーションのフラグ・返信数を返す |
| `getLatestCommentsForShow` | dashboard | `showUri`、`primaryFilters`、`typeFilters`、`showCommentsPageSize` | ホームページのウィジェット — 最新の数件のコメントと未読フラグ |

綴りに注意：ここでは `commentTypeFilters` だが、`getCommentsForEpisode` では
`commentTypesFilters`（**s** 付き）。

**`getCommentsAcrossEpisodes` の変数の例：**
```json
{
  "showUri": "spotify:show:YOUR_SHOW_ID",
  "primaryFilters": ["LIST_COMMENT_PRIMARY_FILTER_PUBLISHED"],
  "commentTypeFilters": ["LIST_COMMENT_TYPE_FILTER_ROOT"],
  "secondaryFilters": [],
  "repliesFilter": ["LIST_COMMENT_PRIMARY_FILTER_PUBLISHED"],
  "pageSize": 20,
  "pageToken": ""
}
```

レスポンスは `data.showByShowUri.showComments` で、`nextPageToken` と
`decoratedCommentOrReply[]` のリストを持つ。各項目に `commentUri`・`episodeUri`・
`isBlocked`・`isShowMember` があり、コメント本文は `oneOfCommentOrReply` の下にある。

!!! note "エピソードの公開日はこのレスポンスに含まれない"
    ここで返る `episode` オブジェクトには公開日がない。日付は `getEpisodesForShow`
    （`showUri`・`pageSize`・`pageToken` → `items[].publishedOn.seconds`）で調べ、
    エピソード URI で突き合わせる。

2026年7月に生のクエリで検証した、土台となるスキーマ（スキーマ資料 — 書かれたとおりには
もう送れない）：

> 2026-07-27 のスキーマ訂正は今も有効：`showComments` は `listShowCommentsRequest` 入力
> オブジェクトを受け取り、`decoratedCommentOrReply` の項目を返す — 以前の版に載せていた
> 簡略形の `primaryFilters:` / `comments{…}` ではない。

```graphql
query {
  showByShowUri(getShowByShowUriRequest: { showUri: "spotify:show:YOUR_SHOW_ID" }) {
    showComments(listShowCommentsRequest: {
      commentFilters: {
        primaryFilters: [LIST_COMMENT_PRIMARY_FILTER_PUBLISHED]
        typeFilters: [LIST_COMMENT_TYPE_FILTER_ROOT]
        secondaryFilters: []
      }
      sortOrder: LIST_COMMENT_SORT_ORDER_MOST_RECENT
      pagingInfo: { pageSize: 20, pageToken: "" }
    }) {
      decoratedCommentOrReply {
        episodeUri
        oneOfCommentOrReply {
          ... on DecoratedComment {
            commentUri
            commentStr
            createDate          # Long, Unix milliseconds
            oneOfAuthorDisplayMetadata {
              ... on UserAuthorDisplayMetadata {
                username        # opaque user id string
                userFullName    # display name shown in the S4C UI
                userCoverImageUrl
              }
            }
          }
        }
        episode {
          title
          publishedOn { seconds }
        }
      }
    }
  }
}
```

> **警告：** 2026年6月、`primaryFilters` に `LIST_COMMENT_PRIMARY_FILTER_NEEDS_REVIEW` を
> 含めると、`showComments` で `DataFetchingException` が起きた。`getCommentsAcrossEpisodes`
> で再テストするまでは、`LIST_COMMENT_PRIMARY_FILTER_PUBLISHED` だけを使うこと。
> （`getCommentsForEpisode` は両方の値を安全に受け付ける点と対照的。）

このクエリは、ショーの**全エピソード**のコメントを1回のリクエストで取得する —
収録前にコメントのダイジェストを作るのに便利。

#### コメント投稿者のメタデータ — 2026-07-27 発見

`DecoratedComment.oneOfAuthorDisplayMetadata` は、2つの型を取りうる**ユニオン**である。

| 型 | 意味 | フィールド |
|----|------|-----------|
| `UserAuthorDisplayMetadata` | リスナーのコメント | `username`、`userFullName`、`userCoverImageUrl` |
| `ShowAuthorDisplayMetadata` | ショー（制作者）が投稿したコメント | `showUri`、`showFullName`、`showCoverImageUrl` |

`userFullName` は Spotify アプリに表示される名前で、`username` は不透明な ID 文字列。
別に、生の ID を持つ `authorMetadata.oneOfAuthorMetadata` ユニオン
（`UserIdString` \| `ParentEntityUriString`）もある。

#### `DecoratedComment` の全フィールド一覧（2026-07-27 イントロスペクション）

`commentUri`、`parentEntityUri`、`entityUri`、`authorMetadata`、`createDate`
（Long）、`commentStr`、`language`、`initialModerationState`、`approvalDate`
（Long）、`numberOfReplies`（Int）、`hasParentEntityReacted`、
`hasParentEntityReplied`、`isAnySensitivityPolicyInitiallyViolated`、
`hasParentEntityPinned`、`containsBlockedWords`、`surfaceType`、
`oneOfAuthorDisplayMetadata`。

`hasParentEntityReplied` / `hasParentEntityPinned` は、返信スレッドを取得せずに
「未返信コメント」のダイジェストを作るのに便利。

---

### コメント返信の取得

```graphql
# 登録済みドキュメントのシグネチャ。全文: python tools/s4c_pq.py show GetCommentReplies
query GetCommentReplies(
  $episodeUri: EpisodeUri!,
  $parentCommentUri: String!,
  $primaryFilters: [ListCommentPrimaryFilter!]!,
  $pageToken: String,
  $pageSize: Int
)
```

登録済みドキュメントでは、`$pageSize: Int` と `$pageToken: String` は省略可。

**変数の例：**
```json
{
  "episodeUri": "spotify:episode:1xouj0WrH2klavXKzDWZbq",
  "primaryFilters": [
    "LIST_COMMENT_PRIMARY_FILTER_NEEDS_REVIEW",
    "LIST_COMMENT_PRIMARY_FILTER_PUBLISHED"
  ],
  "parentCommentUri": "spotify:comment:7cXkaBSy1gocZ0hAtS9WsJ",
  "pageSize": 15
}
```

### ピン留めコメントの取得

```graphql
# 登録済みドキュメントのシグネチャ。全文: python tools/s4c_pq.py show getPinnedCommentForEpisode
query getPinnedCommentForEpisode(
  $episodeUri: EpisodeUri!,
  $primaryFilters: [ListCommentPrimaryFilter!]!,
  $commentTypesFilters: [ListCommentTypeFilter!]!,
  $pageSize: Int!,
  $pageToken: String
)
```

**変数の例：**
```json
{
  "episodeUri": "spotify:episode:0QeJ1berqX4UL20FYKGsZT",
  "primaryFilters": ["LIST_COMMENT_PRIMARY_FILTER_PUBLISHED"],
  "commentTypesFilters": ["LIST_COMMENT_TYPE_FILTER_ROOT"],
  "pageSize": 3,
  "pageToken": ""
}
```

---

## コメント設定 Mutation

この2つの操作は、interactivity ではなく **dashboard** バンドルにある。

### コメントの有効化／無効化

```graphql
# 登録済みドキュメントのシグネチャ。全文: python tools/s4c_pq.py show updateIsCommentsEnabledForShowByShowUri
mutation updateIsCommentsEnabledForShowByShowUri(
  $showUri: ShowUri!,
  $isEnabled: Boolean!
)
```

```json
{
  "isEnabled": true,
  "showUri": "spotify:show:YOUR_SHOW_ID"
}
```

### モデレーションポリシーの設定

```graphql
# 登録済みドキュメントのシグネチャ。全文: python tools/s4c_pq.py show updateModerationPolicy
mutation updateModerationPolicy(
  $showUri: ShowUri!,
  $moderationSignal: ModerationSignal!,
  $moderationPolicy: ModerationPolicy!
)
```

| `moderationSignal` | 常に `"SENSITIVITY_OVERALL"` を使う |
|--------------------|--------------------------------------|

**`moderationPolicy` の値：**

| 値 | UI の表示 | 意味 |
|----|----------|------|
| `NO_FILTERING` | 低 | 審査待ちに回されるコメントはない |
| `SOME_FILTERING` | 標準 | 不適切な可能性のあるコメントが審査待ちになる |
| `MAXIMUM_FILTERING` | 高 | すべてのコメントが審査待ちになる |

---

## コメント管理 Mutation

コメント管理の mutation はすべて、テスト用ショーで **2026-05-26** に取得したライブの
ブラウザトラフィックから確認したもので、この節の mutation（承認・削除・返信・既読・
ピン留め・ピン留め解除・ブロック・スレッドの最終閲覧）は、2026-12-09 時点でもすべて
interactivity バンドルに登録されている。前の節の設定系の2つの mutation は dashboard
バンドルにある。Persisted Query が必須になって以降は、いずれも再実行していない。

### コメントの承認

```graphql
# 登録済みドキュメントのシグネチャ。全文: python tools/s4c_pq.py show publishCommentByCommentUri
mutation publishCommentByCommentUri(
  $commentUri: CommentUri!
)
```

```json
{ "commentUri": "spotify:comment:7cXkaBSy1gocZ0hAtS9WsJ" }
```

!!! note
    コメントを承認すると、`markCommentAsRead` も自動で呼ばれる
    （2つのリクエストが続けて送られる）。

### コメントの削除

```graphql
# 登録済みドキュメントのシグネチャ。全文: python tools/s4c_pq.py show deleteCommentByCommentUri
mutation deleteCommentByCommentUri(
  $commentUri: CommentUri!,
  $filter: DeleteCommentFilter!
)
```

**`filter` の値：**

| 値 | 用途 |
|----|------|
| `DELETE_COMMENT_FILTER_PUBLISHED` | 公開済みのコメントを削除 |
| `DELETE_COMMENT_FILTER_NEEDS_REVIEW` | 審査待ちのコメントを削除（推定。未確認） |

```json
{
  "commentUri": "spotify:comment:7cXkaBSy1gocZ0hAtS9WsJ",
  "filter": "DELETE_COMMENT_FILTER_PUBLISHED"
}
```

### コメントへの返信（制作者として）

```graphql
# 登録済みドキュメントのシグネチャ。全文: python tools/s4c_pq.py show createCommentReplyByCommentUri
mutation createCommentReplyByCommentUri(
  $parentCommentUri: CommentUri!,
  $replyStr: String!
)
```

```json
{
  "parentCommentUri": "spotify:comment:7cXkaBSy1gocZ0hAtS9WsJ",
  "replyStr": "Thank you for listening!"
}
```

!!! note
    返信はスレッド表示（`?thread={COMMENT_ID}` URL パラメータ）から送られる。返信の後は、
    スレッドを更新するために `GetCommentReplies` が自動で呼ばれる。

### コメントを既読にする

```graphql
# 登録済みドキュメントのシグネチャ。全文: python tools/s4c_pq.py show markCommentAsRead
mutation markCommentAsRead(
  $commentUri: CommentUri!
)
```

```json
{ "commentUri": "spotify:comment:7cXkaBSy1gocZ0hAtS9WsJ" }
```

承認・返信・削除の各操作と一緒に自動で呼ばれる。単独で呼ぶこともできる。

### コメントのピン留め

```graphql
# 登録済みドキュメントのシグネチャ。全文: python tools/s4c_pq.py show pinComment
mutation pinComment(
  $commentUri: CommentUri!
)
```

```json
{ "commentUri": "spotify:comment:0tHI8bJTfued8QR8E2Rv6B" }
```

!!! note
    - **公開済み**のコメントにだけ使える
    - ピン留めできるのは1エピソードにつき1件（UI の制約。API レベルでは未確認）
    - ピン留めの後、UI を更新するために `getPinnedCommentForEpisode` が呼ばれる

### ピン留めの解除

```graphql
# 登録済みドキュメントのシグネチャ。全文: python tools/s4c_pq.py show unPinComment
mutation unPinComment(
  $commentUri: CommentUri!
)
```

```json
{ "commentUri": "spotify:comment:0tHI8bJTfued8QR8E2Rv6B" }
```

### ユーザーのブロック

```graphql
# 登録済みドキュメントのシグネチャ。全文: python tools/s4c_pq.py show blockUserForShow
mutation blockUserForShow(
  $showUri: ShowUri!,
  $username: String!
)
```

```json
{
  "username": "21yafw4q377x3jpbbcohdh4py",
  "showUri": "spotify:show:YOUR_SHOW_ID"
}
```

!!! note
    - `username` は Spotify 内部のユーザー ID（形式：`21xxxxx`）。
      `getCommentsForEpisode` のレスポンスで、コメント／返信の
      `oneOfAuthorDisplayMetadata.username`（`UserAuthorDisplayMetadata`）から取得する。
    - ブロックは**ショー全体**（全エピソード）に適用される。
    - UI には、コメントを同時に削除するオプションが出る。選ぶと、同じリクエストバッチで
      `deleteCommentByCommentUri` が呼ばれる。
    - `unblockUserForShow` が同じ変数（`showUri`・`username`）で存在する —
      2026-12-09 に interactivity と dashboard のバンドルで確認。未実行。

### スレッドの制作者最終閲覧の更新

```graphql
# 登録済みドキュメントのシグネチャ。全文: python tools/s4c_pq.py show updateThreadCreatorLastSeen
mutation updateThreadCreatorLastSeen(
  $parentCommentUri: CommentUri!,
  $primaryFilters: [ListCommentPrimaryFilter!]!
)
```

```json
{
  "parentCommentUri": "spotify:comment:0tHI8bJTfued8QR8E2Rv6B",
  "primaryFilters": [
    "LIST_COMMENT_PRIMARY_FILTER_NEEDS_REVIEW",
    "LIST_COMMENT_PRIMARY_FILTER_PUBLISHED"
  ]
}
```

制作者が返信スレッドを開いたときに自動で呼ばれる。未読バッジを管理するため、制作者が
最後に見た時刻を記録する。

---

## コメント URI の形式

コメント関連の操作はすべて、コメントを URI で指定する。

```
spotify:comment:{COMMENT_ID}
```

例：`spotify:comment:7cXkaBSy1gocZ0hAtS9WsJ`

コメント ID は、`getCommentsForEpisode` のレスポンスから取得できる。

---

## コメント操作のまとめ

| 操作 | 誰が | API で自動化できるか |
|------|------|---------------------|
| コメント投稿（リスナー） | リスナー | できない（制作者側に投稿 UI がない） |
| コメント投稿（制作者） | 制作者 | できる — `createTopLevelComment`（`episodeUri`・`commentStr`。名前はバンドルから。未実行） |
| コメント取得（1エピソード） | 制作者 | できる — `getCommentsForEpisode` |
| コメント取得（ショー全体） | 制作者 | できる — `getCommentsAcrossEpisodes` |
| コメント承認 | 制作者 | できる — `publishCommentByCommentUri` |
| コメント削除 | 制作者 | できる — `deleteCommentByCommentUri` |
| 返信（制作者） | 制作者 | できる — `createCommentReplyByCommentUri` |
| コメントの有効化／無効化 | 制作者 | できる — `updateIsCommentsEnabledForShowByShowUri` |
| モデレーションレベルの設定 | 制作者 | できる — `updateModerationPolicy` |
| コメントのピン留め | 制作者 | できる — `pinComment` |
| ピン留めの解除 | 制作者 | できる — `unPinComment` |
| ユーザーのブロック | 制作者 | できる — `blockUserForShow` |
| ブロックの解除 | 制作者 | できる — `unblockUserForShow`（未実行） |
| コメントへのリアクション | 制作者 | できる — `commentReactByCommentUri` / `unreactToComment`（未実行） |
| 承認の取り消し（審査待ちに戻す） | 制作者 | **できない — UI にも API にもない** |

---

## 投票 Mutation

### 投票の作成または更新（Upsert）

```graphql
# 登録済みドキュメントのシグネチャ。全文: python tools/s4c_pq.py show createPollForEpisode
mutation createPollForEpisode(
  $episodeUri: EpisodeUri!,
  $question: String!,
  $openingDate: Long!,
  $closingDate: Long!,
  $type: PollType!,
  $options: [NewPollOptionInput!]!
)
```

!!! note
    投票の作成と更新は**同じ mutation**（upsert の挙動）を使う。
    `updatePollForEpisode` のような別の mutation はない。

**変数の例：**
```json
{
  "episodeUri": "spotify:episode:1xouj0WrH2klavXKzDWZbq",
  "question": "What is your favourite podcast genre?",
  "options": [
    { "description": "Talk shows" },
    { "description": "News / information" }
  ],
  "type": "SINGLE_CHOICE",
  "openingDate": 1779721200,
  "closingDate": 1780412399
}
```

| パラメータ | 制約 |
|-----------|------|
| `question` | 最大140文字 |
| `options` | 最小2、最大7。各 `description` は最大50文字 |
| `type` | `"SINGLE_CHOICE"` または `"MULTIPLE_CHOICE"` |
| `openingDate` / `closingDate` | 秒単位の Unix タイムスタンプ（登録済みドキュメントでは `Long!` と宣言されている） |

登録済みの変数の型（2026-12-09）：`$episodeUri: EpisodeUri!`、
`$question: String!`、`$openingDate: Long!`、`$closingDate: Long!`、
`$type: PollType!`、`$options: [NewPollOptionInput!]!`。

### 投票の削除

```graphql
# 登録済みドキュメントのシグネチャ。全文: python tools/s4c_pq.py show deletePollForEpisode
mutation deletePollForEpisode(
  $episodeUri: EpisodeUri!
)
```

```json
{ "episodeUri": "spotify:episode:1xouj0WrH2klavXKzDWZbq" }
```

!!! warning
    投票を削除すると、すでに投じられた票もすべて削除される。

---

## 2026年5月の指標（生のクエリの時代）

以下の3つの指標の節は、2026年6月にネストした生のクエリで検証したもの。そのクエリは今では
スキーマ資料である。同じデータを返す登録済みの操作は、`getShowSegmentedAudience` /
`getShowSegmentedAudienceTotal` と `getShowDiscoveryFunnelStats`。

### `SHOW_SEGMENTED_AUDIENCE` — オーディエンスのセグメント（新規：2026年5月）

> 2026-06-12 に検証。2026年5月のダッシュボード刷新で追加された（Investor Day の
> 発表と連動していると見られる）。

S4C ダッシュボードの「オーディエンスセグメント」ビューに対応する。新規リスナーと
リピートリスナーの内訳を返す。

#### 合計（集計）クエリ

```graphql
query {
  showByShowUri(getShowByShowUriRequest: { showUri: "spotify:show:YOUR_SHOW_ID" }) {
    analytics(getShowAnalyticsRequest: {
      showAnalyticsMetricType: SHOW_SEGMENTED_AUDIENCE,
      aggregationType: AGGREGATION_TYPE_TOTAL,
      window: WINDOW_LAST_NINETY_DAYS
    }) {
      analyticsValue {
        analyticsValue {
          __typename
          ... on SegmentedAudienceValue {
            totalAudience
            newAudience
            returningAudience
          }
        }
      }
    }
  }
}
```

**レスポンスの型：** `SegmentedAudienceValue`

| フィールド | 型 | 説明 |
|-----------|-----|------|
| `totalAudience` | `Long` | 期間のユニークリスナー（Spotify 範囲） |
| `newAudience` | `Long` | この期間に初めてショーを聴いたリスナー |
| `returningAudience` | `Long` | この期間より前からショーを知っていたリスナー |

#### 日次時系列クエリ

```graphql
query {
  showByShowUri(getShowByShowUriRequest: { showUri: "spotify:show:YOUR_SHOW_ID" }) {
    analytics(getShowAnalyticsRequest: {
      showAnalyticsMetricType: SHOW_SEGMENTED_AUDIENCE,
      aggregationType: AGGREGATION_TYPE_DAILY,
      window: WINDOW_LAST_NINETY_DAYS
    }) {
      analyticsValue {
        analyticsValue {
          __typename
          ... on TimeSeriesValue {
            points {
              date
              value {
                ... on SegmentedAudienceValue {
                  totalAudience
                  newAudience
                  returningAudience
                }
              }
            }
          }
        }
      }
    }
  }
}
```

**注：** `aggregationType` が `AGGREGATION_TYPE_DAILY` のときの戻り値の型は
`TimeSeriesValue` で、各 `points[].value` は `SegmentedAudienceValue` に解決される
— 上に示したとおり、インラインフラグメントが必要。

#### 指標のセマンティクス — 検証済みの非対称性（重要）

`newAudience` と `returningAudience` は、数え方の根本が異なる。

| 指標 | 数え方 | 日次値の合計と期間合計の関係 |
|------|--------|-----------------------------|
| `newAudience` | 期間内ユニーク — 何日現れても、リスナーは**1回**だけ数える | 日次合計は期間合計と**等しい** |
| `returningAudience` | 日次カウント — リピートリスナーは聴いた**日ごとに**数える | 日次合計は期間合計より**はるかに大きい**（たとえば90日窓で約9倍） |
| `totalAudience` | 期間内ユニークのリスナー | 日次合計は期間合計より**大きい**（1人のリスナーが複数の日に現れうるため） |

**検証方法（2026-06-12 確認）：** 90日分の時系列のすべての日で
`newAudience + returningAudience == totalAudience` が厳密に成り立ち、データの内部整合性を
確認した。

!!! warning "日次の `returningAudience` を足して期間合計を出さない"
    日次の `returningAudience` は、リピートリスナーを聴いた日ごとに1回数える。90日分を
    足すと、ユニークリスナー数ではなく、のべ視聴日数になる。期間内ユニークの数字には
    `AGGREGATION_TYPE_TOTAL` を使う。

---

### `SHOW_DISCOVERY_FUNNEL` — Impressions → Plays ファネル（新規：2026年5月）

> 2026-06-12、`SHOW_SEGMENTED_AUDIENCE` の作業と並行して観測。

前期比の値付きで、Impressions → Plays → 平均完了率のファネルを返す。

```graphql
query {
  showByShowUri(getShowByShowUriRequest: { showUri: "spotify:show:YOUR_SHOW_ID" }) {
    analytics(getShowAnalyticsRequest: {
      showAnalyticsMetricType: SHOW_DISCOVERY_FUNNEL,
      aggregationType: AGGREGATION_TYPE_TOTAL,
      window: WINDOW_LAST_NINETY_DAYS
    }) {
      analyticsValue {
        analyticsValue {
          __typename
          ... on DiscoveryFunnelValue {
            steps {
              stepName
              displayName
              conversionRateToNext
              stepValue {
                __typename
                ... on CountValueLong { countValue: value }
                ... on RatioValueFloat { ratioValue: value }
              }
              periodOverPeriodPercentageDiff
            }
          }
        }
      }
    }
  }
}
```

**`DiscoveryFunnelStep` のフィールド：**

| フィールド | 型 | 説明 |
|-----------|-----|------|
| `stepName` | `String` | 内部名（`"impressions"`・`"plays"`・`"average_completion_rate"`） |
| `displayName` | `String` | 人が読むラベル（`"Impressions"`・`"Plays"`・`"Average Completion Rate"`） |
| `stepValue` | union | カウント（impressions・plays）は `CountValueLong { value }`、率は `RatioValueFloat { value }`。ステップに直接の `value` フィールドは**無い** — このページの以前の版は誤りだった |
| `conversionRateToNext` | `Float` | ステップ間の転換率（例：`0.15` = インプレッションから再生への転換率 15%） |
| `periodOverPeriodPercentageDiff` | `Float` | 直前の同じ長さの期間との変化（例：`0.42` = +42%） |

---

### `SHOW_WINDOWED_AVERAGE_COMPLETION_RATE` — 期間の平均完了率（新規：2026年5月）

> 2026-06-12 に観測。

ウィンドウ内の全エピソードにわたる平均完了率を、`PercentageValueFloat`
（例：`0.60` = 60%）で返す。

```graphql
query {
  showByShowUri(getShowByShowUriRequest: { showUri: "spotify:show:YOUR_SHOW_ID" }) {
    analytics(getShowAnalyticsRequest: {
      showAnalyticsMetricType: SHOW_WINDOWED_AVERAGE_COMPLETION_RATE,
      aggregationType: AGGREGATION_TYPE_TOTAL,
      window: WINDOW_LAST_NINETY_DAYS
    }) {
      analyticsValue {
        analyticsValue {
          __typename
          ... on PercentageValueFloat {
            value
          }
        }
      }
    }
  }
}
```

これは、エピソードレベルの `EPISODE_PERFORMANCE`（オーディエンスのリテンション曲線）とは
別物。また、ストリーム／starts から導いた `completion_rate` とも別物で、ウィンドウ全体に
わたる集計平均である。

---

### `Show` 型の新フィールド — 存在確認済み・未テスト（2026年5月）

次のフィールドは、2026年5月の更新で `Show` 型に追加された。2026年6月にイントロスペクションで
スキーマに現れたが、ライブクエリでは**テストしていない**。しかも今はイントロスペクションが
使えず、再確認もできない。注意して扱うこと。

**スポンサーシップ：**

| フィールド | 戻り値の型 | 備考 |
|-----------|-----------|------|
| `sponsorshipAnalytics` | `ShowSponsorshipAnalytics` | スポンサーシップのアナリティクス |
| `listSponsorships` | `ListSponsorshipsResponse` | スポンサーシップの一覧 |

---

## エンゲージメントタブのクエリ（新規：2026年6月）

> 2026-06-12 に、S4C アナリティクスの JavaScript バンドル
> （`microfrontend-analytics-cdn.spotifycdn.com`）から GraphQL の AST を抽出・再構成して
> 取得した。すべてのクエリが本番バンドルに存在することは確認済みだが、すべてのクエリを
> ライブで実行して検証したわけではない。
>
> **2026-12-09 更新：** ここから Enum リファレンスまでの間で、各操作の GraphQL ブロックに
> 「2026-12-09 時点の登録済みドキュメント」と添えてあるものは、6月の再構成ではなく、
> その日に公開バンドルから取った**現行の**ドキュメントである。前後の説明文・レスポンスの
> 注記・Enum の説明は2026年6月のまま。`getAudienceGrowth*` の3つの操作と
> `getShowSegmentedAudienceTimeSeries` はもう登録されていない。それらは6月の再構成を
> 残し、その旨を明記してある。Spotify はこれらのドキュメントを随時編集するので、その日の
> テキストは `python tools/s4c_pq.py show <operation>` で取ること。

### `getEngagementStats` — エンゲージメントの日次時系列

エンゲージメントタブを開いたときに呼ばれる。視聴時間・平均視聴時間・コメント・
フォロワー増減の日次時系列データを返す。

*2026-12-09 時点の登録済みドキュメント（公開バンドルから復元）。変数：`$showUri: ShowUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$hasComments: Boolean!`。*

```graphql
query getEngagementStats($showUri: ShowUri!, $dateRangeWindow: AnalyticsWindow!, $customDateRange: CustomDateRangeInput, $hasComments: Boolean!) {
  showByShowUri(getShowByShowUriRequest: {showUri: $showUri}) {
    uri
    consumptionTimeDaily: analytics(getShowAnalyticsRequest: {showAnalyticsMetricType: SHOW_CONSUMPTION, aggregationType: AGGREGATION_TYPE_DAILY, window: $dateRangeWindow, customDateRange: $customDateRange}) {
      startDate
      endDate
      analyticsValue {
        analyticsValue {
          __typename
          ... on TimeSeriesValue {
            points {
              date
              endDate
              value {
                __typename
                ... on ConsumptionValue {
                  totalConsumptionHours
                }
              }
            }
          }
        }
      }
    }
    avgConsumptionTimeDaily: analytics(getShowAnalyticsRequest: {showAnalyticsMetricType: SHOW_AVERAGE_CONSUMPTION_TIME, aggregationType: AGGREGATION_TYPE_DAILY, window: $dateRangeWindow, customDateRange: $customDateRange}) {
      startDate
      endDate
      analyticsValue {
        analyticsValue {
          __typename
          ... on TimeSeriesValue {
            points {
              date
              endDate
              value {
                __typename
                ... on ConsumptionValue {
                  totalConsumptionHours
                }
              }
            }
          }
        }
      }
    }
    commentsDaily: analytics(getShowAnalyticsRequest: {showAnalyticsMetricType: SHOW_COMMENTS, aggregationType: AGGREGATION_TYPE_DAILY, window: $dateRangeWindow, customDateRange: $customDateRange}) @include(if: $hasComments) {
      startDate
      endDate
      analyticsValue {
        analyticsValue {
          __typename
          ... on TimeSeriesValue {
            points {
              date
              endDate
              value {
                __typename
                ... on CountValueLong {
                  value
                }
              }
            }
          }
        }
      }
    }
    followersDaily: analytics(getShowAnalyticsRequest: {showAnalyticsMetricType: SHOW_FOLLOWERS, aggregationType: AGGREGATION_TYPE_DAILY, window: $dateRangeWindow, customDateRange: $customDateRange}) {
      startDate
      endDate
      analyticsValue {
        analyticsValue {
          __typename
          ... on TimeSeriesValue {
            points {
              date
              endDate
              value {
                __typename
                ... on CountValueLong {
                  value
                }
              }
            }
          }
        }
      }
    }
    followerGrowthDaily: analytics(getShowAnalyticsRequest: {showAnalyticsMetricType: SHOW_FOLLOWER_GROWTH, aggregationType: AGGREGATION_TYPE_DAILY, window: $dateRangeWindow, customDateRange: $customDateRange}) {
      startDate
      endDate
      analyticsValue {
        analyticsValue {
          __typename
          ... on TimeSeriesValue {
            points {
              date
              endDate
              value {
                __typename
                ... on CountValueLong {
                  value
                }
              }
            }
          }
        }
      }
    }
  }
}
```

**新しいレスポンスの型：**

| 型 | フィールド | 説明 |
|----|-----------|------|
| `ConsumptionValue` | `totalConsumptionHours` | 期間／日ごとの総視聴時間（時間単位） |
| `AverageConsumptionTimeValue` | `averageConsumptionSeconds` | リスナー1人あたりの平均視聴時間（秒単位）。**2026年6月にスキーマで確認。2026-12-09 時点でこれを選択する登録済みドキュメントは無い** |

**対応するダッシュボードの指標：**

| ダッシュボードのラベル | MetricType | レスポンスのフィールド |
|-----------------------|-----------|-----------------------|
| 視聴時間（総視聴時間） | `SHOW_CONSUMPTION` | `ConsumptionValue.totalConsumptionHours` |
| 平均視聴時間（リスナー1人あたりの平均視聴時間） | `SHOW_AVERAGE_CONSUMPTION_TIME` | 登録済みドキュメント（2026-12-09）は `avgConsumptionTimeDaily` / `avgConsumptionTimeTotal` で `ConsumptionValue.totalConsumptionHours` だけを選択している。この指標でその値が何を意味するかは未実測 |

### `getEngagementStatsNRT` — 期間合計（前期比付き）

時系列ではなく期間の集計合計を、指標ごとの `periodOverPeriodPercentageDiff` 付きで返す。
`getEngagementStats` のほぼリアルタイム（NRT）版。

*2026-12-09 時点の登録済みドキュメント（公開バンドルから復元）。変数：`$showUri: ShowUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$includePeriodComparison: Boolean!`, `$hasComments: Boolean!`。*

```graphql
query getEngagementStatsNRT($showUri: ShowUri!, $dateRangeWindow: AnalyticsWindow!, $customDateRange: CustomDateRangeInput, $includePeriodComparison: Boolean!, $hasComments: Boolean!) {
  showByShowUri(getShowByShowUriRequest: {showUri: $showUri}) {
    uri
    consumptionTimeTotal: analytics(getShowAnalyticsRequest: {showAnalyticsMetricType: SHOW_CONSUMPTION, aggregationType: AGGREGATION_TYPE_TOTAL, window: $dateRangeWindow, customDateRange: $customDateRange, includePeriodComparison: $includePeriodComparison}) {
      analyticsValue {
        analyticsValue {
          __typename
          ... on ConsumptionValue {
            totalConsumptionHours
          }
        }
        periodOverPeriodPercentageDiff
      }
    }
    avgConsumptionTimeTotal: analytics(getShowAnalyticsRequest: {showAnalyticsMetricType: SHOW_AVERAGE_CONSUMPTION_TIME, aggregationType: AGGREGATION_TYPE_TOTAL, window: $dateRangeWindow, customDateRange: $customDateRange, includePeriodComparison: $includePeriodComparison}) {
      analyticsValue {
        analyticsValue {
          __typename
          ... on ConsumptionValue {
            totalConsumptionHours
          }
        }
        periodOverPeriodPercentageDiff
      }
    }
    commentsTotal: analytics(getShowAnalyticsRequest: {showAnalyticsMetricType: SHOW_COMMENTS, aggregationType: AGGREGATION_TYPE_TOTAL, window: $dateRangeWindow, customDateRange: $customDateRange, includePeriodComparison: $includePeriodComparison}) @include(if: $hasComments) {
      analyticsValue {
        analyticsValue {
          __typename
          ... on SingleValueLong {
            value
          }
        }
        periodOverPeriodPercentageDiff
      }
    }
    followerGrowthTotal: analytics(getShowAnalyticsRequest: {showAnalyticsMetricType: SHOW_FOLLOWER_GROWTH, aggregationType: AGGREGATION_TYPE_TOTAL, window: $dateRangeWindow, customDateRange: $customDateRange}) {
      analyticsValue {
        analyticsValue {
          __typename
          ... on SingleValueLong {
            value
          }
        }
      }
    }
  }
}
```

**重要なフィールド：** `analyticsValue.periodOverPeriodPercentageDiff` — ダッシュボードに
表示される `+36.6%` / `+7.4%` は、このフィールドが元になっている
（例：`0.366` = +36.6%）。

### `getShowRetention` — 前週比リテンション率

週次のリテンション率を返す：今週のリスナーのうち、前の週にも聴いていた人の割合。

*2026-12-09 時点の登録済みドキュメント（公開バンドルから復元）。変数：`$showUri: ShowUri!`, `$dateRangeWindow: AnalyticsWindow!`。*

```graphql
query getShowRetention($showUri: ShowUri!, $dateRangeWindow: AnalyticsWindow!) {
  showByShowUri(getShowByShowUriRequest: {showUri: $showUri}) {
    uri
    retentionWeekly: analytics(getShowAnalyticsRequest: {showAnalyticsMetricType: SHOW_RETENTION, aggregationType: AGGREGATION_TYPE_WEEKLY, window: $dateRangeWindow}) {
      startDate
      endDate
      analyticsValue {
        analyticsValue {
          __typename
          ... on TimeSeriesValue {
            points {
              date
              endDate
              value {
                __typename
                ... on RatioValueFloat {
                  value
                }
              }
            }
          }
        }
      }
    }
  }
}
```

**レスポンス：** `RatioValueFloat.value` — 0〜1 の浮動小数
（例：`0.537` = ダッシュボードに表示される 53.7% のリテンション率）。
90日間のリテンションのグラフを再現するには、`WINDOW_LAST_NINETY_DAYS` を
`AGGREGATION_TYPE_WEEKLY` と組み合わせる。

### `getEpisodeCompletionRates` — エピソードごとの完全再生率（最新10件）

最新10件の公開エピソードそれぞれについて、公開後最初の7日間で測った平均完全再生率を返す。

*2026-12-09 時点の登録済みドキュメント（公開バンドルから復元）。変数：`$showUri: ShowUri!`。*

```graphql
query getEpisodeCompletionRates($showUri: ShowUri!) {
  showByShowUri(getShowByShowUriRequest: {showUri: $showUri}) {
    uri
    latestEpisodes: episodesV2(listEpisodesV2Request: {sort: {sortBy: PUBLISHED_ON, sortOrder: DESC}, filter: PUBLISHED_EPISODES, pagination: {pageSize: 10}, episodeMetadataFieldMask: {paths: ["hosted_episode.title", "hosted_episode.published_on", "hosted_episode.uri", "non_hosted_episode.title", "non_hosted_episode.published_on", "non_hosted_episode.uri"]}}) {
      items {
        uri
        title
        publishedOn {
          seconds
        }
        completionRate: analyticsBatch(batchGetEpisodeAnalyticsItem: {episodeAnalyticsMetricType: EPISODE_AVERAGE_COMPLETION_RATE, aggregationType: AGGREGATION_TYPE_TOTAL, window: WINDOW_FIRST_SEVEN_DAYS}) {
          analyticsValue {
            analyticsValue {
              __typename
              ... on PercentageValueFloat {
                value
              }
            }
          }
        }
      }
    }
  }
}
```

**レスポンス：** `PercentageValueFloat.value` — 0〜1 の浮動小数
（例：`0.56` = 56% の完全再生率）。

**新しいウィンドウの値：** `WINDOW_FIRST_SEVEN_DAYS` — 「エピソードの完全再生率」の
グラフに使われる、公開後7日間のウィンドウ。

### `getEpisodeTimeSeriesByMetric` — エピソードの指標の時系列

単一のエピソードと任意の `EpisodeAnalyticsMetricType` について、時系列を返す。

*2026-12-09 時点の登録済みドキュメント（公開バンドルから復元）。変数：`$episodeUri: EpisodeUri!`, `$metricType: EpisodeAnalyticsMetricType!`, `$window: AnalyticsWindow!`, `$aggregationType: AggregationType!`, `$customDateRange: CustomDateRangeInput`。*

```graphql
query getEpisodeTimeSeriesByMetric($episodeUri: EpisodeUri!, $metricType: EpisodeAnalyticsMetricType!, $window: AnalyticsWindow!, $aggregationType: AggregationType!, $customDateRange: CustomDateRangeInput) {
  coreEpisode(coreEpisodeRequest: {episodeUri: $episodeUri}) {
    analyticsBatch(batchGetEpisodeAnalyticsItem: {episodeAnalyticsMetricType: $metricType, aggregationType: $aggregationType, window: $window, customDateRange: $customDateRange}) {
      startDate
      endDate
      analyticsValue {
        analyticsValue {
          __typename
          ... on TimeSeriesValue {
            points {
              date
              value {
                __typename
                ... on CountValueLong {
                  longValue: value
                }
                ... on ConsumptionValue {
                  totalConsumptionHours
                  foregroundConsumptionPercent
                }
                ... on RatioValueFloat {
                  floatValue: value
                }
              }
            }
          }
        }
      }
    }
  }
}
```

**注目点：** `ConsumptionValue` は、エピソードレベルでは `foregroundConsumptionPercent`
も公開している。

---

## オーディエンス成長クエリ（新規：2026年6月）

これらのクエリは、`Show` 型の `coreFanTimeSeries` / `coreFanMetricSummary` /
`coreFanInsight` フィールドを使う。オーディエンスは3つの層に分けられる：
**コアファン**（エンゲージメントが高い）、**育成中のオーディエンス**、
**新規オーディエンス**。

### `getAudienceGrowthTimeSeries` — コアファン層別の日次時系列

!!! warning "登録から外れている"
    この操作は2026年6月のバンドルにはあったが、**2026-12-09 時点ではどの公開バンドルにも無い**ため、もう呼べない。下の復元は参考として残す。

```graphql
query getAudienceGrowthTimeSeries(
  $showUri: ShowUri!,
  $startDate: String!,
  $endDate: String!
) {
  showByShowUri(getShowByShowUriRequest: {showUri: $showUri}) {
    coreFanTimeSeries(getCoreFanTimeSeriesRequest: {
      startDate: $startDate,
      endDate: $endDate
    }) {
      timeSeries {
        date
        coreFans
        coreFansPercent
        developingAudience
        developingAudiencePercent
        newAudience
        newAudiencePercent
        totalAudience
        totalAudiencePercent
      }
    }
  }
}
```

**変数：** `startDate` / `endDate` は `"YYYY-MM-DD"` 文字列（ほとんどのアナリティクスクエリと
違い、`AnalyticsWindow` enum の値ではない）。

**オーディエンスの層：**

| フィールド | 説明 |
|-----------|------|
| `coreFans` | エンゲージメントの高いリスナー（完全な定義は非公開） |
| `developingAudience` | エンゲージメントが高まりつつあるリスナー |
| `newAudience` | 期間内に初めて聴いたリスナー |
| `totalAudience` | すべてのユニークリスナー |
| `*Percent` フィールド | 各層の `totalAudience` に対する割合 |

### `getAudienceGrowthMetricSummary` — コアファンのサマリーと前期比

!!! warning "登録から外れている"
    この操作は2026年6月のバンドルにはあったが、**2026-12-09 時点ではどの公開バンドルにも無い**ため、もう呼べない。下の復元は参考として残す。

```graphql
query getAudienceGrowthMetricSummary(
  $showUri: ShowUri!,
  $startDate: String!,
  $endDate: String!,
  $isAllTime: Boolean!
) {
  showByShowUri(getShowByShowUriRequest: {showUri: $showUri}) {
    coreFanMetricSummary(getCoreFanMetricSummaryRequest: {
      startDate: $startDate,
      endDate: $endDate,
      isAllTime: $isAllTime
    }) {
      summary {
        newAudience
        newAudiencePercent
        developingAudience
        developingAudiencePercent
        coreFans
        coreFansPercent
        totalAudience
        totalAudiencePercent
        gainedCoreFans
        startDate
        endDate
        lookbackStartDate
        lookbackEndDate
      }
    }
  }
}
```

**`gainedCoreFans`** — 期間内に増えたコアファンの純増数。
`lookbackStartDate` / `lookbackEndDate` は、比較に使う直前の期間を表す。

### `getAudienceGrowthInsights` — コアファンの行動インサイト

!!! warning "登録から外れている"
    この操作は2026年6月のバンドルにはあったが、**2026-12-09 時点ではどの公開バンドルにも無い**ため、もう呼べない。下の復元は参考として残す。

```graphql
query getAudienceGrowthInsights(
  $showUri: ShowUri!,
  $startDate: String!,
  $endDate: String!
) {
  showByShowUri(getShowByShowUriRequest: {showUri: $showUri}) {
    coreFanInsight(getCoreFanInsightRequest: {
      startDate: $startDate,
      endDate: $endDate
    }) {
      insight {
        averageEpisodeRetentionCoreFansPercent
        averageEpisodeRetentionTotalAudiencePercent
        averageEpisodeRetentionDiffPercent
        averageConsumptionHoursCoreFans
        averageConsumptionHoursTotalAudience
        averageConsumptionHoursDiffPercent
      }
    }
  }
}
```

**目的：** コアファンが全体のオーディエンスとどう違う行動をするかを示す —
`averageEpisodeRetentionCoreFansPercent` と `averageConsumptionHoursCoreFans` が
その差を数値にする。

---

## ベンチマーククエリ（新規：2026年6月）

ベンチマーククエリは、あなたのショーの指標を、似たショーのパーセンタイル帯と比べる。

### `getBenchmarkTotal` — ベンチマーク合計

*2026-12-09 時点の登録済みドキュメント（公開バンドルから復元）。変数：`$showUri: ShowUri!`, `$window: AnalyticsWindow!`, `$benchmarkMetricType: BenchmarkMetricType!`, `$benchmarkEpisodePool: BenchmarkEpisodePool!`。*

```graphql
query getBenchmarkTotal($showUri: ShowUri!, $window: AnalyticsWindow!, $benchmarkMetricType: BenchmarkMetricType!, $benchmarkEpisodePool: BenchmarkEpisodePool!) {
  showByShowUri(getShowByShowUriRequest: {showUri: $showUri}) {
    benchmarkTotal: analytics(getShowAnalyticsRequest: {showAnalyticsMetricType: SHOW_BENCHMARK_EPISODE, aggregationType: AGGREGATION_TYPE_TOTAL, window: $window, benchmarkParams: {metricType: $benchmarkMetricType, episodePool: $benchmarkEpisodePool, percentiles: [20, 40, 50, 60, 80]}}) {
      analyticsValue {
        analyticsValue {
          __typename
          ... on BenchmarkTimeSeriesValue {
            points {
              label
              percentiles {
                percentile
                value
              }
            }
          }
        }
      }
    }
  }
}
```

### `getBenchmarkTimeSeries` — ベンチマークの推移

*2026-12-09 時点の登録済みドキュメント（公開バンドルから復元）。変数：`$showUri: ShowUri!`, `$window: AnalyticsWindow!`, `$benchmarkMetricType: BenchmarkMetricType!`, `$benchmarkEpisodePool: BenchmarkEpisodePool!`。*

```graphql
query getBenchmarkTimeSeries($showUri: ShowUri!, $window: AnalyticsWindow!, $benchmarkMetricType: BenchmarkMetricType!, $benchmarkEpisodePool: BenchmarkEpisodePool!) {
  showByShowUri(getShowByShowUriRequest: {showUri: $showUri}) {
    analytics(getShowAnalyticsRequest: {showAnalyticsMetricType: SHOW_BENCHMARK_EPISODE, aggregationType: AGGREGATION_TYPE_DAILY, window: $window, benchmarkParams: {metricType: $benchmarkMetricType, episodePool: $benchmarkEpisodePool, percentiles: [20, 40, 50, 60, 80]}}) {
      analyticsValue {
        analyticsValue {
          __typename
          ... on BenchmarkTimeSeriesValue {
            points {
              label
              percentiles {
                percentile
                value
              }
            }
          }
        }
      }
    }
  }
}
```

`getBenchmarkTotal` と同じ構造だが、`aggregationType: AGGREGATION_TYPE_DAILY` になる。

#### `BenchmarkMetricType` の enum 値

| 値 | 説明 |
|----|------|
| `BENCHMARK_ALL_PLATFORM_AUDIENCE` | 全プラットフォームのユニークオーディエンス |
| `BENCHMARK_AVG_CONSUMPTION_TIME` | 平均視聴時間 |
| `BENCHMARK_COMMENTS` | コメント数 |
| `BENCHMARK_CONSUMPTION_TIME` | 総視聴時間 |
| `BENCHMARK_EPISODE_COMPLETION_PERCENT` | エピソードの完全再生率 |
| `BENCHMARK_IMPRESSIONS` | インプレッション |
| `BENCHMARK_OFF_PLATFORM_AUDIENCE` | プラットフォーム外のオーディエンス |
| `BENCHMARK_OFF_PLATFORM_DOWNLOADS` | プラットフォーム外のダウンロード |
| `BENCHMARK_PLAYS` | 再生数 |
| `BENCHMARK_PLAYS_AND_DOWNLOADS` | 再生数 + ダウンロード |
| `BENCHMARK_RETENTION` | 前週比リテンション |
| `BENCHMARK_SPOTIFY_AUDIENCE` | Spotify のみのオーディエンス |
| `BENCHMARK_WATCH_TIME_PERCENT` | 視聴時間の割合（動画） |

#### `BenchmarkEpisodePool` の enum 値

| 値 | 説明 |
|----|------|
| `ALL_EPISODES` | ベンチマーク比較プールの全エピソード |
| `LAST_10_EPISODES` | 直近の10エピソードのみ |

---

## ディスカバリーファネルのクエリ（更新：2026年6月）

### `getShowDiscoveryFunnelStats`（名前付きオペレーション）

ブラウザは、ディスカバリーファネルの読み込みに名前付きオペレーション
`getShowDiscoveryFunnelStats` を使う。元になる指標は `SHOW_DISCOVERY_FUNNEL`
（文書化済み）。このクエリから、本番アプリが使っている正確なフィールド構造が分かる。

*2026-12-09 時点の登録済みドキュメント（公開バンドルから復元）。変数：`$showUri: ShowUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`。*

```graphql
query getShowDiscoveryFunnelStats($showUri: ShowUri!, $dateRangeWindow: AnalyticsWindow!, $customDateRange: CustomDateRangeInput) {
  showByShowUri(getShowByShowUriRequest: {showUri: $showUri}) {
    uri
    discoveryFunnel: analytics(getShowAnalyticsRequest: {showAnalyticsMetricType: SHOW_DISCOVERY_FUNNEL, aggregationType: AGGREGATION_TYPE_TOTAL, window: $dateRangeWindow, customDateRange: $customDateRange, includePeriodComparison: true}) {
      analyticsValue {
        analyticsValue {
          __typename
          ... on DiscoveryFunnelValue {
            steps {
              stepName
              displayName
              startDate
              endDate
              conversionRateToNext
              periodOverPeriodPercentageDiff
              stepValue {
                __typename
                ... on CountValueLong {
                  countValue: value
                }
                ... on RatioValueFloat {
                  ratioValue: value
                }
              }
            }
          }
        }
      }
    }
  }
}
```

**更新後の `DiscoveryFunnelStep` の構造（以前の文書から訂正）：**

| フィールド | 型 | 説明 |
|-----------|-----|------|
| `stepName` | `String` | `"impressions"`・`"plays"`・`"average_completion_rate"` |
| `displayName` | `String` | 人が読むラベル |
| `startDate` / `endDate` | `String` | このステップの日付範囲 |
| `conversionRateToNext` | `Float` | ステップ間の転換率 |
| `periodOverPeriodPercentageDiff` | `Float` | 直前の期間との変化 |
| `stepValue` | ユニオン | `CountValueLong`（インプレッション・再生）または `RatioValueFloat`（完了率） |

**注：** `stepValue` はフィールドのエイリアス（`countValue`・`ratioValue`）付きの
ユニオン型。以前の文書は `DiscoveryFunnelStep` に直接 `value` フィールドがあると
書いていたが、それは誤りだった。

---

## セグメント別オーディエンスのクエリ（更新：2026年6月）

ブラウザは、無名クエリではなく、名前付きオペレーション
`getShowSegmentedAudienceTotal` と `getShowSegmentedAudienceTimeSeries` を使う。

### `getShowSegmentedAudienceTotal`

*2026-12-09 時点の登録済みドキュメント（公開バンドルから復元）。変数：`$showUri: ShowUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`。*

```graphql
query getShowSegmentedAudienceTotal($showUri: ShowUri!, $dateRangeWindow: AnalyticsWindow!, $customDateRange: CustomDateRangeInput) {
  showByShowUri(getShowByShowUriRequest: {showUri: $showUri}) {
    uri
    segmentedAudienceTotal: analytics(getShowAnalyticsRequest: {showAnalyticsMetricType: SHOW_SEGMENTED_AUDIENCE, aggregationType: AGGREGATION_TYPE_TOTAL, window: $dateRangeWindow, customDateRange: $customDateRange}) {
      analyticsValue {
        analyticsValue {
          __typename
          ... on SegmentedAudienceValue {
            returningAudience
            newAudience
          }
        }
      }
    }
  }
}
```

### `getShowSegmentedAudienceTimeSeries`

!!! warning "登録から外れている"
    この操作は2026年6月のバンドルにはあったが、**2026-12-09 時点ではどの公開バンドルにも無い**ため、もう呼べない。下の復元は参考として残す。

```graphql
query getShowSegmentedAudienceTimeSeries(
  $showUri: ShowUri!,
  $dateRangeWindow: AnalyticsWindow!,
  $customDateRange: CustomDateRangeInput,
  $publishedAfter: TimestampInput,
  $publishedBefore: TimestampInput
) {
  showByShowUri(getShowByShowUriRequest: {showUri: $showUri}) {
    uri
    segmentedAudienceTimeSeries: analytics(getShowAnalyticsRequest: {
      showAnalyticsMetricType: SHOW_SEGMENTED_AUDIENCE,
      aggregationType: AGGREGATION_TYPE_DAILY,
      window: $dateRangeWindow,
      customDateRange: $customDateRange
    }) {
      startDate
      endDate
      analyticsValue {
        analyticsValue {
          __typename
          ... on TimeSeriesValue {
            points {
              date
              value {
                __typename
                ... on SegmentedAudienceValue {
                  returningAudience
                  newAudience
                  totalAudience
                }
              }
            }
          }
        }
      }
    }
  }
}
```

---

## 概要タブのクエリ（新規：2026年6月）

### `getShowStreamsAndDownloadsDaily` — 全プラットフォームの Streams+Downloads

*2026-12-09 時点の登録済みドキュメント（公開バンドルから復元）。変数：`$showUri: ShowUri!`, `$aggregationType: AggregationType!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`。*

```graphql
query getShowStreamsAndDownloadsDaily($showUri: ShowUri!, $aggregationType: AggregationType!, $dateRangeWindow: AnalyticsWindow!, $customDateRange: CustomDateRangeInput) {
  showByShowUri(getShowByShowUriRequest: {showUri: $showUri}) {
    uri
    streamsAndDownloadsDaily: analytics(getShowAnalyticsRequest: {showAnalyticsMetricType: SHOW_STREAMS_AND_DOWNLOADS, aggregationType: $aggregationType, window: $dateRangeWindow, customDateRange: $customDateRange}) {
      startDate
      endDate
      analyticsValue {
        analyticsValue {
          __typename
          ... on TimeSeriesValue {
            points {
              date
              endDate
              value {
                __typename
                ... on CountValueLong {
                  value
                }
              }
            }
          }
        }
      }
    }
  }
}
```

**注：** ここでは `$aggregationType` が変数になっている（ほとんどのクエリでは固定値）。
`AGGREGATION_TYPE_DAILY`・`AGGREGATION_TYPE_WEEKLY`・`AGGREGATION_TYPE_MONTHLY` のいずれかを渡す。

### `getShowTopEpisodesByMetric` — 任意の指標でのトップエピソード

*2026-12-09 時点の登録済みドキュメント（公開バンドルから復元）。変数：`$showUri: ShowUri!`, `$metricType: EpisodeAnalyticsMetricType!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`。*

```graphql
query getShowTopEpisodesByMetric($showUri: ShowUri!, $metricType: EpisodeAnalyticsMetricType!, $dateRangeWindow: AnalyticsWindow!, $customDateRange: CustomDateRangeInput) {
  showByShowUri(getShowByShowUriRequest: {showUri: $showUri}) {
    uri
    episodesV2(listEpisodesV2Request: {sort: {sortBy: PUBLISHED_ON, sortOrder: DESC}, filter: PUBLISHED_EPISODES, pagination: {pageSize: 250}, episodeMetadataFieldMask: {paths: ["hosted_episode.title", "hosted_episode.published_on", "hosted_episode.uri", "non_hosted_episode.title", "non_hosted_episode.published_on", "non_hosted_episode.uri"]}}) {
      items {
        uri
        title
        publishedOn {
          seconds
        }
        metric: analyticsBatch(batchGetEpisodeAnalyticsItem: {episodeAnalyticsMetricType: $metricType, aggregationType: AGGREGATION_TYPE_TOTAL, window: $dateRangeWindow, customDateRange: $customDateRange}) {
          analyticsValue {
            analyticsValue {
              __typename
              ... on SingleValueLong {
                value
              }
              ... on ConsumptionValue {
                totalConsumptionHours
              }
            }
          }
        }
      }
    }
  }
}
```

### `getShowTopEpisodesByImpressions` — インプレッションのソース別トップエピソード

インプレッション数順のトップエピソードを、インプレッションのソース別内訳付きで返す。

*2026-12-09 時点の登録済みドキュメント（公開バンドルから復元）。変数：`$showUri: ShowUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`。*

```graphql
query getShowTopEpisodesByImpressions($showUri: ShowUri!, $dateRangeWindow: AnalyticsWindow!, $customDateRange: CustomDateRangeInput) {
  showByShowUri(getShowByShowUriRequest: {showUri: $showUri}) {
    uri
    topEpisodesByImpressions: analytics(getShowAnalyticsRequest: {showAnalyticsMetricType: TOP_EPISODES_BY_IMPRESSIONS_FACETED, aggregationType: AGGREGATION_TYPE_TOTAL, window: $dateRangeWindow, customDateRange: $customDateRange}) {
      startDate
      endDate
      analyticsValue {
        analyticsValue {
          __typename
          ... on TopEpisodesFacetedValue {
            episodes {
              episodeUri
              episode {
                title
                publishedOn {
                  seconds
                }
              }
              facetedValue {
                totalValue
                impressionSourceBreakdown {
                  total
                  counts {
                    displayName
                    source
                    count
                  }
                }
              }
            }
          }
        }
      }
    }
  }
}
```

**新しい `ShowAnalyticsMetricType` の値：** `TOP_EPISODES_BY_IMPRESSIONS_FACETED`

---

## AI アナリティクスインサイト（新規：2026年6月）

S4C は、アナリティクスの傾向について AI によるインサイトを生成するようになった。

### `generateAnalyticsInsight` — AI インサイトの生成を開始

*2026-12-09 時点の登録済みドキュメント（公開バンドルから復元）。変数：`$generateInsightRequest: GenerateInsightRequestInput!`。*

```graphql
mutation generateAnalyticsInsight($generateInsightRequest: GenerateInsightRequestInput!) {
  generateAnalyticsInsight(generateInsightRequest: $generateInsightRequest) {
    insightId
    state
    payload
    generatedAt
  }
}
```

**レスポンスのフィールド：**

| フィールド | 型 | 説明 |
|-----------|-----|------|
| `insightId` | `String` | 一意の ID — `getAnalyticsInsight` でポーリングするときに使う |
| `state` | `String` | 生成の状態（例：`"PENDING"`・`"COMPLETE"`） |
| `payload` | `String` | 生成されたインサイトのテキスト（完了すると入る） |
| `generatedAt` | `String` | ISO タイムスタンプ |

### `getAnalyticsInsight` — 生成済みインサイトの取得

*2026-12-09 時点の登録済みドキュメント（公開バンドルから復元）。変数：`$showUri: ShowUri!`, `$insightId: String!`。*

```graphql
query getAnalyticsInsight($showUri: ShowUri!, $insightId: String!) {
  showByShowUri(getShowByShowUriRequest: {showUri: $showUri}) {
    analyticsInsight(getInsightRequest: {insightId: $insightId}) {
      insightId
      state
      payload
      generatedAt
    }
  }
}
```

### `submitAnalyticsInsightFeedback` — 高評価／低評価のフィードバック

*2026-12-09 時点の登録済みドキュメント（公開バンドルから復元）。変数：`$submitAnalyticsInsightFeedbackRequest: SubmitAnalyticsInsightFeedbackRequestInput!`。*

```graphql
mutation submitAnalyticsInsightFeedback($submitAnalyticsInsightFeedbackRequest: SubmitAnalyticsInsightFeedbackRequestInput!) {
  submitAnalyticsInsightFeedback(submitAnalyticsInsightFeedbackRequest: $submitAnalyticsInsightFeedbackRequest) {
    feedbackId
  }
}
```

---

## Enum 一覧の更新（2026年6月）

### `ShowAnalyticsMetricType` — 新しい値

| enum 値 | 説明 |
|--------|------|
| `SHOW_CONSUMPTION` | 総視聴時間 — `ConsumptionValue` を返す |
| `SHOW_AVERAGE_CONSUMPTION_TIME` | リスナー1人あたりの平均視聴時間 — `AverageConsumptionTimeValue` を返す |
| `SHOW_RETENTION` | 前週比リテンション率 — `TimeSeriesValue<RatioValueFloat>` を返す |
| `SHOW_BENCHMARK_EPISODE` | ベンチマーク比較 — `benchmarkParams` 引数が必要 |
| `SHOW_STREAMS_AND_DOWNLOADS_AVERAGE` | streams+downloads の移動平均 |
| `SHOW_STREAMS_AND_DOWNLOADS_BY_APP` | プラットフォーム別の分布（Apple・Spotify・Amazon など） |
| `SHOW_STREAMS_AND_DOWNLOADS_BY_DEVICE` | デバイス種別の分布 |
| `SHOW_STREAMS_AND_DOWNLOADS_BY_GEO_ALL_PLATFORMS` | 全プラットフォームを通した地域別の分布 |
| `TOP_EPISODES_BY_IMPRESSIONS_FACETED` | ソース別内訳付きの、インプレッション順トップエピソード |
| `SHOW_IMPRESSIONS_FACETED` | ソース別ファセット付きのインプレッション |
| `SHOW_STREAMS_FACETED` | ファセット付きのストリーム |
| `SHOW_FOLLOWER_GROWTH` | フォロワー増減の時系列 |

### `EpisodeAnalyticsMetricType` — 新しい値

| enum 値 | 説明 |
|--------|------|
| `EPISODE_AVERAGE_COMPLETION_RATE` | 平均完全再生率（0〜1 の浮動小数） — `WINDOW_FIRST_SEVEN_DAYS` を使う |
| `EPISODE_AVERAGE_CONSUMPTION_TIME` | リスナー1人あたりの平均視聴時間 |
| `EPISODE_CONSUMPTION` | 総視聴時間 |
| `EPISODE_AUDIENCE_SIZE` | オーディエンス規模 |
| `EPISODE_IMPRESSIONS` | インプレッション |
| `EPISODE_IMPRESSIONS_FACETED` | ファセット付きのインプレッション |
| `EPISODE_IMPRESSIONS_FUNNEL` | インプレッションのファネル |
| `EPISODE_IMPRESSIONS_TO_PLAYS_RATE` | インプレッションから再生への転換率 |
| `EPISODE_DISCOVERY_FUNNEL` | エピソードレベルのディスカバリーファネル |
| `EPISODE_PLAYS_FACETED` | ファセット付きの再生数 |
| `EPISODE_STREAMS_FACETED` | ファセット付きのストリーム |
| `EPISODE_RETENTION` | エピソードレベルのリテンション |
| `EPISODE_SPOTIFY_PLAYS_BY_COUNTRY` | 国別の Spotify 再生数 |

### `AnalyticsWindow` — 新しい値

| 値 | 説明 |
|----|------|
| `WINDOW_FIRST_SEVEN_DAYS` | エピソード公開後の最初の7日間 |
| `WINDOW_FIRST_THIRTY_DAYS` | エピソード公開後の最初の30日間 |
| `WINDOW_FIRST_SIXTY_DAYS` | エピソード公開後の最初の60日間 |
| `WINDOW_LAST_SIXTY_DAYS` | 直近60日 |
| `WINDOW_SINCE_PUBLISHED` | エピソード公開日から現在まで |
| `WINDOW_UNSPECIFIED` | 未指定のウィンドウ（全期間の平均に使われる） |

---

## 既知の制限

| 機能 | 状況 |
|------|------|
| アドホックなクエリとイントロスペクション | 2026年10月から拒否される — [リクエスト形式](#request-format)を参照。登録済みのドキュメントが選択しているフィールドにしか到達できない |
| `SHOW_IMPRESSIONS_FUNNEL`（Reached / Interested / Consumed） | もう登録済みのどのドキュメントも要求していない — 取得できない |
| トランスクリプトの編集 | ライブのトラフィックでは一度も取得できていない（テストアカウントでは「トランスクリプト機能は利用不可」と表示された）。dashboard バンドルには `getEpisodeTranscript`・`updateEpisodeTranscriptKnownKeywords` とトランスクリプトのオプトイン mutation が登録されているが、どれも実行していない |
| チャプターの作成・更新・削除 | ライブのトラフィックでは一度も取得できていない（テスト用ショーが対象外）。dashboard バンドルには `updateEpisodeChapters($episodeUri, $chapters: [ChapterInput!]!)` が登録されているが、未実行 |
| mutation 全般 | 「未実行」と書いてあるものはすべて、名前と変数が分かっているだけ。まず使い捨てのショーでテストすること |

---

## getShowsForUser — 認証ユーザーの番組一覧取得 { #getshowsforuser-list-all-shows-for-the-authenticated-user }

*フィールドは 2026-06-21 に生のクエリで検証。登録済みの操作名は 2026-12-09 に
バンドルで確認。*

現在認証されているユーザーが管理しているすべてのショーを返す。S4C のダッシュボードを
開かずにショー ID を解決したいときに便利。トップレベルの `showsForUser` フィールドを
選択している登録済みドキュメントは2つある。

| 操作 | バンドル | フィルタ | 返るフィールド |
|------|---------|---------|---------------|
| `getShowsForUser` | analytics、interactivity | `showFilter: ALL` | `name`、`uri`、`authorName`、`description`、`hostingProvider`、`category` |
| `WebGetUserShows` | dashboard | `showFilter: HOSTED_ONLY` | `name`、`uri`、`stationId`（ホスト型のショー）、`permissionsV2`、`coverArt` |

どちらも変数は取らない。REST API 用の数値の `stationId` も必要なら、
`WebGetUserShows` が便利。

登録済みの `getShowsForUser` ドキュメント：

```graphql
query getShowsForUser {
  showsForUser(getShowsForUserRequest: {showFilter: ALL}) {
    shows {
      __typename
      authorName
      name
      description
      hostingProvider
      category
      uri
    }
  }
}
```

### レスポンス

```json
{
  "data": {
    "showsForUser": {
      "shows": [
        {
          "name": "Your Podcast Title",
          "uri": "spotify:show:YOUR_SHOW_ID"
        }
      ]
    }
  }
}
```

ショー ID は `uri` フィールドの最後のセグメント：`spotify:show:<SHOW_ID>`。

### Python の例

```python
# `graphql()` and the `analytics` hash map are defined under Request Format
shows = graphql(bearer, analytics, "getShowsForUser", {})["showsForUser"]["shows"]
for show in shows:
    show_id = show["uri"].split(":")[-1]
    print(show_id, show["name"])
```

### 備考

- 2026年6月には、生のクエリ1回で 65 件以上のショーが返った（実際にはページングは
  不要だった）。
- `Show` 型にはもっと多くのフィールドがあるが、今は登録済みのドキュメントが選択している
  ものしか取得できない。
- anchor.fm の REST エンドポイント `GET /v3/stations/status` も同じ用途を満たすが、
  `spotifyconnector` の Bearer トークンでは 403 が返った（2026年6月）。代わりに
  この GraphQL 操作を使うこと。
