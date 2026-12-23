# レシピ・実装例

よくあるワークフローの Python 実装を、最初から最後まで通して示す。

---

## セットアップ

必要なパッケージをインストールする。

```bash
pip install requests spotifyconnector python-dotenv
```

`.env` ファイルを作る。

```ini
SP_DC=your_sp_dc_value_here
SHOW_ID=your_show_id_here
```

GraphQL のレシピ（3 と 4）には、[リポジトリ](https://github.com/higuchiki/spotify-for-creators-api/blob/main/tools/s4c_pq.py)の
`tools/s4c_pq.py` もインポートパス上に置く必要がある。これは公開 Web アプリバンドルから
Persisted Query のハッシュを読み取るスクリプト。
[GraphQL API → リクエスト形式](graphql.md#request-format)を参照。

!!! warning "レシピ3・4は2026年12月に書き直した"
    以前の版は登録済みハッシュなしで `"query": ""` を送っていたが、このエンドポイントは2026年10月から
    それを拒否している。以下の版は Persisted Query 形式を使う。
    リクエストの形は、アナリティクスとコメントの読み取りで実運用している形。レシピ4の
    2つの **mutation** は、変更後に再実行していない — まず使い捨てのショーで試すこと。

---

## レシピ1 — エピソードメタデータの更新

Spotify Episode ID で指定した既存エピソードの、タイトル・概要欄・公開予約時刻を更新する。

```python
import os
import requests
from dotenv import load_dotenv
from spotifyconnector import SpotifyConnector
from datetime import datetime, timezone, timedelta

load_dotenv()
sp_dc   = os.environ["SP_DC"]
show_id = os.environ["SHOW_ID"]

# --- 設定 ---
SPOTIFY_EP_ID = "1xouj0WrH2klavXKzDWZbq"   # 対象エピソード
NEW_TITLE     = "Ep. 42 — How Podcasts Work"
NEW_DESC      = "<p>Episode description in HTML.</p>"
# JST 06:00 に公開 → UTC では前日 21:00
JST = timezone(timedelta(hours=9))
publish_jst  = datetime(2026, 6, 1, 6, 0, 0, tzinfo=JST)
pub_utc      = publish_jst.astimezone(timezone.utc)
# publishOn は Unix 整数、wizardDraftedToPublishOn は ISO 8601 文字列
PUBLISH_ON_UNIX = int(pub_utc.timestamp())
PUBLISH_ON_ISO  = pub_utc.strftime("%Y-%m-%dT%H:%M:%S.000Z")

BASE = "https://api-v5.anchor.fm"

# 1. Bearer トークン取得
connector = SpotifyConnector(
    base_url="https://generic.wg.spotify.com/podcasters/v0",
    client_id="05a1371ee5194c27860b3ff3ff3979d2",
    podcast_id=show_id,
    sp_dc=sp_dc,
    sp_key="",  # 引数は必須だが値は使われない（sp_dc のみで認証）
)
connector._authenticate()
bearer = connector._bearer

headers_get  = {"Authorization": f"Bearer {bearer}", "Accept": "application/json"}
headers_post = {
    **headers_get,
    "Content-Type": "application/json",
    "Origin": "https://creators.spotify.com",
    "Referer": "https://creators.spotify.com/",
}

# 2. Spotify Episode ID → Anchor numeric ID に変換
r = requests.get(
    f"{BASE}/v3/episodes/spotify:episode:{SPOTIFY_EP_ID}/episodeId?isMumsCompatible=true",
    headers=headers_get,
)
r.raise_for_status()
anchor_id = r.json()["episodeId"]
print(f"Anchor ID: {anchor_id}")

# 3. エピソードの現状を取得（既存フィールドを保持するために必要）
r = requests.get(
    f"{BASE}/v3/episodes/{anchor_id}/overview?isMumsCompatible=true&returnWebIds=true",
    headers=headers_get,
)
r.raise_for_status()
overview = r.json()

# 4. エピソードを更新
payload = {
    "userId":                   overview["userId"],
    "title":                    NEW_TITLE,
    "description":              NEW_DESC,
    "episodeType":              overview.get("podcastEpisodeType", "full"),
    "isPublished":              overview.get("isPublished", False),
    "podcastEpisodeIsExplicit": overview.get("podcastEpisodeIsExplicit", False),
    "publishOn":                PUBLISH_ON_UNIX,   # Unix 整数（ISO 文字列を送ると値がサイレントに破損）
    "wizardDraftedToPublishOn": PUBLISH_ON_ISO,    # ISO 8601 文字列（整数を送ると HTTP 400）
}
# 注：公開済みエピソードの publishOn はここでは変更できない。
r = requests.post(
    f"{BASE}/v3/episodes/{anchor_id}/update?isMumsCompatible=true",
    json=payload,
    headers=headers_post,
)
r.raise_for_status()
print("更新成功:", r.json().get("title"))

# 5. 予約状態の確認
r = requests.get(
    f"{BASE}/v3/episodes/{anchor_id}/overview?isMumsCompatible=true",
    headers=headers_get,
)
ep = r.json()
# 保存された Unix 値を比べる — 200 が返っただけでは、予約が正しく保存された証明にならない。
assert ep.get("publishOnUnixTimestamp") == PUBLISH_ON_UNIX, ep.get("publishOn")
if not ep["isPublished"]:
    print(f"予約済み: {ep['publishOn']}")
```

---

## レシピ2 — Show ID の取得

Spotify Show ID を、ほとんどのエンドポイントが必要とする anchor.fm の numeric ID に変換する。

```python
import os
import requests
from dotenv import load_dotenv
from spotifyconnector import SpotifyConnector

load_dotenv()
sp_dc   = os.environ["SP_DC"]
show_id = os.environ["SHOW_ID"]

BASE = "https://api-v5.anchor.fm"

connector = SpotifyConnector(
    base_url="https://generic.wg.spotify.com/podcasters/v0",
    client_id="05a1371ee5194c27860b3ff3ff3979d2",
    podcast_id=show_id,
    sp_dc=sp_dc,
    sp_key="",  # 引数は必須だが値は使われない（sp_dc のみで認証）
)
connector._authenticate()
bearer = connector._bearer
headers_get = {"Authorization": f"Bearer {bearer}", "Accept": "application/json"}

r = requests.get(
    f"{BASE}/v3/shows/{show_id}/legacyIds?isMumsCompatible=true",
    headers=headers_get,
)
r.raise_for_status()
ids = r.json()
print(f"User ID:    {ids['userId']}")
print(f"Station ID: {ids['stationId']}")
print(f"Web ID:     {ids['webStationId']}")
```

---

## レシピ3 — エピソードの全コメント取得

指定エピソードの公開済み・審査待ちのコメントをすべて取得する。最後のページまで `nextPageToken` をたどる。

```python
import os
import requests
from dotenv import load_dotenv
from spotifyconnector import SpotifyConnector

import s4c_pq   # リポジトリの tools/s4c_pq.py

load_dotenv()
sp_dc   = os.environ["SP_DC"]
show_id = os.environ["SHOW_ID"]

SPOTIFY_EP_ID = "1xouj0WrH2klavXKzDWZbq"
GRAPHQL_URL   = "https://creators-graph.spotify.com/v2/graph-pq"

connector = SpotifyConnector(
    base_url="https://generic.wg.spotify.com/podcasters/v0",
    client_id="05a1371ee5194c27860b3ff3ff3979d2",
    podcast_id=show_id,
    sp_dc=sp_dc,
    sp_key="",  # 引数は必須だが値は使われない（sp_dc のみで認証）
)
connector._authenticate()
bearer = connector._bearer

headers = {
    "Authorization": f"Bearer {bearer}",
    "Content-Type": "application/json",
    "Accept": "application/json",
}

# operationName -> sha256。公開バンドルから読む（ログイン不要）
HASHES = {name: op["hash"] for name, op in s4c_pq.discover().items()}


def graphql(operation, variables):
    r = requests.post(
        GRAPHQL_URL,
        json={
            "operationName": operation,
            "variables": variables,
            "extensions": {
                "persistedQuery": {"version": 1, "sha256Hash": HASHES[operation]}
            },
        },
        headers=headers,
        timeout=30,
    )
    r.raise_for_status()
    body = r.json()
    if body.get("errors"):          # 拒否された呼び出しは HTTP 200 + errors で返る
        raise RuntimeError(f"{operation}: {body['errors']}")
    return body["data"]


BOTH = [
    "LIST_COMMENT_PRIMARY_FILTER_PUBLISHED",
    "LIST_COMMENT_PRIMARY_FILTER_NEEDS_REVIEW",
]
variables = {
    "episodeUri": f"spotify:episode:{SPOTIFY_EP_ID}",
    "primaryFilters": BOTH,
    "commentTypesFilters": [
        "LIST_COMMENT_TYPE_FILTER_ROOT",
        "LIST_COMMENT_TYPE_FILTER_REPLY",
    ],
    "secondaryFilters": [],
    "repliesFilter": BOTH,
    "pageSize": 15,
    "pageToken": "",
}


comments = []
while True:
    data = graphql("getCommentsForEpisode", variables)
    # 登録済みドキュメント（2026-12-09）:
    # episodeByUri.mostRecentCommentsOrReplies { nextPageToken commentsOrReplies { … } }
    page = data["episodeByUri"]["mostRecentCommentsOrReplies"]
    comments.extend(page.get("commentsOrReplies") or [])
    if not page.get("nextPageToken"):
        break
    variables["pageToken"] = page["nextPageToken"]

print(f"{len(comments)} 件のコメントを取得")
```

どのフィールドが返るかを正確に知るには、登録済みドキュメントを表示する。
`python tools/s4c_pq.py show getCommentsForEpisode` を実行する。

---

## レシピ4 — コメントの承認と返信

審査待ちのコメントを承認し、制作者として返信する。レシピ3の `graphql()` と `HASHES` を再利用する。

```python
COMMENT_URI = "spotify:comment:7cXkaBSy1gocZ0hAtS9WsJ"
REPLY_TEXT  = "Thank you for your comment!"

# 承認
graphql("publishCommentByCommentUri", {"commentUri": COMMENT_URI})
print("コメントを承認した")

# 返信
graphql(
    "createCommentReplyByCommentUri",
    {"parentCommentUri": COMMENT_URI, "replyStr": REPLY_TEXT},
)
print("返信を投稿した")
```

どちらも公開される書き込み：承認したコメントと返信は、すぐにリスナーに見える。
「承認の取り消し」はない。

---

## レシピ5 — 登録済み GraphQL 操作の一覧

アカウントは不要。Web アプリが登録しているすべての操作と変数、およびそのうち1つの全文を表示する。

```python
import s4c_pq   # リポジトリの tools/s4c_pq.py

ops = s4c_pq.discover()
print(len(ops), "operations")
for name, op in sorted(ops.items()):
    print(op["type"], op["source"], name, s4c_pq.variables(op["doc"]))

print(s4c_pq.print_document(ops["getShowMetadata"]["doc"]))
```

---

## メディアアップロード { #media-upload }

既存エピソードに音声または動画ファイルをアップロードする。これを**公開済み**エピソードに向けると音源が差し替わる
— [REST API → 公開済みエピソードの音源差し替え](rest-api.md#replacing-the-audio-of-a-published-episode)を参照。

```python
import os
import re
import time
import requests
from dotenv import load_dotenv
from spotifyconnector import SpotifyConnector

load_dotenv()
sp_dc   = os.environ["SP_DC"]
show_id = os.environ["SHOW_ID"]

FILE_PATH     = "/path/to/episode.mp3"
SPOTIFY_EP_ID = "1xouj0WrH2klavXKzDWZbq"
BASE          = "https://api-v5.anchor.fm"

connector = SpotifyConnector(
    base_url="https://generic.wg.spotify.com/podcasters/v0",
    client_id="05a1371ee5194c27860b3ff3ff3979d2",
    podcast_id=show_id,
    sp_dc=sp_dc,
    sp_key="",  # 引数は必須だが値は使われない（sp_dc のみで認証）
)
connector._authenticate()
bearer = connector._bearer

headers_get  = {"Authorization": f"Bearer {bearer}", "Accept": "application/json"}
headers_post = {
    **headers_get,
    "Content-Type": "application/json",
    "Origin": "https://creators.spotify.com",
    "Referer": "https://creators.spotify.com/",
}

# ID 解決
r = requests.get(
    f"{BASE}/v3/episodes/spotify:episode:{SPOTIFY_EP_ID}/episodeId?isMumsCompatible=true",
    headers=headers_get,
)
anchor_id = r.json()["episodeId"]

r = requests.get(
    f"{BASE}/v3/shows/{show_id}/legacyIds?isMumsCompatible=true",
    headers=headers_get,
)
ids = r.json()
station_id = ids["stationId"]
user_id    = ids["userId"]

# Step 1: 署名付き URL 取得
# 音声 → S3（requestUuid/signedUrl/fileKey が返る）
# 動画 → GCS（uploadId/url/headers が返る）
# ファイル名はただのラベルだが、予約文字（#・スペース・非 ASCII）があるとこの呼び出しは
# HTTP 400 で失敗する — ASCII のみの名前を送ること。
stem, ext = os.path.splitext(os.path.basename(FILE_PATH))
filename  = (re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("_") or "episode") + ext.lower()
mime_type = "audio/mp3"   # 動画の場合は "video/mp4"
r = requests.get(
    f"{BASE}/v3/episodes/{anchor_id}/upload/signedUrl",
    params={"filename": filename, "type": mime_type, "isMumsCompatible": "true"},
    headers=headers_get,
    timeout=30,
)
r.raise_for_status()
signed = r.json()

# レスポンスの形でストレージバックエンドを判定
is_s3 = "signedUrl" in signed
if is_s3:                           # S3（音声）
    upload_id  = signed["requestUuid"]
    file_key   = signed["fileKey"]
    signed_url = signed["signedUrl"]
else:                               # GCS（動画）
    upload_id  = signed["uploadId"]
    signed_url = signed["url"]

# Step 2: ストレージへ PUT
# bytes を渡すと requests が Content-Length を設定する（S3 はチャンク転送を拒否）。
# timeout=(接続/書き込み, 読み取り)：接続が止まったら早く失敗させる。
with open(FILE_PATH, "rb") as f:
    file_data = f.read()

r = requests.put(
    signed_url,
    data=file_data,
    headers={"Content-Type": mime_type},
    timeout=(90, 300),
)
r.raise_for_status()
etag = r.headers.get("ETag", "").strip('"')   # 単一パート PUT：ファイルの MD5

# Step 3: 完了通知
payload = {
    "userId":               user_id,
    "uploadType":           "default",        # 音声は "default"、動画は "video"
    "origin":               "episode-media:upload",
    "caption":              filename,
    "isExtractedFromVideo": False,            # mp4/mov は True
    "uploadId":             upload_id,        # S3 は requestUuid、GCS は uploadId
    "episodeId":            anchor_id,
    "stationId":            station_id,
}
if is_s3:
    payload.update({"isMultipartUpload": False, "fileKey": file_key})
else:
    payload.update({"isMultipartUpload": True,
                    "parts": [{"partNumber": 1, "etag": etag}]})
requests.post(
    f"{BASE}/v3/upload/{upload_id}/process_upload?isMumsCompatible=true",
    json=payload,
    headers=headers_post,
    timeout=30,
).raise_for_status()

# Step 4: 完了までポーリング（音声は process_upload 後の約60秒、404 を返すことがある）
# レスポンスの形は2種類：トップレベルの "status"、または入れ子の "request.state"
# と "isAnchorFormatFileReady"。
deadline = time.monotonic() + 300          # 約5分たったらポーリングをやめる
while True:
    r = requests.get(
        f"{BASE}/v3/upload/media/{upload_id}?includeMediaValidation=true&isMumsCompatible=true",
        headers=headers_get,
        timeout=30,
    )
    if r.status_code != 404:               # 404 はレコードがまだ見えないだけ — 待ち続ける
        r.raise_for_status()               # 404 以外の HTTP エラーは本当の失敗
        body   = r.json()
        status = body.get("status") or (body.get("request") or {}).get("state")
        if status == "completed" or body.get("isAnchorFormatFileReady"):
            print("アップロード完了")
            break
        if status == "failed":
            raise RuntimeError(f"Upload failed: {body}")
    if time.monotonic() + 5 > deadline:
        raise TimeoutError("Media processing still not finished after about 5 minutes")
    time.sleep(5)

# Step 5: 確認 — 長さの正本は /overview の totalDuration（ms）
r = requests.get(
    f"{BASE}/v3/episodes/{anchor_id}/overview?isMumsCompatible=true&returnWebIds=true",
    headers=headers_get,
    timeout=30,
)
print("長さ（ms）:", r.json().get("totalDuration"))
```

---

## 補足：JST → UTC 変換ユーティリティ（日本語版のみ）

`publishOn` には Unix 整数秒を指定する。JST で考えて変換する場合。

```python
from datetime import datetime, timezone, timedelta

JST = timezone(timedelta(hours=9))

def jst_to_publish_values(year, month, day, hour, minute=0, second=0):
    """JST の日時を publishOn (Unix整数) と wizardDraftedToPublishOn (ISO文字列) に変換する"""
    publish_jst = datetime(year, month, day, hour, minute, second, tzinfo=JST)
    pub_utc = publish_jst.astimezone(timezone.utc)
    return int(pub_utc.timestamp()), pub_utc.strftime("%Y-%m-%dT%H:%M:%S.000Z")

# JST 06:00 → Unix 整数 & ISO 文字列
publish_on_unix, publish_on_iso = jst_to_publish_values(2026, 6, 1, 6, 0, 0)
# publish_on_unix → 1780261200
# publish_on_iso  → "2026-05-31T21:00:00.000Z"
```

## 補足：`spotifyconnector` でのエピソード一覧取得（日本語版のみ）

`spotifyconnector` のネイティブ機能を使う。**公開済み**のエピソードだけが返る。予約中のエピソードも
含めて一覧するには、[REST API 1-X `episodePage`](rest-api.md#episodepage-list-episodes-including-scheduled-ones) を使う。

```python
connector = SpotifyConnector(
    base_url="https://generic.wg.spotify.com/podcasters/v0",
    client_id="05a1371ee5194c27860b3ff3ff3979d2",
    podcast_id=show_id,
    sp_dc=sp_dc,
    sp_key="",  # 引数は必須だが値は使われない（sp_dc のみで認証）
)
connector._authenticate()

import datetime as dt

# start は必須。end と size も渡す（実運用のスクリプトと同じ形）。
# 実運用のスクリプトでは list() で受けている。
ep_list = list(connector.episodes(
    start=dt.date(2020, 1, 1),
    end=dt.date.today(),
    size=50,
))
for ep in ep_list:
    episode_id = ep["id"].split(":")[-1]   # "spotify:episode:XXXX" の末尾が Episode ID
    print(episode_id, ep["name"])          # タイトルは "name"
```
