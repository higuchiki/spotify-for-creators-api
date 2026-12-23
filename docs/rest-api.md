# REST API Reference

**Base URL:** `https://api-v5.anchor.fm`

The anchor.fm internal REST API handles episode creation, metadata
read/write, show settings, and media upload. It predates and coexists with
the GraphQL API — Anchor's acquisition by Spotify left this backend intact.

---

## Common Headers

All requests require:

```
Authorization: Bearer {bearer_token}
Accept: application/json
```

POST / PUT requests additionally require:

```
Content-Type: application/json
Origin: https://creators.spotify.com
Referer: https://creators.spotify.com/
```

## Common Query Parameters

| Parameter | Description |
|-----------|-------------|
| `isMumsCompatible=true` | Required on every endpoint. Never omit. |
| `returnWebIds=true` | Recommended on `/overview`. Omitting it may drop some fields. |

---

## ID System

The anchor.fm API uses **anchor numeric IDs** (integers), not the Spotify
string IDs visible in the S4C UI. You need to convert between them before
calling most endpoints.

| ID type | Example | Used in |
|---------|---------|---------|
| Spotify Episode ID | `"1xouj0WrH2klavXKzDWZbq"` | S4C UI, GraphQL |
| Anchor Episode ID | `123456789` | anchor.fm REST endpoints |
| Spotify Show ID | `"YOUR_SHOW_ID"` | S4C UI, GraphQL |
| Station ID (numeric) | `YOUR_STATION_ID` | anchor.fm REST endpoints |

---

## 1-A. Spotify Episode ID → Anchor Numeric ID

```
GET /v3/episodes/spotify:episode:{SPOTIFY_EP_ID}/episodeId?isMumsCompatible=true
```

Translates a Spotify Episode ID into the numeric ID required by all other
episode endpoints.

### Response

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

## 1-B. Get Episode Overview

```
GET /v3/episodes/{ANCHOR_ID}/overview?isMumsCompatible=true&returnWebIds=true
```

Returns the current metadata for an episode.

### Response fields

| Field | Type | Description |
|-------|------|-------------|
| `title` | string | Episode title |
| `description` | string | Description HTML |
| `isPublished` | boolean | Whether the episode is published |
| `publishOn` | string \| null | Publish time (UTC ISO 8601). Absent/null for a draft with no schedule |
| `publishOnUnixTimestamp` | integer \| null | The same instant as Unix seconds — the reliable field for checking what a write actually stored |
| `isDraft` | boolean | **Do not use for state detection** — it is `true` for scheduled episodes too (see below) |
| `totalDuration` | integer | Audio length in **milliseconds**; `0` when no media is attached. The authoritative duration after an upload or audio replacement |
| `episodeAudios` | array | Attached media; `episodeAudios[0].duration` equals `totalDuration` and `episodeAudios[0].modified` changes when the audio is replaced |
| `userId` | integer | Account user ID — required for update calls |
| `podcastEpisodeType` | string | `"full"` / `"trailer"` / `"bonus"` |
| `podcastEpisodeIsExplicit` | boolean | Explicit content flag |

### Episode state matrix

Decide the state from `isPublished` and the publish time only
(confirmed on a production show, 2026-11-08):

| `isPublished` | `publishOnUnixTimestamp` | State |
|--------------|--------------------------|-------|
| `true` | any | **Published** |
| `false` | in the future | **Scheduled** |
| `false` | in the past | **Overdue** — the scheduled time passed but the episode is not live; needs a manual look |
| `false` | absent | **Draft** (no schedule) |

!!! warning "`isDraft` is not a state flag"
    A scheduled episode returns `isPublished: false` **and** `isDraft: true`
    while the S4C UI shows it as *Scheduled*. `isDraft` is therefore `true`
    for both drafts and scheduled episodes — ignore it.

!!! note "Drafts and HTTP 403"
    In May 2026 this endpoint returned **HTTP 403 Forbidden** for a draft on
    our test show (even from a live browser session; the S4C UI loaded draft
    data through GraphQL). This is not universal: in November 2026 the same
    call on an empty draft created through 1-S returned 200 on a production
    show. Handle 403 as "possible for drafts" rather than relying on either
    behaviour, and use the episode list (1-X `episodePage`) if you only need
    to find drafts and scheduled episodes.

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

## 1-C. Update Episode (Title / Description / Publish Date)

```
POST /v3/episodes/{ANCHOR_ID}/update?isMumsCompatible=true
```

Updates episode metadata. You can change the title, description, episode
type, explicit flag, and scheduled publish time in a single call.

### Request body

```json
{
  "userId": YOUR_USER_ID,
  "title": "Episode title",
  "description": "<p>Episode description HTML</p>",
  "episodeType": "full",
  "isPublished": false,
  "podcastEpisodeIsExplicit": false,
  "publishOn": 1780261200,
  "wizardDraftedToPublishOn": "2026-05-31T21:00:00.000Z"
}
```

(`1780261200` = `2026-05-31T21:00:00Z` = 2026-06-01 06:00 JST.)

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `userId` | integer | Yes | Copy directly from the `/overview` response |
| `title` | string | Yes | Omitting it risks the server setting a blank title |
| `description` | string | Yes | HTML format |
| `episodeType` | string | Yes | `"full"` / `"trailer"` / `"bonus"` |
| `isPublished` | boolean | Yes | Pass the current value from `/overview` to preserve state |
| `podcastEpisodeIsExplicit` | boolean | Yes | Same as above |
| `publishOn` | integer | No | **Unix timestamp (seconds).** Required when scheduling. See warning below |
| `wizardDraftedToPublishOn` | string | No | UTC ISO 8601 string for the **same instant** as `publishOn` |

!!! warning "Send every field, every time"
    This is not a partial update. Read the current values from `/overview`
    first, change only what you mean to change, and send the full set back —
    a field you leave out may be blanked.

### Response

HTTP 200 on success:

```json
{
  "description": "<p>Episode description HTML</p>",
  "title": "Episode title",
  "didChangePublishState": true,
  "shareUrl": "https://creators.spotify.com/pod/show/..."
}
```

!!! warning "Scheduling behaviour"
    Sending `isPublished: false` together with a future `publishOn` schedules
    the episode. `/overview` keeps returning `isPublished: false` (and
    `isDraft: true`) until the publish time arrives; the S4C UI shows the
    episode as *Scheduled*. This is the correct way to schedule an episode.

!!! warning "Published episodes lock publishOn"
    Once an episode is published (`isPublished: true`), you cannot change
    `publishOn` via this endpoint. Use the S4C UI or Playwright to modify
    the publish date of a live episode.

!!! warning "`publishOn` must be a Unix timestamp integer"
    `publishOn` expects a **Unix timestamp in integer seconds**, not an ISO 8601
    string. Sending an ISO string (e.g. `"2026-06-01T21:00:00.000Z"`) causes
    the server to parse only the leading digits as an integer — `"2026"` becomes
    `2026` seconds, storing `1970-01-01T00:33:46.000Z`.

    `wizardDraftedToPublishOn` is the opposite: it requires an **ISO 8601
    string**. Sending an integer returns HTTP 400.

    ```python
    from datetime import datetime, timezone, timedelta
    JST = timezone(timedelta(hours=9))
    publish_jst = datetime(2026, 6, 1, 6, 0, 0, tzinfo=JST)
    pub_utc = publish_jst.astimezone(timezone.utc)
    publish_on_unix = int(pub_utc.timestamp())                    # → 1780261200
    publish_on_iso  = pub_utc.strftime("%Y-%m-%dT%H:%M:%S.000Z") # → "2026-05-31T21:00:00.000Z"
    ```

=== "Python"
    ```python
    pub_utc = publish_jst.astimezone(timezone.utc)
    payload = {
        "userId": overview["userId"],
        "title": "New episode title",
        "description": "<p>New description</p>",
        "episodeType": overview.get("podcastEpisodeType", "full"),
        "isPublished": overview.get("isPublished", False),
        "podcastEpisodeIsExplicit": overview.get("podcastEpisodeIsExplicit", False),
        "publishOn": int(pub_utc.timestamp()),                    # Unix integer
        "wizardDraftedToPublishOn": pub_utc.strftime("%Y-%m-%dT%H:%M:%S.000Z"),  # ISO string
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
      -d '{"userId":YOUR_USER_ID,"title":"New title","description":"<p>Desc</p>","episodeType":"full","isPublished":false,"podcastEpisodeIsExplicit":false,"publishOn":1780261200,"wizardDraftedToPublishOn":"2026-05-31T21:00:00.000Z"}' \
      "https://api-v5.anchor.fm/v3/episodes/${ANCHOR_ID}/update?isMumsCompatible=true"
    ```

---

## 1-D. Get Region

```
GET /v3/region?isMumsCompatible=true
```

Returns the user account's region. Called automatically when loading the
episode detail page.

**Example response:** `{ "region": "JP" }`

---

## 1-E. Get Sponsored Content Status

```
GET /v3/episodes/{ANCHOR_ID}/sponsoredContentStatus?isMumsCompatible=true
```

Returns whether the episode contains sponsored content.

**Response:** `{ "containsSponsoredContent": false }`

---

## 1-F. Get Cover Art Colors

```
POST /MultiGetColor?isMumsCompatible=true
```

Returns the color palette extracted from an image URL. Called when
rendering cover art in the UI.

### Request body

```json
{
  "color_queries": [
    { "url": "https://anchor-generated-image-bank.s3.amazonaws.com/...jpg" }
  ]
}
```

---

## 1-G. Get Episode Form Data (Batch)

```
GET /v3/episodes/pcdFormData?episodeUri[]=spotify:episode:{SPOTIFY_EP_ID}&isMumsCompatible=true
```

You can supply multiple `episodeUri[]` parameters to batch-fetch form data.
Called when the episode list page loads.

---

## 1-H. Get Show Metadata

```
GET /v3/stations/{STATION_ID}/metadata?isMumsCompatible=true
```

Returns show-level information: title, description, categories, cover art,
and distribution flags. Called when the show settings page loads.

The `STATION_ID` is the anchor numeric station ID (distinct from the user
ID). You can obtain it via the ID conversion endpoint (1-L).

### Response fields

| Field | Type | Description |
|-------|------|-------------|
| `rssFeedUrl` | string | RSS feed URL |
| `podcastName` | string | Show title |
| `podcastDescription` | string | Show description |
| `podcastAuthorName` | string | Author name |
| `podcastAuthorEmail` | string | Author email |
| `podcastImage` | string | Cover art URL (original size) |
| `podcastImage400` | string | Cover art URL (400 px) |
| `podcastCategory` | string | Category in `"Arts\|Design"` format |
| `podcastLanguage` | string | Language code (e.g. `"ja"`) |
| `language` | string | Same as `podcastLanguage` |
| `isDistributedOnSpotify` | boolean | Whether the show is on Spotify |
| `isRssFeedDisabled` | boolean | Whether the RSS feed is disabled |
| `hasPublishedEpisode` | boolean | Whether at least one episode is published |
| `distributionEligibilityForPaywalls` | string | Paywall eligibility (`"eligible"` etc.) |
| `isStationOver30DaysOld` | boolean | Whether the show is older than 30 days |
| `isStationMarkedAsSpam` | boolean | Whether the show is flagged as spam |

---

## 1-I. Get Partner IDs

```
POST /v3/{USER_ID}/partnerIds?isMumsCompatible=true
```

Returns partner IDs related to monetisation (ads, Fan Support, etc.).
Called when the show settings page loads.

---

## 1-J. Get User Verification Status

```
GET /v3/users/verification?isMumsCompatible=true
```

Returns the account's identity verification state.

---

## 1-K. Onboarding Status

```
GET /v3/onboarding/redirectStatus/{USER_ID}/?isMumsCompatible=true
GET /v3/onboarding/steps/{USER_ID}/?userId={USER_ID}&isMumsCompatible=true
```

Returns onboarding progress for new users. Has no practical effect on
established accounts.

---

## 1-L. Spotify Show ID → Anchor Numeric IDs

```
GET /v3/shows/{SPOTIFY_SHOW_ID}/legacyIds?isMumsCompatible=true
```

Converts a Spotify Show ID into the anchor.fm internal numeric IDs needed
by most other endpoints.

### Response

```json
{
  "userId": YOUR_USER_ID,
  "stationId": YOUR_STATION_ID,
  "webStationId": "112fef78c"
}
```

| Field | Description |
|-------|-------------|
| `stationId` | The numeric ID used in episode list, metadata, and other endpoints |
| `userId` | The numeric user account ID |
| `webStationId` | The URL slug (vanity ID) |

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

## 1-M. Update Episode List Index

```
POST /v3/stations/{STATION_ID}/episode-list-index?isMumsCompatible=true
```

Synchronises the episode list index. Called automatically by the browser
when the episode list page loads.

**Response:** `{ "success": true }`

---

## 1-N. Get Show Form Data

```
GET /v3/stations/{STATION_ID}/pcdForm?isMumsCompatible=true
```

**Response:** `{ "formUrl": "" }`

---

## 1-O. Get Distribution Settings

```
GET /v3/stations/{STATION_ID}/distribution?isMumsCompatible=true
```

Returns the show's distribution and RSS status. Called when the episode
list page loads.

### Response fields

| Field | Type | Description |
|-------|------|-------------|
| `canEnableRss` | boolean | Whether RSS distribution can be enabled |
| `externalUrls` | object | E.g. `{"spotify": "https://open.spotify.com/show/..."}` |
| `spotifyDistributionStatus` | string | Spotify distribution status |
| `spotifyShowUri` | string | Spotify Show URI |
| `platforms` | array | List of active distribution platforms |
| `vanitySlug` | string | URL slug |
| `isEnterprisePodcast` | boolean | Enterprise plan flag |

---

## 1-P. Get User Settings

```
GET /v3/users/{USER_ID}/settings/termsAndContactability?isMumsCompatible=true
```

### Example response

```json
{
  "termsOfServiceVersion": 1,
  "agreedToMinimumRequiredTermsOfService": true,
  "contactabilityStatus": "optedOut",
  "countryRule": "needsResponseOptInSelected"
}
```

---

## 1-Q. Update Sponsored Content Status

```
PUT /v3/episodes/{ANCHOR_ID}/sponsoredContentStatus?isMumsCompatible=true
```

Sets whether the episode contains sponsored content. Called automatically
when saving an episode.

### Request body

```json
{
  "containsSponsoredContent": false,
  "publishOn": 1780261200
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `containsSponsoredContent` | boolean | Yes | Whether the episode includes sponsored content |
| `publishOn` | integer | Yes | Publish time as a **Unix timestamp in seconds** (not ISO 8601) |

!!! warning
    `publishOn` here is a **Unix timestamp (integer seconds)**, not an ISO 8601
    string. Passing an ISO 8601 string will silently corrupt the value.

---

## 1-R. Sync Monetisation Lifecycle

```
POST /v5/monetization-lifecycle/{STATION_ID}/sync-and-fetch?isMumsCompatible=true
```

Synchronises and fetches the monetisation state (e.g. Spotify Partner
Program). Called when the episode list page loads.

### Key response fields

| Field | Description |
|-------|-------------|
| `products.SPOTIFY_PARTNER_PROGRAM.lifecycleState` | Partner program state |
| `products.SPOTIFY_PARTNER_PROGRAM.pendingRequirements` | Outstanding requirements |

---

## 1-S. Create a New Episode

```
POST /v3/stations/{STATION_ID}/episodes?isMumsCompatible=true
```

Creates an empty episode record. This is the first step in the episode
wizard — it allocates the episode ID before audio or metadata are set.

### Request body

```json
{ "hourOffset": -9 }
```

| Parameter | Type | Description |
|-----------|------|-------------|
| `hourOffset` | integer | User timezone offset (JST = `-9`) |

### Response

```json
{
  "episodeId": 120529038,
  "stationId": YOUR_STATION_ID
}
```

!!! note "Three-step episode creation"
    1. `POST /v3/stations/{STATION_ID}/episodes` — allocate the episode record (this endpoint)
    2. Upload audio/video via the media upload flow (6-A through 6-D)
    3. `POST /v3/episodes/{ANCHOR_ID}/update` (1-C) — set title, description, and publish settings

---

## 1-T. Update Show Metadata

```
POST /v3/stations/{STATION_ID}/metadata?isMumsCompatible=true
```

Updates show-level metadata: title, description, author, category, language,
and explicit flag. Called when the podcast settings page is saved.

### Request body

```json
{
  "podcastName": "Your Podcast Title",
  "podcastDescription": "Show description",
  "podcastAuthorName": "Author Name",
  "podcastCategory": "Arts|Design",
  "podcastLanguage": "ja",
  "podcastEpisodeIsExplicit": false
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `podcastName` | string | Yes | Show title (max 100 characters) |
| `podcastDescription` | string | No | Show description (max 600 characters) |
| `podcastAuthorName` | string | No | Author name (max 80 characters) |
| `podcastCategory` | string | No | Category in `"Arts\|Design"` format; fetch valid values from `/v3/settings/podcast-category/options` |
| `podcastLanguage` | string | No | Language code (e.g. `"ja"`) |
| `podcastEpisodeIsExplicit` | boolean | No | Explicit content flag |

**HTTP 200** returns the updated metadata object.

!!! warning "Resend the whole object"
    Treat this as a full replace (confirmed in use 2026-08-30): `GET` the
    current metadata (1-H), change the fields you want, and `POST` everything
    back. Sending only the changed field risks clearing the others.

!!! note "`podcastDescription` is plain text"
    The show description is stored and returned as plain text — an existing
    description containing the literal characters `M&amp;A` came back
    unchanged, i.e. entities are not decoded and HTML is not interpreted.
    Do not put `<a>` tags or other markup in it. (The *episode*
    `description` in 1-C is HTML; the two fields behave differently.)

---

## 1-U. Update Vanity Slug

```
POST /v3/settings?isMumsCompatible=true
```

Updates the show's custom URL slug.

### Request body

```json
{ "webStationId": "your-vanity-slug" }
```

!!! warning
    `webStationId` must be globally unique. Using an already-taken slug may
    return **409 Conflict**.

---

## 1-V. Image Upload Flow (Cover Art / Episode Thumbnail)

Cover art and episode thumbnails share the same upload pipeline but use
different endpoints. The pipeline is **separate** from the media upload
pipeline (6-A through 6-D).

### 1-V-1. Get a Signed Upload URL

**Show cover art:**
```
GET /v3/stations/{STATION_ID}/images/upload/signed_url?isMumsCompatible=true
```

**Episode thumbnail:**
```
GET /v3/episodes/{ANCHOR_ID}/images/upload/signed_url?isMumsCompatible=true
```

**Response:**
```json
{
  "url": "https://storage.googleapis.com/anchor-image-storage-production/{UUID}/{FILENAME}?X-Goog-Algorithm=...",
  "uploadId": "a46e21a4-1d2d-1686-1355-905e191a3bef"
}
```

### 1-V-2. PUT the Image to Google Cloud Storage

```
PUT {signed_url}
Content-Type: image/png   # or image/jpeg
```

No auth headers needed — the signature is embedded in the URL.

### 1-V-3. Notify Upload Completion

**Show cover art:**
```
POST /v3/stations/{STATION_ID}/images/upload/{UPLOAD_ID}/process_upload?isMumsCompatible=true
```
Body: `{}` or empty.

**Episode thumbnail:**
```
POST /v3/episodes/{ANCHOR_ID}/images/upload/{UPLOAD_ID}/process_upload?isMumsCompatible=true
```

Body:
```json
{
  "episodeId": 120520683,
  "uploadType": "episode_image"
}
```

### 1-V-4. Poll for Completion

**Show cover art:**
```
GET /v3/stations/{STATION_ID}/images/upload/{UPLOAD_ID}/?isMumsCompatible=true
```

**Episode thumbnail:**
```
GET /v3/episodes/{ANCHOR_ID}/images/upload/{UPLOAD_ID}/?isMumsCompatible=true
```

Poll until `status` equals `"completed"` (typically a few seconds).

---

## 1-W. Monetisation Endpoints

Called from the monetisation page (`/pod/show/{SHOW_ID}/monetize/...`):

```
GET /v4/paywalls/{STATION_ID}/lifecycle-state?isMumsCompatible=true
GET /v6/wallet/{STATION_ID}/availability?isMumsCompatible=true
GET /v6/wallet/{STATION_ID}/?isMumsCompatible=true
GET /v3/paywalls/{STATION_ID}/?isMumsCompatible=true
```

These endpoints return paywall and wallet state. Used together with 1-R.

---

## 1-X. Show Settings Page Endpoints

Called from the podcast settings page (`/pod/show/{SHOW_ID}/podcast/edit`):

```
GET /v3/stations/{STATION_ID}/episodePage?isMumsCompatible=true
GET /v3/station/{STATION_ID}/episodes/featured?isMumsCompatible=true
GET /v3/stations/{STATION_ID}/hostRecommendations?isMumsCompatible=true
```

The last two return "Start Here" featured episode and host recommendation
settings.

### `episodePage` — list episodes including scheduled ones

```
GET /v3/stations/{STATION_ID}/episodePage?orderBy=publishOn&limit=50&isMumsCompatible=true
```

This is the list behind the S4C episode table. Unlike
`spotifyconnector`'s `episodes()` — which returns **published** episodes
only — it also returns **scheduled** episodes (confirmed 2026-10-31) and
leftover drafts (an empty draft shows up with `title: null`).

| Response field | Description |
|----------------|-------------|
| `items[]` | Episodes. Each item includes `episodeId` (the Anchor ID), `title`, `description`, `isPublished`, `publishOnUnixTimestamp`, `duration` (ms) |
| `next` | Path of the next page (already containing its own query string), or empty on the last page |

```python
def list_station_episodes(station_id, headers_get, limit=50):
    items, path = [], f"/v3/stations/{station_id}/episodePage?orderBy=publishOn&limit={limit}"
    for _ in range(50):                      # hard stop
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

## 1-Y. Distribution Page Endpoints

Called from the distribution page (`/pod/show/{SHOW_ID}/podcast/distribution`):

```
GET /v3/onboarding/redirectStatus/{STATION_ID}/?isMumsCompatible=true
GET /v3/onboarding/steps/{STATION_ID}/?userId={USER_ID}&isMumsCompatible=true
GET /v3/stations/status?isMumsCompatible=true
```

!!! note "Path ID of the onboarding endpoints"
    These are the same two onboarding endpoints as [1-K](#1-k-onboarding-status). The captures recorded the path
    segment as the user ID in 1-K and as the station ID here; which one the
    server actually expects (or whether it accepts both) has **not been
    determined**. The two IDs are different values — see 1-L.

!!! note "Measured 2026-12-24"
    With an account that has access to the show but is not its hosting
    owner, both onboarding endpoints returned **HTTP 403**
    (`User lacks some of the required permissions: HOSTED_OWNER_ONLY`) with
    either ID in the path, and so did `/v3/stations/status`. The question
    above therefore stays open.

`/v3/stations/status` returns a list of all shows associated with the
currently authenticated user in the browser session.

!!! warning
    With the Bearer token obtained through `spotifyconnector` this endpoint
    returned **HTTP 403** (June 2026). To list your shows from a script, use
    the GraphQL operation
    [`getShowsForUser`](graphql.md#getshowsforuser-list-all-shows-for-the-authenticated-user)
    instead.

---

## 1-Z. Delete Episode

```
POST /v3/episodes/{ANCHOR_ID}/delete?isMumsCompatible=true
```

Permanently deletes an episode. Works on drafts, scheduled (not yet
published) episodes, and published episodes alike.

### Request body

```json
{}
```

An empty JSON body is sufficient. The episode is identified entirely by the
`{ANCHOR_ID}` path segment (the numeric Anchor ID, not the Spotify episode
URI — resolve it first via 1-A if you only have the Spotify ID).

### Response

```json
{}
```

Returns `200` on success.

!!! warning "Irreversible"
    There is no trash/restore step — a successful call removes the episode
    immediately. Confirm the `{ANCHOR_ID}` resolves to the intended episode
    (e.g. via `/overview`, 1-B) before calling.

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

## Known Quirks

### description field — server-side transformations

When the server stores the `description` field, it automatically applies
these transformations:

| Input | Stored as |
|-------|-----------|
| `<br>` | `<br />` |
| `<a href="...">` | `<a href="..." rel="ugc noopener noreferrer" target="_blank">` |

If you compare the raw value from `/overview` against the value you
originally posted, they will not match exactly. Normalise both sides before
comparing.

### publishOn must be a Unix timestamp integer — not an ISO 8601 string

Passing an ISO 8601 string (e.g. `"2026-06-01T21:00:00.000Z"`) as `publishOn`
in the update body will silently corrupt the value. The server parses only the
leading digits as an integer — `"2026"` becomes `2026` seconds from epoch,
producing `"1970-01-01T00:33:46.000Z"`.

Always pass `publishOn` as a Unix timestamp integer:

```python
publishOn = int(datetime(2026, 5, 31, 21, 0, 0, tzinfo=timezone.utc).timestamp())
# → 1780261200
```

After any write, read `/overview` back and check `publishOnUnixTimestamp` —
the server coerces a wrong type without raising an error, so a 200 response
alone proves nothing.

`wizardDraftedToPublishOn` behaves oppositely — it requires an ISO 8601 string
and returns HTTP 400 if given an integer. See section 1-C for the full example.

---

## Media Upload Flow (Audio / Video)

See [Recipes — Media upload](recipes.md#media-upload) for the full
end-to-end Python example using endpoints **6-A through 6-D**.

### Supported formats

`mp3`, `m4a`, `aifc`, `aiff`, `ogg`, `wav`, `flac`, `mp4`, `mov`

### File size limits

| Type | Limit |
|------|-------|
| Video | 4 GB |
| Audio | 500 MB |

### 6-A. Get a Signed Upload URL

```
GET /v3/episodes/{ANCHOR_ID}/upload/signedUrl?filename={FILENAME}&type={MIME_TYPE}&isMumsCompatible=true
```

| Parameter | Example | Description |
|-----------|---------|-------------|
| `filename` | `episode.mp4` | File name to upload |
| `type` | `video/mp4` | MIME type |

!!! warning "Sanitise the file name"
    A `filename` containing reserved characters (`#`, spaces, non-ASCII
    text…) is rejected with **HTTP 400** ("must be url encoded"; seen
    2026-11-02). The simplest fix is to send an ASCII-only name — replace
    everything outside `A–Z a–z 0–9 . _ -` with `_`. The name is only a
    label; it does not have to match the local file. If this step fails
    after 1-S, the draft created by 1-S is left behind, still empty (see
    [Recovering from a failed upload](#recovering-from-a-failed-upload)).

**Response — two variants depending on storage backend:**

Audio files are routed to **AWS S3** and return:
```json
{
  "requestUuid": "b8c96d9c-1d37-45a5-7ba3-2dcfb17e1fdc",
  "fileKey": "b8c96d9c-1d37-45a5-7ba3-2dcfb17e1fdc/episode.mp3",
  "signedUrl": "https://audio-uploaded-default-production.s3.us-west-1.amazonaws.com/..."
}
```

Video files are routed to **Google Cloud Storage** and return:
```json
{
  "uploadId": "9e1fdfce-4485-6bde-e582-3b7c84978d55",
  "url": "https://storage.googleapis.com/anchor_exclusive_media_upload_production/...",
  "headers": {}
}
```

Use `signedUrl` / `requestUuid` for audio; `url` / `uploadId` for video.

### 6-B. PUT the File to Storage

```
PUT {signedUrl}           # audio (S3)
PUT {url}                 # video (GCS)
Content-Type: {MIME_TYPE}
```

Save the `ETag` response header — strip the surrounding double quotes
before using it in the next step.

Practical notes (from production use, November 2026):

- **Send `Content-Length`.** The S3 signed URL does not accept chunked
  transfer encoding. Passing `bytes` to `requests.put(data=…)` sets it; a
  generator or an unsized file wrapper does not.
- **Use a split timeout.** With `requests`, a single `timeout=600` also
  applies to each socket write, so a stalled connection is only noticed
  after ten minutes. `timeout=(90, 300)` (connect/write, read) fails fast.
- **On failure, request a new signed URL (6-A) and PUT again** — up to a
  few attempts. Do not create another episode.
- For a single-part PUT the returned `ETag` is the **MD5 of the file**, so
  it doubles as an integrity check against your local copy.

### 6-C. Notify Upload Completion

```
POST /v3/upload/{requestUuid}/process_upload?isMumsCompatible=true   # audio
POST /v3/upload/{uploadId}/process_upload?isMumsCompatible=true      # video
```

**Request body (audio, S3)** — the form in production use since June 2026
(single-part, identified by `fileKey`):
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

`fileKey` and `uploadId` (= `requestUuid`) both come from the 6-A response.
No `parts` array is sent for a single-part S3 upload.

**Request body (video):**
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

| Parameter | Type | Description |
|-----------|------|-------------|
| `uploadType` | string | `"default"` for audio; `"video"` for video (**not** `"audio"`) |
| `isExtractedFromVideo` | boolean | `true` for mp4/mov; `false` for audio-only |
| `isMultipartUpload` | boolean | `false` with `fileKey` for the S3 audio path; `true` with `parts` for the GCS path |
| `fileKey` | string | S3 audio path only — `fileKey` from 6-A |
| `parts` | array | GCS path only — list of `{partNumber, etag}` from the storage PUT response |
| `uploadId` | string | For audio: use `requestUuid` from 6-A. For video: use `uploadId` from 6-A |
| `episodeId` | integer | The Anchor ID of the episode to attach the media to. It may be an **existing** episode — see [Replacing the audio of a published episode](#replacing-the-audio-of-a-published-episode) |

### 6-D. Poll for Media Validation

```
GET /v3/upload/media/{requestUuid}?includeMediaValidation=true&isMumsCompatible=true  # audio
GET /v3/upload/media/{uploadId}?includeMediaValidation=true&isMumsCompatible=true     # video
```

Two response shapes exist; handle both:

| Shape | Where the state is | Fields |
|-------|--------------------|--------|
| Older / GCS | top-level `status`: `"processing"` / `"completed"` / `"failed"` | `mediaType`, `durationInMilliseconds`, `validationStatus` |
| Newer / S3 audio | nested `request.state`: `"requested"` / `"processing"` / `"completed"` / `"failed"` | `data`, top-level `isAnchorFormatFileReady` (boolean) |

Treat the upload as finished when `status` is `"completed"`, **or**
`request.state` is `"completed"`, **or** `isAnchorFormatFileReady` is `true`.
Treat `"failed"` in either field as an error. In production the audio path
took about 40 seconds from the end of the PUT.

The newer shape may not carry a duration (it can read as 0 seconds right
after the upload). Take the duration from `totalDuration` in `/overview`
(1-B) instead.

!!! note "Audio polling may return 404 transiently"
    For audio (S3) uploads, the poll endpoint sometimes returns HTTP 404
    for 30–60 seconds after `process_upload` completes before the record
    becomes available. Retry with backoff up to ~300 seconds.

---

## Recovering from a Failed Upload

Episode creation is three independent calls (1-S → 6-A…6-D → 1-C), so a
failure in the middle leaves a **draft behind**. If it failed before the
media was processed, the draft is empty: no title, no media, no publish time
(`title: null` in `episodePage`). If it failed after 6-D but before 1-C, the
draft already has the media attached but still no title or publish time.

- **Do not start over** with another 1-S call — that creates a second
  episode. Reuse the draft's Anchor ID: continue from 6-A if it is empty, or
  go straight to 1-C if the media is already attached.
- Before reusing it, check it via `/overview`: `isPublished` false, no
  `publishOn` / `publishOnUnixTimestamp`, blank `title` — and
  `totalDuration` 0 if you are about to upload. If it has a title or a
  publish time, it is somebody's real episode — stop.
- In the browser, an unfinished draft can be reopened at
  `https://creators.spotify.com/pod/show/{SHOW_ID}/episode/{EPISODE_ID}/wizard`
  and resumes at the Details step.
- If you do not want the draft, delete it with 1-Z.

---

## Replacing the Audio of a Published Episode

The upload steps are generic: `process_upload` (6-C) attaches media to
whatever `episodeId` you give it. Running **only 6-A → 6-D against an
existing episode** swaps its audio and leaves everything else alone
(first done on a published production episode on 2026-10-11, repeated
since).

1. Resolve the Anchor ID (1-A) and record the current `/overview` values:
   `title`, `description`, `publishOn`, `isPublished`, `totalDuration`.
2. 6-A — get a signed URL for the new file.
3. 6-B — PUT the new file.
4. 6-C — `process_upload` with `episodeId` set to the existing Anchor ID.
   The payload is identical to a first-time upload.
5. 6-D — poll until processing completes (about 40 s in our runs).
6. **Do not call 1-S and do not call 1-C.** Skipping 1-S means no new
   episode appears; skipping 1-C means title, description and publish date
   are never touched (and `publishOn` of a published episode could not be
   changed there anyway).
7. Read `/overview` again: `title` / `description` / `publishOn` /
   `isPublished` must be unchanged and `totalDuration` must equal the new
   file's length.

Things to expect afterwards:

- `/overview` reflects the new duration immediately. The duration exposed
  through `spotifyconnector`'s `episodes()` (Spotify's public catalogue
  cache) lagged behind and still showed the old length right after the
  swap. Verify with `/overview`, not with the catalogue.
- The key is `totalDuration` in `/overview`; `durationInMilliseconds`
  exists only in the upload poll response.
- A YouTube channel fed by the show's RSS feed does **not** pick up replaced
  audio automatically (the already-ingested video keeps the old audio),
  whereas edits to the episode description did propagate to the YouTube
  video description within about 40 minutes in our test (2026-12-02).

### Checking which file is live

The RSS `<enclosure>` URL has the form

```
https://anchor.fm/s/{webStationId}/podcast/play/{ANCHOR_ID}/{URL-encoded CloudFront URL}
```

URL-decode the last segment to get the direct CloudFront URL. A `HEAD`
request on that direct URL returns an `ETag` equal to the **MD5 of the
uploaded file**, so you can tell whether the live audio is the file you have
locally without downloading it (48 of 48 episodes matched, 2026-12-02).
Prefer the direct URL for such checks — requests through the `/play/`
redirect may be counted as plays or downloads.
