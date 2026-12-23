# Recipes

End-to-end Python implementation examples for common workflows.

---

## Setup

Install the required packages:

```bash
pip install requests spotifyconnector python-dotenv
```

Create a `.env` file:

```ini
SP_DC=your_sp_dc_value_here
SHOW_ID=your_show_id_here
```

The GraphQL recipes (3 and 4) also need `tools/s4c_pq.py` from the
[repository](https://github.com/higuchiki/spotify-for-creators-api/blob/main/tools/s4c_pq.py)
on your import path — it reads the persisted-query hashes from the public
web-app bundles. See [GraphQL API → Request Format](graphql.md#request-format).

!!! warning "Recipes 3 and 4 were rewritten in December 2026"
    The earlier versions sent `"query": ""` without a registered hash, which
    the endpoint has rejected since October 2026. The versions below use the persisted-query format.
    The request shape is the one in production use for analytics and comment
    reads; the two **mutations** in Recipe 4 have not been re-run since the
    change — try them on a disposable show first.

---

## Recipe 1 — Update Episode Metadata

Update the title, description, and scheduled publish time of an existing
episode identified by its Spotify Episode ID.

```python
import os
import requests
from dotenv import load_dotenv
from spotifyconnector import SpotifyConnector
from datetime import datetime, timezone, timedelta

load_dotenv()
sp_dc   = os.environ["SP_DC"]
show_id = os.environ["SHOW_ID"]

# --- Configuration ---
SPOTIFY_EP_ID = "1xouj0WrH2klavXKzDWZbq"   # target episode
NEW_TITLE     = "Ep. 42 — How Podcasts Work"
NEW_DESC      = "<p>Episode description in HTML.</p>"
# Publish at 06:00 JST → 21:00 UTC previous day
JST = timezone(timedelta(hours=9))
publish_jst  = datetime(2026, 6, 1, 6, 0, 0, tzinfo=JST)
pub_utc      = publish_jst.astimezone(timezone.utc)
# publishOn expects a Unix integer; wizardDraftedToPublishOn expects ISO 8601
PUBLISH_ON_UNIX = int(pub_utc.timestamp())
PUBLISH_ON_ISO  = pub_utc.strftime("%Y-%m-%dT%H:%M:%S.000Z")

BASE = "https://api-v5.anchor.fm"

# 1. Obtain Bearer token
connector = SpotifyConnector(
    base_url="https://generic.wg.spotify.com/podcasters/v0",
    client_id="05a1371ee5194c27860b3ff3ff3979d2",
    podcast_id=show_id,
    sp_dc=sp_dc,
    sp_key="",  # required arg, but ignored — sp_dc alone authenticates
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

# 2. Convert Spotify Episode ID → Anchor numeric ID
r = requests.get(
    f"{BASE}/v3/episodes/spotify:episode:{SPOTIFY_EP_ID}/episodeId?isMumsCompatible=true",
    headers=headers_get,
)
r.raise_for_status()
anchor_id = r.json()["episodeId"]
print(f"Anchor ID: {anchor_id}")

# 3. Fetch current episode state (required to preserve existing fields)
r = requests.get(
    f"{BASE}/v3/episodes/{anchor_id}/overview?isMumsCompatible=true&returnWebIds=true",
    headers=headers_get,
)
r.raise_for_status()
overview = r.json()

# 4. Update the episode
payload = {
    "userId":                   overview["userId"],
    "title":                    NEW_TITLE,
    "description":              NEW_DESC,
    "episodeType":              overview.get("podcastEpisodeType", "full"),
    "isPublished":              overview.get("isPublished", False),
    "podcastEpisodeIsExplicit": overview.get("podcastEpisodeIsExplicit", False),
    "publishOn":                PUBLISH_ON_UNIX,   # Unix integer (ISO string silently corrupts)
    "wizardDraftedToPublishOn": PUBLISH_ON_ISO,    # ISO 8601 string (integer returns HTTP 400)
}
# Note: publishOn of an already *published* episode cannot be changed here.
r = requests.post(
    f"{BASE}/v3/episodes/{anchor_id}/update?isMumsCompatible=true",
    json=payload,
    headers=headers_post,
)
r.raise_for_status()
print("Update successful:", r.json().get("title"))

# 5. Verify scheduled state
r = requests.get(
    f"{BASE}/v3/episodes/{anchor_id}/overview?isMumsCompatible=true",
    headers=headers_get,
)
ep = r.json()
# Compare the stored Unix value — a 200 response alone does not prove the
# schedule was stored correctly.
assert ep.get("publishOnUnixTimestamp") == PUBLISH_ON_UNIX, ep.get("publishOn")
if not ep["isPublished"]:
    print(f"Scheduled for: {ep['publishOn']}")
```

---

## Recipe 2 — Fetch Show IDs

Convert a Spotify Show ID into the anchor.fm numeric IDs required by
most endpoints.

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
    sp_key="",  # required arg, but ignored — sp_dc alone authenticates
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

## Recipe 3 — Fetch All Comments for an Episode

Retrieve all published and pending-review comments for a given episode,
following `nextPageToken` until the last page.

```python
import os
import requests
from dotenv import load_dotenv
from spotifyconnector import SpotifyConnector

import s4c_pq   # tools/s4c_pq.py from the repository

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
    sp_key="",  # required arg, but ignored — sp_dc alone authenticates
)
connector._authenticate()
bearer = connector._bearer

headers = {
    "Authorization": f"Bearer {bearer}",
    "Content-Type": "application/json",
    "Accept": "application/json",
}

# operationName -> sha256, read from the public bundles (no login needed)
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
    if body.get("errors"):          # rejected calls arrive as HTTP 200 + errors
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
    # Registered document (2026-12-09):
    # episodeByUri.mostRecentCommentsOrReplies { nextPageToken commentsOrReplies { … } }
    page = data["episodeByUri"]["mostRecentCommentsOrReplies"]
    comments.extend(page.get("commentsOrReplies") or [])
    if not page.get("nextPageToken"):
        break
    variables["pageToken"] = page["nextPageToken"]

print(f"{len(comments)} comment(s) fetched")
```

To see exactly which fields come back, print the registered document:
`python tools/s4c_pq.py show getCommentsForEpisode`.

---

## Recipe 4 — Approve and Reply to a Comment

Approve a pending comment and post a creator reply. Reuses `graphql()` and
`HASHES` from Recipe 3.

```python
COMMENT_URI = "spotify:comment:7cXkaBSy1gocZ0hAtS9WsJ"
REPLY_TEXT  = "Thank you for your comment!"

# Approve
graphql("publishCommentByCommentUri", {"commentUri": COMMENT_URI})
print("Comment approved")

# Reply
graphql(
    "createCommentReplyByCommentUri",
    {"parentCommentUri": COMMENT_URI, "replyStr": REPLY_TEXT},
)
print("Reply posted")
```

Both are public-facing writes: an approved comment and a reply are visible
to listeners immediately, and there is no "un-approve".

---

## Recipe 5 — List the Registered GraphQL Operations

No account needed. Prints every operation the web app has registered,
with its variables, and the full text of one of them.

```python
import s4c_pq   # tools/s4c_pq.py from the repository

ops = s4c_pq.discover()
print(len(ops), "operations")
for name, op in sorted(ops.items()):
    print(op["type"], op["source"], name, s4c_pq.variables(op["doc"]))

print(s4c_pq.print_document(ops["getShowMetadata"]["doc"]))
```

---

## Media Upload

Upload an audio or video file to an existing episode. Pointing this at a
**published** episode replaces its audio — see
[REST API → Replacing the audio of a published episode](rest-api.md#replacing-the-audio-of-a-published-episode).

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
    sp_key="",  # required arg, but ignored — sp_dc alone authenticates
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

# Resolve IDs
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

# Step 1: Get signed URL
# Audio → S3 (returns requestUuid/signedUrl/fileKey)
# Video → GCS (returns uploadId/url/headers)
# The filename is only a label, but reserved characters (#, spaces, non-ASCII)
# make this call fail with HTTP 400 — send an ASCII-only name.
stem, ext = os.path.splitext(os.path.basename(FILE_PATH))
filename  = (re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("_") or "episode") + ext.lower()
mime_type = "audio/mp3"   # adjust for video: "video/mp4"
r = requests.get(
    f"{BASE}/v3/episodes/{anchor_id}/upload/signedUrl",
    params={"filename": filename, "type": mime_type, "isMumsCompatible": "true"},
    headers=headers_get,
    timeout=30,
)
r.raise_for_status()
signed = r.json()

# Detect storage backend by response shape
is_s3 = "signedUrl" in signed
if is_s3:                           # S3 (audio)
    upload_id  = signed["requestUuid"]
    file_key   = signed["fileKey"]
    signed_url = signed["signedUrl"]
else:                               # GCS (video)
    upload_id  = signed["uploadId"]
    signed_url = signed["url"]

# Step 2: PUT to storage
# bytes → requests sets Content-Length (S3 rejects chunked encoding).
# timeout=(connect/write, read): fail fast if the connection stalls.
with open(FILE_PATH, "rb") as f:
    file_data = f.read()

r = requests.put(
    signed_url,
    data=file_data,
    headers={"Content-Type": mime_type},
    timeout=(90, 300),
)
r.raise_for_status()
etag = r.headers.get("ETag", "").strip('"')   # single-part PUT: MD5 of the file

# Step 3: Notify completion
payload = {
    "userId":               user_id,
    "uploadType":           "default",        # "default" for audio; "video" for video
    "origin":               "episode-media:upload",
    "caption":              filename,
    "isExtractedFromVideo": False,            # True for mp4/mov
    "uploadId":             upload_id,        # requestUuid for S3, uploadId for GCS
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

# Step 4: Poll until complete (audio may return 404 for ~60s after process_upload)
# Two response shapes exist: top-level "status", or nested "request.state"
# plus "isAnchorFormatFileReady".
deadline = time.monotonic() + 300          # stop polling about 5 minutes from now
while True:
    r = requests.get(
        f"{BASE}/v3/upload/media/{upload_id}?includeMediaValidation=true&isMumsCompatible=true",
        headers=headers_get,
        timeout=30,
    )
    if r.status_code != 404:               # a 404 means the record is not visible yet — keep waiting
        r.raise_for_status()               # any other HTTP error is a real failure
        body   = r.json()
        status = body.get("status") or (body.get("request") or {}).get("state")
        if status == "completed" or body.get("isAnchorFormatFileReady"):
            print("Upload complete")
            break
        if status == "failed":
            raise RuntimeError(f"Upload failed: {body}")
    if time.monotonic() + 5 > deadline:
        raise TimeoutError("Media processing still not finished after about 5 minutes")
    time.sleep(5)

# Step 5: Confirm — the authoritative duration is totalDuration (ms) in /overview
r = requests.get(
    f"{BASE}/v3/episodes/{anchor_id}/overview?isMumsCompatible=true&returnWebIds=true",
    headers=headers_get,
    timeout=30,
)
print("Duration (ms):", r.json().get("totalDuration"))
```
