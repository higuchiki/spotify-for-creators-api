# REST API リファレンス

**ベースURL**: `https://api-v5.anchor.fm`

認証の詳細は [認証](auth.md) ページを参照。

---

## 共通ヘッダー

```
Authorization: Bearer {bearer_token}
Accept: application/json
```

POST 時はさらに追加：

```
Content-Type: application/json
Origin: https://creators.spotify.com
Referer: https://creators.spotify.com/
```

`Origin` と `Referer` がないと POST が拒否される場合がある。

## 共通クエリパラメータ

| パラメータ | 説明 |
|-----------|------|
| `isMumsCompatible=true` | 全エンドポイントで必須。省略しないこと |
| `returnWebIds=true` | `/overview` で推奨。省略すると一部フィールドが欠ける |

---

## ID システム

anchor.fm API は **anchor numeric ID**（整数）を使う。S4C UI や GraphQL で見える Spotify 文字列 ID とは異なる。ほとんどのエンドポイントを呼ぶ前に変換が必要。

| ID の種類 | 例 | 使用箇所 |
|-----------|----|---------|
| Spotify Episode ID | `"1xouj0WrH2klavXKzDWZbq"` | S4C UI、GraphQL |
| Anchor Episode ID（数値） | `123456789` | anchor.fm REST エンドポイント |
| Spotify Show ID | `"YOUR_SHOW_ID"` | S4C UI、GraphQL |
| Station ID（数値） | `YOUR_STATION_ID` | anchor.fm REST エンドポイント |

---

## 1-A. ID変換：Spotify Episode ID → Anchor Numeric ID

anchor.fm API のエンドポイントはすべて **anchor numeric ID**（整数）を使う。
S4C 上で見える Spotify Episode ID（文字列）からの変換が必要。

```
GET /v3/episodes/spotify:episode:{SPOTIFY_EP_ID}/episodeId?isMumsCompatible=true
```

**レスポンス**

```json
{ "episodeId": 123456789 }
```

=== "Python"
    ```python
    resp = requests.get(
        f"https://api-v5.anchor.fm/v3/episodes/spotify:episode:{spotify_ep_id}/episodeId"
        "?isMumsCompatible=true",
        headers=headers_get,
    )
    anchor_id = resp.json()["episodeId"]
    ```

=== "cURL"
    ```bash
    curl -s \
      -H "Authorization: Bearer $BEARER" \
      "https://api-v5.anchor.fm/v3/episodes/spotify:episode:${SPOTIFY_EP_ID}/episodeId?isMumsCompatible=true"
    ```

---

## 1-B. エピソード詳細取得

```
GET /v3/episodes/{ANCHOR_ID}/overview?isMumsCompatible=true&returnWebIds=true
```

**レスポンスフィールド（主要）**

| フィールド | 型 | 説明 |
|-----------|-----|------|
| `title` | string | タイトル |
| `description` | string | 概要欄（**HTML形式**） |
| `isPublished` | boolean | 公開済みかどうか |
| `publishOn` | string \| null | 公開日時（UTC ISO8601）。スケジュールのない下書きでは存在しない／null |
| `publishOnUnixTimestamp` | integer \| null | 同じ時刻を Unix 秒で表したもの。書き込みで実際に何が保存されたかを確かめるには、こちらが確実 |
| `isDraft` | boolean | **状態の判定には使わない** — 予約中のエピソードでも `true` になる（下記参照） |
| `totalDuration` | integer | 音声の長さ（**ミリ秒**）。メディアが付いていなければ `0`。アップロードや音源差し替えの後の、長さの正本 |
| `episodeAudios` | array | 付いているメディア。`episodeAudios[0].duration` は `totalDuration` と等しく、音源を差し替えると `episodeAudios[0].modified` が変わる |
| `userId` | integer | アカウントのユーザーID |
| `podcastEpisodeType` | string | `"full"` / `"trailer"` / `"bonus"` |
| `podcastEpisodeIsExplicit` | boolean | 露骨なコンテンツフラグ |

### エピソード状態の判定表 { #episode-state-matrix }

状態は `isPublished` と公開時刻だけで判定する（本番ショーで確認・2026-11-08）。

| `isPublished` | `publishOnUnixTimestamp` | 状態 |
|--------------|--------------------------|------|
| `true` | 任意 | **Published**（公開済み） |
| `false` | 未来 | **Scheduled**（予約済み） |
| `false` | 過去 | **Overdue** — 予約時刻を過ぎたのに公開されていない。手動で確認が必要 |
| `false` | なし | **Draft**（スケジュールのない下書き） |

!!! warning "`isDraft` は状態フラグではない"
    予約中のエピソードは、S4C UI では *Scheduled* と表示されるのに、`isPublished: false`
    **かつ** `isDraft: true` を返す。つまり `isDraft` は下書きと予約中の両方で `true` に
    なる — 無視すること。

!!! note "下書きと HTTP 403"
    2026年5月、このエンドポイントはテスト用ショーの下書きに対して **HTTP 403 Forbidden** を
    返した（ライブブラウザセッションでも同様で、S4C UI は下書きのデータを GraphQL で取得
    していた）。これは常にそうとは限らない：2026年11月、本番ショーで 1-S により作った
    空の下書きに同じ呼び出しをしたところ 200 が返った。どちらの挙動にも頼らず、403 は
    「下書きでは起こりうる」ものとして扱うこと。下書きや予約中のエピソードを探すだけなら、
    エピソード一覧（1-X `episodePage`）を使う。

=== "Python"
    ```python
    r = requests.get(
        f"https://api-v5.anchor.fm/v3/episodes/{anchor_id}/overview"
        "?isMumsCompatible=true&returnWebIds=true",
        headers=headers_get,
    )
    overview = r.json()
    ```

=== "cURL"
    ```bash
    curl -s \
      -H "Authorization: Bearer $BEARER" \
      "https://api-v5.anchor.fm/v3/episodes/${ANCHOR_ID}/overview?isMumsCompatible=true&returnWebIds=true"
    ```

---

## 1-C. エピソード更新（タイトル・概要欄・公開日時） { #1-c-update-episode-title-description-publish-date }

```
POST /v3/episodes/{ANCHOR_ID}/update?isMumsCompatible=true
```

**リクエストボディ**

```json
{
  "userId": YOUR_USER_ID,
  "title": "エピソードタイトル",
  "description": "<p>概要欄の HTML</p>",
  "episodeType": "full",
  "isPublished": false,
  "podcastEpisodeIsExplicit": false,
  "publishOn": 1780261200,
  "wizardDraftedToPublishOn": "2026-05-31T21:00:00.000Z"
}
```

（`1780261200` = `2026-05-31T21:00:00Z` = 2026-06-01 06:00 JST。）

| フィールド | 型 | 必須 | 説明 |
|-----------|------|------|------|
| `userId` | integer | ✅ | `/overview` から取得した値をそのまま使う |
| `title` | string | ✅ | 省略するとサーバー側で空になる恐れがある |
| `description` | string | ✅ | HTML 形式 |
| `episodeType` | string | ✅ | `"full"` / `"trailer"` / `"bonus"` |
| `isPublished` | boolean | ✅ | 現状を維持する場合は `/overview` の値をそのまま渡す |
| `podcastEpisodeIsExplicit` | boolean | ✅ | 同上 |
| `publishOn` | integer | — | **Unix タイムスタンプ（整数秒）**。scheduled の場合は必須。ISO 8601 文字列を送ると値がサイレントに破損する |
| `wizardDraftedToPublishOn` | string | — | **UTC ISO 8601 文字列**。`publishOn` と**同一の時刻**を指定する。整数を送ると HTTP 400 |

!!! warning "毎回すべてのフィールドを送る"
    これは部分更新ではない。先に `/overview` で現在の値を読み、変えたいものだけを変えて、
    全フィールドを送り返すこと。省いたフィールドは空にされることがある。

!!! warning "スケジュール時の挙動"
    `isPublished: false` と未来の `publishOn` を一緒に送ると、そのエピソードは予約される。
    公開時刻が来るまで、`/overview` は `isPublished: false`（と `isDraft: true`）を返し続け、
    S4C UI は *Scheduled* と表示する。これがエピソードを予約する正しい方法。

!!! warning "公開済みエピソードでは publishOn がロックされる"
    エピソードが公開されると（`isPublished: true`）、このエンドポイントでは `publishOn` を
    変更できない。公開済みエピソードの公開日を変えるには、S4C UI か Playwright を使う。

!!! warning "`publishOn` は Unix 整数、`wizardDraftedToPublishOn` は ISO 文字列"
    `publishOn` に ISO 8601 文字列（例: `"2026-06-01T21:00:00.000Z"`）を送ると値がサイレントに破損する。
    API は先頭の数字だけを整数として解釈するため、`"2026"` が 2026 秒として格納され
    `1970-01-01T00:33:46.000Z` になる。
    
    `wizardDraftedToPublishOn` は逆で ISO 8601 文字列が必須（整数を送ると HTTP 400）。

    ```python
    from datetime import datetime, timezone, timedelta
    JST = timezone(timedelta(hours=9))
    publish_jst = datetime(2026, 6, 1, 6, 0, 0, tzinfo=JST)
    pub_utc = publish_jst.astimezone(timezone.utc)
    publish_on_unix = int(pub_utc.timestamp())                    # → 1780261200
    publish_on_iso  = pub_utc.strftime("%Y-%m-%dT%H:%M:%S.000Z") # → "2026-05-31T21:00:00.000Z"
    ```

**レスポンス**: 成功時 HTTP 200

**レスポンスボディ（主要フィールド）**

```json
{
  "description": "<p>概要欄 HTML</p>",
  "title": "タイトル",
  "didChangePublishState": true,
  "shareUrl": "https://creators.spotify.com/pod/show/..."
}
```

`didChangePublishState: true` は `isPublished` が変わったことを示す。

=== "Python"
    ```python
    pub_utc = publish_jst.astimezone(timezone.utc)
    payload = {
        "userId": overview["userId"],
        "title": "新しいエピソードタイトル",
        "description": "<p>新しい説明</p>",
        "episodeType": overview.get("podcastEpisodeType", "full"),
        "isPublished": overview.get("isPublished", False),
        "podcastEpisodeIsExplicit": overview.get("podcastEpisodeIsExplicit", False),
        "publishOn": int(pub_utc.timestamp()),                    # Unix 整数
        "wizardDraftedToPublishOn": pub_utc.strftime("%Y-%m-%dT%H:%M:%S.000Z"),  # ISO 文字列
    }
    r = requests.post(
        f"https://api-v5.anchor.fm/v3/episodes/{anchor_id}/update?isMumsCompatible=true",
        json=payload,
        headers=headers_post,
    )
    ```

=== "cURL"
    ```bash
    curl -s -X POST \
      -H "Authorization: Bearer $BEARER" \
      -H "Content-Type: application/json" \
      -H "Origin: https://creators.spotify.com" \
      -H "Referer: https://creators.spotify.com/" \
      -d '{"userId":YOUR_USER_ID,"title":"新タイトル","description":"<p>説明</p>","episodeType":"full","isPublished":false,"podcastEpisodeIsExplicit":false,"publishOn":1780261200,"wizardDraftedToPublishOn":"2026-05-31T21:00:00.000Z"}' \
      "https://api-v5.anchor.fm/v3/episodes/${ANCHOR_ID}/update?isMumsCompatible=true"
    ```

---

## 1-D. リージョン取得

```
GET /v3/region?isMumsCompatible=true
```

ユーザーアカウントのリージョン情報を返す。

**レスポンス（推定）**: `{ "region": "JP" }`

---

## 1-E. スポンサードコンテンツ状態取得

```
GET /v3/episodes/{ANCHOR_ID}/sponsoredContentStatus?isMumsCompatible=true
```

エピソードのスポンサー（広告）設定状態を返す。

**レスポンス：** `{ "containsSponsoredContent": false }`

---

## 1-F. カバーアート配色取得

```
POST /MultiGetColor?isMumsCompatible=true
```

画像 URL からカラーパレットを返す。

**リクエストボディ**

```json
{
  "color_queries": [
    { "url": "https://anchor-generated-image-bank.s3.amazonaws.com/...jpg" }
  ]
}
```

---

## 1-G. エピソードフォームデータ取得

```
GET /v3/episodes/pcdFormData?episodeUri[]=spotify:episode:{SPOTIFY_EP_ID}&isMumsCompatible=true
```

`episodeUri[]` を複数指定して一括取得可能。

---

## 1-H. ショーメタデータ取得

```
GET /v3/stations/{STATION_ID}/metadata?isMumsCompatible=true
```

`STATION_ID` は `1-L` の `legacyIds` エンドポイントで取得できる。

**レスポンスフィールド（2026-05-26 実測）**

| フィールド | 型 | 説明 |
|-----------|-----|------|
| `rssFeedUrl` | string | RSS フィード URL |
| `podcastName` | string | 番組タイトル |
| `podcastDescription` | string | 番組説明 |
| `podcastAuthorName` | string | 著者名 |
| `podcastAuthorEmail` | string | 著者メールアドレス |
| `podcastImage` | string | カバーアート URL（オリジナルサイズ） |
| `podcastImage400` | string | カバーアート URL（400px） |
| `podcastCategory` | string | カテゴリ（`"Arts\|Design"` 形式） |
| `podcastLanguage` | string | 言語コード（例: `"ja"`） |
| `language` | string | 言語コード（`podcastLanguage` と同値） |
| `isDistributedOnSpotify` | boolean | Spotify 配信中か |
| `isRssFeedDisabled` | boolean | RSS フィードが無効か |
| `hasPublishedEpisode` | boolean | 公開済みエピソードがあるか |
| `isExternalSyndicationSetup` | boolean | 外部シンジケーション設定済みか |
| `isSaiAndDaiFullyActivated` | boolean | SAI/DAI が有効か |
| `isAdCategoryExclusionsEnabled` | boolean | 広告カテゴリ除外が有効か |
| `distributionEligibilityForPaywalls` | string | ペイウォール配信資格（`"eligible"` 等） |
| `hasAnchorBrandingRemoved` | boolean | Anchor ブランディング除去済みか |
| `isStationOver30DaysOld` | boolean | 30 日以上経過したショーか |
| `isStationMarkedAsSpam` | boolean | スパム判定されているか |
| `isPublicCallinShownInRSS` | boolean | コールイン機能が RSS に含まれるか |
| `isPublicCallinHiddenFromWeb` | boolean | コールイン機能が Web 非表示か |

---

## 1-I. パートナーID取得

```
POST /v3/{USER_ID}/partnerIds?isMumsCompatible=true
```

収益化（広告・Fan Support 等）に関連するパートナー ID を取得。

---

## 1-J. ユーザー認証状態確認

```
GET /v3/users/verification?isMumsCompatible=true
```

---

## 1-K. オンボーディング状態確認 { #1-k-onboarding-status }

```
GET /v3/onboarding/redirectStatus/{USER_ID}/?isMumsCompatible=true
GET /v3/onboarding/steps/{USER_ID}/?userId={USER_ID}&isMumsCompatible=true
```

新規ユーザーのオンボーディング進捗確認。既存ユーザーには通常影響しない。

---

## 1-L. ショーID変換（Spotify Show ID → Anchor numeric IDs）

```
GET /v3/shows/{SPOTIFY_SHOW_ID}/legacyIds?isMumsCompatible=true
```

Spotify Show ID から anchor.fm 内部の numeric ID を一括変換して返す。

**レスポンス例**

```json
{
  "userId": YOUR_USER_ID,
  "stationId": YOUR_STATION_ID,
  "webStationId": "112fef78c"
}
```

| フィールド | 説明 |
|-----------|------|
| `stationId` | エピソード一覧・メタデータ等の他エンドポイントで使う numeric ID |
| `userId` | アカウントの numeric ユーザー ID |
| `webStationId` | URL スラッグ（バニティ ID） |

=== "Python"
    ```python
    r = requests.get(
        f"https://api-v5.anchor.fm/v3/shows/{spotify_show_id}/legacyIds?isMumsCompatible=true",
        headers=headers_get,
    )
    ids = r.json()
    station_id = ids["stationId"]
    user_id    = ids["userId"]
    ```

=== "cURL"
    ```bash
    curl -s \
      -H "Authorization: Bearer $BEARER" \
      "https://api-v5.anchor.fm/v3/shows/${SPOTIFY_SHOW_ID}/legacyIds?isMumsCompatible=true"
    ```

---

## 1-M. エピソード一覧インデックス更新

```
POST /v3/stations/{STATION_ID}/episode-list-index?isMumsCompatible=true
```

**レスポンス**: `{ "success": true }`

---

## 1-N. ショー形式データ取得

```
GET /v3/stations/{STATION_ID}/pcdForm?isMumsCompatible=true
```

**レスポンス**: `{ "formUrl": "" }`

---

## 1-O. 配信設定取得

```
GET /v3/stations/{STATION_ID}/distribution?isMumsCompatible=true
```

**レスポンスフィールド（主要）**

| フィールド | 型 | 説明 |
|-----------|-----|------|
| `canEnableRss` | boolean | RSS 配信可否 |
| `externalUrls` | object | `{"spotify": "https://open.spotify.com/show/..."}` |
| `spotifyDistributionStatus` | string | Spotify 配信状態 |
| `spotifyShowUri` | string | Spotify Show URI |
| `platforms` | array | 配信プラットフォーム一覧 |
| `vanitySlug` | string | URL スラッグ |
| `isEnterprisePodcast` | boolean | エンタープライズ契約か |

---

## 1-P. ユーザー設定取得

```
GET /v3/users/{USER_ID}/settings/termsAndContactability?isMumsCompatible=true
```

**レスポンス例**

```json
{
  "termsOfServiceVersion": 1,
  "agreedToMinimumRequiredTermsOfService": true,
  "contactabilityStatus": "optedOut",
  "countryRule": "needsResponseOptInSelected"
}
```

---

## 1-Q. スポンサードコンテンツ状態更新

```
PUT /v3/episodes/{ANCHOR_ID}/sponsoredContentStatus?isMumsCompatible=true
```

**リクエストボディ**

```json
{
  "containsSponsoredContent": false,
  "publishOn": 1780261200
}
```

| フィールド | 型 | 説明 |
|-----------|-----|------|
| `containsSponsoredContent` | boolean | スポンサードコンテンツを含むか |
| `publishOn` | integer | 公開日時の **Unix タイムスタンプ（秒）**。null は不可 |

> ⚠️ `publishOn` は ISO8601 文字列ではなく **Unix タイムスタンプ（整数秒）** で指定する。

---

## 1-R. マネタイズライフサイクル同期

```
POST /v5/monetization-lifecycle/{STATION_ID}/sync-and-fetch?isMumsCompatible=true
```

**レスポンスフィールド（主要）**

| フィールド | 型 | 説明 |
|-----------|-----|------|
| `products.SPOTIFY_PARTNER_PROGRAM.lifecycleState` | string | パートナープログラムの状態 |
| `products.SPOTIFY_PARTNER_PROGRAM.pendingRequirements` | array | 完了待ちの要件リスト |

---

## 1-S. エピソード新規作成

```
POST /v3/stations/{STATION_ID}/episodes?isMumsCompatible=true
```

エピソードの **器（空レコード）** を作るだけ。音声は `6-A`〜`6-D`、タイトル・説明は後続の `1-C`（update）で設定する。

**リクエストボディ**

```json
{ "hourOffset": -9 }
```

| フィールド | 型 | 説明 |
|-----------|-----|------|
| `hourOffset` | integer | ユーザーのタイムゾーンオフセット（JST = -9） |

**レスポンス例**

```json
{
  "episodeId": 120529038,
  "stationId": YOUR_STATION_ID
}
```

> エピソード作成の完全フローは **3ステップ**：
> 1. `POST /v3/stations/{STATION_ID}/episodes`（空レコード作成 = 本エンドポイント）
> 2. アップロードフロー（`6-A`〜`6-D`）で音声/動画をアップロード
> 3. `POST /v3/episodes/{ANCHOR_ID}/update`（`1-C`）でタイトル・説明・公開設定

---

## 1-T. ショーメタデータ更新

```
POST /v3/stations/{STATION_ID}/metadata?isMumsCompatible=true
```

**リクエストボディ（主要フィールド）**

```json
{
  "podcastName": "番組タイトル",
  "podcastDescription": "番組説明",
  "podcastAuthorName": "著者名",
  "podcastCategory": "Arts|Design",
  "podcastLanguage": "ja",
  "podcastEpisodeIsExplicit": false
}
```

| フィールド | 型 | 必須 | 説明 |
|-----------|-----|------|------|
| `podcastName` | string | ✅ | 番組タイトル（最大100文字） |
| `podcastDescription` | string | — | 番組説明（最大600文字） |
| `podcastAuthorName` | string | — | 著者名（最大80文字） |
| `podcastCategory` | string | — | カテゴリ（`"Arts|Design"` 形式） |
| `podcastLanguage` | string | — | 言語コード（例: `"ja"`） |
| `podcastEpisodeIsExplicit` | boolean | — | 露骨コンテンツフラグ |

**カテゴリオプション一覧取得**

```
GET /v3/settings/podcast-category/options?isMumsCompatible=true
```

!!! warning "オブジェクト全体を送り直す"
    これは全置換として扱うこと（2026-08-30 に実運用で確認）。`GET` で現在のメタデータ
    （1-H）を取り、変えたいフィールドを変更して、全体を `POST` で送り返す。変更した
    フィールドだけを送ると、他のフィールドが消える恐れがある。

!!! note "`podcastDescription` はプレーンテキスト"
    番組説明はプレーンテキストとして保存・返却される — リテラルで `M&amp;A` を含む既存の
    説明は、そのまま変わらず返ってきた。つまりエンティティはデコードされず、HTML も
    解釈されない。`<a>` タグなどのマークアップを入れないこと。（1-C の*エピソード*の
    `description` は HTML で、2つのフィールドは挙動が異なる。）

---

## 1-U. vanity slug 更新

```
POST /v3/settings?isMumsCompatible=true
```

**リクエストボディ**

```json
{ "webStationId": "your-vanity-slug" }
```

> ⚠️ `webStationId` はグローバルでユニークである必要がある。すでに使用されているスラッグを指定すると 409 Conflict が返る可能性がある。

---

## 1-V. 画像アップロードフロー

S4C の画像アップロードは音声/動画とは**別の専用パイプライン**を使う。ショーカバーアート・エピソードサムネイルで共通フロー。

### 1-V-1. 署名付きURL取得

**ショーカバーアート**

```
GET /v3/stations/{STATION_ID}/images/upload/signed_url?isMumsCompatible=true
```

**エピソードサムネイル**

```
GET /v3/episodes/{ANCHOR_ID}/images/upload/signed_url?isMumsCompatible=true
```

**レスポンス例**

```json
{
  "url": "https://storage.googleapis.com/anchor-image-storage-production/{UUID}/{FILENAME}?X-Goog-Algorithm=...",
  "uploadId": "a46e21a4-1d2d-1686-1355-905e191a3bef"
}
```

### 1-V-2. Google Cloud Storage への直接 PUT

```
PUT {signed_url}
Content-Type: image/png  # または image/jpeg
```

署名付きURL に対して画像ファイルを直接 PUT する。認証ヘッダー不要（署名パラメータに埋め込み済み）。

### 1-V-3. アップロード完了通知（process_upload）

**ショーカバーアート**

```
POST /v3/stations/{STATION_ID}/images/upload/{UPLOAD_ID}/process_upload?isMumsCompatible=true
```

**エピソードサムネイル**

```
POST /v3/episodes/{ANCHOR_ID}/images/upload/{UPLOAD_ID}/process_upload?isMumsCompatible=true
```

**リクエストボディ（エピソードサムネイル）**

```json
{
  "episodeId": 120520683,
  "uploadType": "episode_image"
}
```

### 1-V-4. アップロード状態ポーリング

`status` が `"completed"` になるまでポーリング（通常数秒）。

**ショーカバーアート**

```
GET /v3/stations/{STATION_ID}/images/upload/{UPLOAD_ID}/?isMumsCompatible=true
```

**エピソードサムネイル**

```
GET /v3/episodes/{ANCHOR_ID}/images/upload/{UPLOAD_ID}/?isMumsCompatible=true
```

---

## 1-W. 収益化関連エンドポイント

```
GET /v4/paywalls/{STATION_ID}/lifecycle-state?isMumsCompatible=true
GET /v6/wallet/{STATION_ID}/availability?isMumsCompatible=true
GET /v6/wallet/{STATION_ID}/?isMumsCompatible=true
GET /v3/paywalls/{STATION_ID}/?isMumsCompatible=true
```

---

## 1-X. 番組設定ページ固有エンドポイント

```
GET /v3/stations/{STATION_ID}/episodePage?isMumsCompatible=true
GET /v3/station/{STATION_ID}/episodes/featured?isMumsCompatible=true
GET /v3/stations/{STATION_ID}/hostRecommendations?isMumsCompatible=true
```

後ろの2つは、「Start Here」の注目エピソードとホスト推薦の設定を返す。

### `episodePage` — 予約中を含むエピソード一覧 { #episodepage-list-episodes-including-scheduled-ones }

```
GET /v3/stations/{STATION_ID}/episodePage?orderBy=publishOn&limit=50&isMumsCompatible=true
```

S4C のエピソード表の元になっている一覧。`spotifyconnector` の `episodes()` が **公開済み**
のエピソードしか返さないのに対し、こちらは **予約中**のエピソード（2026-10-31 確認）と、
残ってしまった下書き（空の下書きは `title: null` で現れる）も返す。

| レスポンスのフィールド | 説明 |
|----------------|------|
| `items[]` | エピソード。各項目に `episodeId`（Anchor ID）・`title`・`description`・`isPublished`・`publishOnUnixTimestamp`・`duration`（ms）が入る |
| `next` | 次のページのパス（クエリ文字列を含んだ形）。最後のページでは空 |

```python
def list_station_episodes(station_id, headers_get, limit=50):
    items, path = [], f"/v3/stations/{station_id}/episodePage?orderBy=publishOn&limit={limit}"
    for _ in range(50):                      # 打ち切り上限
        sep = "&" if "?" in path else "?"
        r = requests.get(f"https://api-v5.anchor.fm{path}{sep}isMumsCompatible=true",
                         headers=headers_get, timeout=30)
        r.raise_for_status()
        data = r.json()
        items.extend(data.get("items") or [])
        nxt = data.get("next")
        if not nxt or nxt == path:
            break
        path = nxt
    return items
```

---

## 1-Y. 配信ページ固有エンドポイント

```
GET /v3/onboarding/redirectStatus/{STATION_ID}/?isMumsCompatible=true
GET /v3/onboarding/steps/{STATION_ID}/?userId={USER_ID}&isMumsCompatible=true
GET /v3/stations/status?isMumsCompatible=true
```

!!! note "オンボーディング系エンドポイントのパスの ID"
    これは [1-K](#1-k-onboarding-status) と同じ2つのオンボーディング系エンドポイントである。キャプチャの記録では、
    パスの部分が 1-K ではユーザー ID、ここではステーション ID になっている。サーバーが実際に
    どちらを期待するのか（両方受け付けるのか）は**未確定**。2つの ID は別の値 — 1-L を参照。

!!! note "2026-12-24 実測"
    番組にアクセス権はあるがホスティングの所有者ではないアカウントでは、オンボーディング系の
    2つのエンドポイントは、パスにどちらの ID を入れても **HTTP 403**
    （`User lacks some of the required permissions: HOSTED_OWNER_ONLY`）を返した。
    `/v3/stations/status` も同じ。上の点は未確定のまま。

`/v3/stations/status` は、ブラウザセッションで認証されているユーザーに紐づく全ショーの
一覧を返す。

!!! warning
    `spotifyconnector` で取得した Bearer トークンでは、このエンドポイントは **HTTP 403** を
    返した（2026年6月）。スクリプトからショー一覧を取るには、代わりに GraphQL 操作
    [`getShowsForUser`](graphql.md#getshowsforuser-list-all-shows-for-the-authenticated-user)
    を使う。

---

## 1-Z. エピソード削除

```
POST /v3/episodes/{ANCHOR_ID}/delete?isMumsCompatible=true
```

エピソードを完全に削除する。下書き・予約公開（未公開）・公開済みのいずれの
状態でも動作する。

### リクエストボディ

```json
{}
```

空のJSONボディでよい。エピソードはパスの `{ANCHOR_ID}`（Spotifyの
エピソードURIではなく **Anchorの数値ID**）で特定される。Spotify IDしか
持っていない場合は 1-A で先に数値IDへ変換する。

### レスポンス

```json
{}
```

成功時 `200` を返す。

!!! warning "取り消し不可"
    ゴミ箱・復元の仕組みはなく、成功した時点で即座にエピソードが消える。
    呼ぶ前に `{ANCHOR_ID}` が意図したエピソードを指しているか
    （`/overview`（1-B）等で）確認すること。

```bash
curl -X POST \
  "https://api-v5.anchor.fm/v3/episodes/{ANCHOR_ID}/delete?isMumsCompatible=true" \
  -H "Authorization: Bearer ${BEARER}" \
  -H "Content-Type: application/json" \
  -H "Origin: https://creators.spotify.com" \
  -H "Referer: https://creators.spotify.com/" \
  -H "anchor-client-type: web" \
  -H "anchor-api-version: 3.8.3" \
  -d '{}'
```

---

## 音声/動画アップロード（6-A 〜 6-D） { #media-upload-flow-audio-video }

エンドポイント **6-A 〜 6-D** を使った Python のエンドツーエンドの完全な例は、
[レシピ — メディアアップロード](recipes.md#media-upload) を参照。

**対応フォーマット**：mp3, m4a, aifc, aiff, ogg, wav, flac, mp4, mov

**ファイルサイズ上限**

| 種別 | 上限 |
|------|------|
| 動画 | 4 GB |
| 音声 | 500 MB |

### 6-A. アップロード署名付きURL取得

```
GET /v3/episodes/{ANCHOR_ID}/upload/signedUrl?filename={FILENAME}&type={MIME_TYPE}&isMumsCompatible=true
```

| パラメータ | 例 | 説明 |
|-----------|-----|------|
| `filename` | `episode.mp3` | アップロードするファイル名 |
| `type` | `audio/mp3` | MIMEタイプ（動画なら `video/mp4`） |

!!! warning "ファイル名をサニタイズする"
    予約文字（`#`・スペース・非 ASCII 文字など）を含む `filename` は **HTTP 400**
    （"must be url encoded"。2026-11-02 に確認）で拒否される。最も簡単な対処は ASCII のみの
    名前を送ること — `A–Z a–z 0–9 . _ -` 以外をすべて `_` に置き換える。名前はただの
    ラベルで、ローカルのファイル名と一致させる必要はない。1-S の後でこのステップが
    失敗すると、1-S が作った空の下書きが残る
    （[失敗したアップロードからの復旧](#recovering-from-a-failed-upload)を参照）。

**レスポンス — ストレージバックエンドによって2種類：**

音声ファイルは **AWS S3** にルーティングされ、以下を返す：

```json
{
  "requestUuid": "b8c96d9c-1d37-45a5-7ba3-2dcfb17e1fdc",
  "fileKey": "b8c96d9c-1d37-45a5-7ba3-2dcfb17e1fdc/episode.mp3",
  "signedUrl": "https://audio-uploaded-default-production.s3.us-west-1.amazonaws.com/..."
}
```

動画ファイルは **Google Cloud Storage** にルーティングされ、以下を返す：

```json
{
  "uploadId": "9e1fdfce-4485-6bde-e582-3b7c84978d55",
  "url": "https://storage.googleapis.com/anchor_exclusive_media_upload_production/...",
  "headers": {}
}
```

音声は `signedUrl` / `requestUuid` を使う。動画は `url` / `uploadId` を使う。

### 6-B. ストレージへの直接 PUT

```
PUT {signedUrl}    # 音声（S3）
PUT {url}          # 動画（GCS）
Content-Type: {MIME_TYPE}
```

レスポンスヘッダーの `ETag` を記録する — 次のステップで使う前に、前後のダブルクォートを
取り除くこと。

実運用で得た注意点（2026年11月）：

- **`Content-Length` を送る。** S3 の署名付き URL はチャンク転送エンコーディングを受け付けない。
  `requests.put(data=…)` に `bytes` を渡すと設定されるが、ジェネレーターやサイズ不明の
  ファイルラッパーでは設定されない。
- **タイムアウトは分割する。** `requests` では、単一の `timeout=600` が各ソケット書き込みにも
  適用されるため、接続が止まっても10分間気づかない。`timeout=(90, 300)`（接続・書き込み／
  読み取り）なら早く失敗する。
- **失敗したら新しい署名付き URL（6-A）を取り直して PUT し直す** — 数回まで。別のエピソードを
  作らないこと。
- 単一パートの PUT では、返ってくる `ETag` は**ファイルの MD5** なので、手元のファイルとの
  整合性チェックにも使える。

### 6-C. アップロード完了通知（process_upload）

```
POST /v3/upload/{requestUuid}/process_upload?isMumsCompatible=true   # 音声
POST /v3/upload/{uploadId}/process_upload?isMumsCompatible=true      # 動画
```

**リクエストボディ（音声・S3）** — 2026年6月から実運用で使っている形
（単一パート、`fileKey` で識別）：

```json
{
  "userId": YOUR_USER_ID,
  "uploadType": "default",
  "origin": "episode-media:upload",
  "caption": "episode.mp3",
  "isExtractedFromVideo": false,
  "isMultipartUpload": false,
  "fileKey": "b8c96d9c-1d37-45a5-7ba3-2dcfb17e1fdc/episode.mp3",
  "uploadId": "b8c96d9c-1d37-45a5-7ba3-2dcfb17e1fdc",
  "episodeId": 120525547,
  "stationId": YOUR_STATION_ID
}
```

`fileKey` と `uploadId`（= `requestUuid`）はどちらも 6-A のレスポンスから得る。
単一パートの S3 アップロードでは `parts` 配列は送らない。

**リクエストボディ（動画の場合）**

```json
{
  "userId": YOUR_USER_ID,
  "uploadType": "video",
  "origin": "episode-media:upload",
  "caption": "episode.mp4",
  "isExtractedFromVideo": true,
  "isMultipartUpload": true,
  "parts": [{ "partNumber": 1, "etag": "4d49fffd0ed1c6a291577ac47d26b997" }],
  "uploadId": "9e1fdfce-4485-6bde-e582-3b7c84978d55",
  "episodeId": 120525547,
  "stationId": YOUR_STATION_ID
}
```

| パラメータ | 型 | 説明 |
|-----------|-----|------|
| `uploadType` | string | 音声は `"default"`（`"audio"` は誤り）。動画は `"video"` |
| `isExtractedFromVideo` | boolean | mp4/mov は `true`、音声のみのファイルは `false` |
| `isMultipartUpload` | boolean | S3 の音声は `fileKey` と組み合わせて `false`。GCS は `parts` と組み合わせて `true` |
| `fileKey` | string | S3 の音声のみ — 6-A の `fileKey` |
| `parts` | array | GCS のみ — ストレージ PUT レスポンスの `{partNumber, etag}` 一覧 |
| `uploadId` | string | 音声は 6-A の `requestUuid`。動画は 6-A の `uploadId` |
| `episodeId` | integer | メディアを付ける先エピソードの Anchor ID。**既存の**エピソードでもよい — [公開済みエピソードの音源差し替え](#replacing-the-audio-of-a-published-episode)を参照 |

### 6-D. メディア検証確認（ポーリング）

```
GET /v3/upload/media/{requestUuid}?includeMediaValidation=true&isMumsCompatible=true  # 音声
GET /v3/upload/media/{uploadId}?includeMediaValidation=true&isMumsCompatible=true     # 動画
```

レスポンスの形は2種類ある。両方に対応すること。

| 形 | 状態の在り処 | フィールド |
|----|-------------|-----------|
| 旧形式／GCS | トップレベルの `status`：`"processing"` / `"completed"` / `"failed"` | `mediaType`・`durationInMilliseconds`・`validationStatus` |
| 新形式／S3 音声 | 入れ子の `request.state`：`"requested"` / `"processing"` / `"completed"` / `"failed"` | `data`、トップレベルの `isAnchorFormatFileReady`（boolean） |

`status` が `"completed"`、**または** `request.state` が `"completed"`、**または**
`isAnchorFormatFileReady` が `true` になれば、アップロードは完了とみなす。どちらの
フィールドでも `"failed"` はエラーとして扱う。実運用では、音声は PUT の終了から約40秒
かかった。

新形式には長さが入らないことがある（アップロード直後は 0 秒と読めることがある）。長さは
代わりに `/overview`（1-B）の `totalDuration` から取ること。

!!! note "音声ポーリングは一時的に 404 を返すことがある"
    音声（S3）アップロードでは、`process_upload` 完了後 30〜60 秒程度ポーリングエンドポイントが
    HTTP 404 を返すことがある。バックオフを入れながら最大約 300 秒までリトライすること。

---

## 失敗したアップロードからの復旧 { #recovering-from-a-failed-upload }

エピソード作成は独立した3つの呼び出し（1-S → 6-A…6-D → 1-C）なので、途中で失敗すると
**下書きが残る**。メディアの処理が済む前に失敗した場合は空の下書きで、タイトルなし・
メディアなし・公開時刻なし（`episodePage` では `title: null`）。6-D の後・1-C の前に
失敗した場合は、下書きにすでにメディアが付いているが、タイトルと公開時刻はまだない。

- もう一度 1-S を呼んで**やり直さない** — 2つ目のエピソードができてしまう。下書きの
  Anchor ID を再利用する：空なら 6-A から続け、メディアがすでに付いていれば 1-C に直接進む。
- 再利用する前に `/overview` で確かめる：`isPublished` が false、
  `publishOn` / `publishOnUnixTimestamp` がない、`title` が空 — アップロードをこれから
  行うなら `totalDuration` が 0 であることも。タイトルか公開時刻があれば、それは誰かの
  本物のエピソードなので、止まること。
- ブラウザでは、未完了の下書きを
  `https://creators.spotify.com/pod/show/{SHOW_ID}/episode/{EPISODE_ID}/wizard`
  で開き直せる。Details ステップから再開する。
- 下書きが要らなければ、1-Z で削除する。

---

## 公開済みエピソードの音源差し替え { #replacing-the-audio-of-a-published-episode }

アップロードの各ステップは汎用的で、`process_upload`（6-C）は渡された `episodeId` に
メディアを付ける。**既存のエピソードに対して 6-A → 6-D だけを実行する**と、音源だけが
差し替わり、ほかは何も変わらない（2026-10-11 に公開済みの本番エピソードで初めて実施し、
その後も繰り返している）。

1. Anchor ID を解決し（1-A）、現在の `/overview` の値を記録する：
   `title`・`description`・`publishOn`・`isPublished`・`totalDuration`。
2. 6-A — 新しいファイルの署名付き URL を取る。
3. 6-B — 新しいファイルを PUT する。
4. 6-C — `episodeId` に既存の Anchor ID を指定して `process_upload` を呼ぶ。
   ペイロードは初回アップロードと同じ。
5. 6-D — 処理が終わるまでポーリングする（私たちの実行では約40秒）。
6. **1-S も 1-C も呼ばない。** 1-S を飛ばせば新しいエピソードは現れず、1-C を飛ばせば
   タイトル・概要欄・公開日は一切触られない（そもそも公開済みエピソードの `publishOn` は
   そこでは変更できない）。
7. `/overview` をもう一度読む：`title` / `description` / `publishOn` / `isPublished` は
   変わっておらず、`totalDuration` が新しいファイルの長さと等しいこと。

差し替え後に起こること：

- `/overview` には新しい長さがすぐに反映される。`spotifyconnector` の `episodes()`
  （Spotify の公開カタログのキャッシュ）が返す長さは遅れ、差し替え直後は古い長さの
  ままだった。確認はカタログではなく `/overview` で行うこと。
- キーは `/overview` の `totalDuration`。`durationInMilliseconds` はアップロードの
  ポーリングレスポンスにしかない。
- 番組の RSS フィードから取り込む YouTube チャンネルは、差し替えた音声を自動では
  **取り込まない**（取り込み済みの動画は古い音声のまま）。一方、エピソードの概要欄の
  編集は、私たちのテスト（2026-12-02）では約40分以内に YouTube の動画説明へ反映された。

### 配信中のファイルを確かめる

RSS の `<enclosure>` URL は次の形をしている。

```
https://anchor.fm/s/{webStationId}/podcast/play/{ANCHOR_ID}/{URL-encoded CloudFront URL}
```

最後のセグメントを URL デコードすると、CloudFront の直接 URL が得られる。その直接 URL に
`HEAD` リクエストを送ると、アップロードしたファイルの **MD5** と等しい `ETag` が返るので、
配信中の音声が手元のファイルかどうかを、ダウンロードせずに判別できる（2026-12-02、
48件中48件が一致）。この確認には直接 URL を使うこと — `/play/` のリダイレクト経由の
リクエストは、再生数やダウンロード数として数えられる可能性がある。

---

## 既知の注意事項

### description フィールドのサーバー側自動変換

サーバーは `description` フィールドを保存するとき、次の変換を自動で行う。

| 入力 | 保存される形 |
|------|-------------|
| `<br>` | `<br />` |
| `<a href="...">` | `<a href="..." rel="ugc noopener noreferrer" target="_blank">` |

`/overview` が返す生の値と、最初に送った値を比べても、完全には一致しない。比較するときは
両方を正規化すること。

### publishOn は Unix 整数で指定する — ISO 8601 文字列は不可

`publishOn` に ISO 8601 文字列（例：`"2026-06-01T21:00:00.000Z"`）を渡すと、値がサイレントに
破損する。サーバーは先頭の数字だけを整数として解釈し、`"2026"` が 2026 秒になって
`"1970-01-01T00:33:46.000Z"` が保存される。

`publishOn` は必ず Unix タイムスタンプの整数で渡す。

```python
publishOn = int(datetime(2026, 5, 31, 21, 0, 0, tzinfo=timezone.utc).timestamp())
# → 1780261200
```

書き込みのあとは必ず `/overview` を読み直し、`publishOnUnixTimestamp` を確かめること —
サーバーは誤った型をエラーなしで変換してしまうので、200 が返っただけでは何の証明にもならない。

`wizardDraftedToPublishOn` は逆に ISO 8601 文字列が必須で、整数を渡すと HTTP 400 が返る。
詳細は 1-C の例を参照。
