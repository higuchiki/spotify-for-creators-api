# GraphQL API Reference

**Endpoint:** `POST https://creators-graph.spotify.com/v2/graph-pq`

The GraphQL API powers analytics, comments, polls, transcripts, chapters, and
most new Spotify for Creators features. It uses the same Bearer token as the
anchor.fm REST API.

!!! danger "Persisted queries are mandatory since October 2026"
    Between 2026-09-28 and 2026-10-01 the endpoint stopped accepting raw
    GraphQL query strings. It now only executes **documents registered by the
    official web app**, identified by `operationName` + `sha256Hash`.
    Ad-hoc queries, your own field selections, and schema introspection are
    all rejected. Everything on this page that was verified before that date
    with a raw query is kept as **schema reference** — to call it today you
    need a registered operation that selects the same fields.

---

## Request Format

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

- Do **not** send a `query` field. `"query": ""` together with the extension
  returned `400 Failed to parse payload` on 2026-11-09; on 2026-12-24 the
  same request was accepted. The behaviour is not stable, so leave the field
  out.
- The hash pins the **document**, not the variables. Any variable the
  registered document declares can be set freely — for example the
  `$metricType` of `getEpisodeTotalByMetric` or `getShowTopEpisodesByMetric`
  accepts any value of the metric enum.
- You cannot add or remove fields. If no registered document selects the
  field you want, that field is unreachable.

### What the server answers

| You send | Result |
|----------|--------|
| A raw `query` string, no extension | `{"errors":[{"message":"PersistedQueryIdMissing", …}]}` |
| The extension with a hash you computed yourself from your own query | `{"errors":[{"message":"Persisted query not found","extensions":{"classification":"PersistedQueryNotFound"}}]}` |
| The extension **plus** `"query": ""` | HTTP 400 `Failed to parse payload` on 2026-11-09; accepted (normal response) on 2026-12-24 |
| A registered `operationName` + its registered hash | Normal `{"data": …}` response |

Authentication is unaffected: a `PersistedQuery*` error is **not** an auth
error — the Bearer token was accepted.

!!! warning "A failed call looks like an empty result"
    These errors come back as an `errors` array, often with HTTP 200 and no
    `data` key. Code written as `resp.json().get("data", {})… or 0` silently
    turns "the call was rejected" into "the value is 0". Always check
    `errors` first and keep "fetch failed" distinct from "zero".

### Where the hashes come from

The registered documents — full query AST **and** hash — are shipped inside
the web app's JavaScript bundles, which are served **without login**:

| Area | Entry page (HTTP 200 for anonymous visitors) | Bundle that holds the documents | Operations (2026-12-09) |
|------|-----------------------------------------------|---------------------------------|-------------------------|
| Analytics | `https://creators.spotify.com/analytics/show` | `microfrontend-analytics-cdn.spotifycdn.com/analytics/_next/static/chunks/pages/_app-*.js` | 101 |
| Comments / polls | `https://creators.spotify.com/interactivity/show` | `microfrontend-interactivity-cdn.spotifycdn.com/interactivity/_next/static/chunks/<number>-*.js` (not `pages/_app` — scan every chunk) | 36 |
| Everything else (episode editor, settings, monetisation) | `https://creators.spotify.com/pod/dashboard/home` | `d1rx8vrt2hn1hc.cloudfront.net/builds/bundle-*.js` | 116 |

245 distinct operations in total (185 queries, 60 mutations; a few names
appear in more than one bundle). The complete list with variables is on the
[Operation Catalogue](operations.md) page.

Each document appears in the minified source in this shape:

```
{__meta__:{hash:"<sha256>"},kind:"Document",definitions:[{kind:"OperationDefinition",operation:"query",name:{kind:"Name",value:"getShowMetadata"}, …
```

A minimal extractor:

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

The repository ships a fuller version,
[`tools/s4c_pq.py`](https://github.com/higuchiki/spotify-for-creators-api/blob/main/tools/s4c_pq.py),
which covers all three bundles and can also print a registered document back
as readable GraphQL:

```bash
python tools/s4c_pq.py list                  # every operation with its variables
python tools/s4c_pq.py show getShowMetadata  # the registered document as GraphQL text
python tools/s4c_pq.py hashes > hashes.json  # {"operationName": "sha256", ...}
```

### Hashes rotate

A hash changes whenever Spotify changes that document, and the bundle file
names change with every web-app release (the analytics `_app` chunk was
`_app-d1051031f30691f4.js` on 2026-11-09 and `_app-28d3091f9f688d7b.js` on
2026-12-09). Do not hard-code hashes permanently. A robust client:

1. keeps a local `operationName → hash` map,
2. on `PersistedQueryNotFound`, re-extracts from the public bundles **once**
   and retries,
3. treats an operation that has disappeared from the bundles as removed.

### Calling a registered operation from Python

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

## Common Headers

```python
headers = {
    "Authorization": f"Bearer {bearer}",
    "Content-Type": "application/json",
    "Accept": "application/json",
}
```

---

## How to Read the Rest of This Page

Three kinds of material follow, with different levels of confidence today:

| Kind | Where | Status after the October 2026 change |
|------|-------|---------------------------------------|
| **Operation names** captured from browser traffic or bundles | [Operations Reference](#operations-reference) | Callable if the name is still in the [Operation Catalogue](operations.md). Names marked † are no longer registered |
| **Nested ad-hoc queries** (`query { showByShowUri { analytics(…) } }`) verified live in June–July 2026 | [Analytics Queries](#analytics-queries-verified), `SHOW_SEGMENTED_AUDIENCE` and similar sections | **Cannot be sent as written any more.** They still describe the schema that the registered documents are built from |
| **Signatures** such as `mutation pinComment($commentUri: CommentUri!)` | Comment and poll sections | The operation name and variable definitions of the registered document (selection set omitted). Send them as persisted queries with the variables shown |

For the authoritative, current text of any operation run
`python tools/s4c_pq.py show <operationName>`.

---

## Operations Reference

The tables below are a curated, annotated subset. † = captured in May–June
2026 but **not present in any public bundle on 2026-12-09** (renamed, merged
into another operation, or removed). The exhaustive, generated list is the
[Operation Catalogue](operations.md).

### Show-Level Queries

Called when the show analytics page loads.

| Operation | Type | Description |
|-----------|------|-------------|
| `getShowData` | query | Show basic info |
| `getShowTopEpisodes` | query | Top episode rankings |
| `getShowTopClips` | query | Top clip rankings |
| `getShowAudienceAllPlatformsStats` † | query | All-platforms listening stats |
| `getShowAudienceAllPlatformsGeoStats` † | query | Geographic listening stats |
| `getShowAudienceDemographicsStats` † | query | Audience demographics |
| `getShowAudienceDiscoveryStats` † | query | Discovery source stats |
| `getShowImpressionsSourcesStats` | query | Impressions by source |
| `getShowImpressionsTrendStats` | query | Impressions trend over time |
| `getShowSmartlinksStats` | query | Smart link stats |
| `getShowChaptersOptIn` | query | Chapter feature opt-in state |
| `getShowPreviewsOptIn` | query | Preview feature opt-in state |
| `getShowTranscriptsOptIn` | query | Transcript feature opt-in state |

### Analytics — Show Overview Tab

| Operation | Type | Description |
|-----------|------|-------------|
| `getShowOnSpotifyStats` † | query | Spotify stats for the show (fires on date range change) |
| `getShowOnSpotifyStatsNRT` † | query | Near real-time Spotify stats |
| `getShowOverviewStatsNRT` | query | Near real-time overall show stats |
| `getPublishedEpisodeCount` | query | Count of published episodes |
| `getShowMetadata` | query | Show metadata + all-time plays total (added Jun 2026) |
| `getShowAllPlatformsStats` | query | All-platforms streams+downloads average (added Jun 2026) |
| `getShowAllPlatformsStatsNRT` | query | All-time streams+downloads total (added Jun 2026) |
| `getShowStreams` | query | Daily Spotify streams time series (added Jun 2026) |
| `getShowStreamsNRT` | query | Spotify streams total for period (added Jun 2026) |
| `getShowStreamsAndDownloadsDaily` | query | All-platforms streams+downloads daily/weekly/monthly (added Jun 2026) |
| `getPerformanceStats` | query | Daily plays + audience + follower time series (added Jun 2026) |
| `getPerformanceStatsNRT` | query | Total plays + audience + follower counts with period comparison (added Jun 2026) |
| `getShowTopEpisodesByImpressions` | query | Top episodes ranked by impressions with source breakdown (added Jun 2026) |
| `getShowTopEpisodesByMetric` | query | Top episodes for any EpisodeAnalyticsMetricType (added Jun 2026) |
| `getShowEpisodesByMetric` | query | Paginated episode list with per-episode metric (added Jun 2026) |
| `hasVideoEpisodes` | query | Whether the show has video episodes (added Jun 2026) |
| `getPermissionsForShow` | query | Creator permissions for the show (added Jun 2026) |

### Analytics — Engagement Tab (New: Jun 2026)

| Operation | Type | Description |
|-----------|------|-------------|
| `getEngagementStats` | query | Consumption time, avg consumption time, comments, follower growth (daily time series) |
| `getEngagementStatsNRT` | query | Consumption time + avg consumption time totals with period comparison |
| `getEpisodeCompletionRates` | query | Per-episode completion rate for the 10 latest episodes (7-day window) |
| `getShowRetention` | query | Week-over-week retention rate as a weekly time series |
| `getEpisodeTimeSeriesByMetric` | query | Single-episode time series for any EpisodeAnalyticsMetricType |

### Analytics — Audience Tab

| Operation | Type | Description |
|-----------|------|-------------|
| `getShowAudienceDemographicsStats` † | query | Age / gender breakdown |
| `getShowAudienceAllPlatformsGeoStats` † | query | Geographic breakdown across platforms |
| `getShowAudienceAllPlatformsStats` † | query | Cross-platform stats |
| `getShowSegmentedAudienceTotal` | query | New vs returning listener totals (May 2026) |
| `getShowSegmentedAudience` | query | Totals **and** daily time series in one document (replaces the `…TimeSeries` operation) |
| `getShowPlaysByAge` / `getShowPlaysByGender` / `getShowPlaysByGeo` | query | Demographic and geographic breakdowns (successors of the † demographics / geo operations) |
| `getShowPlaysAndDownloadsByGeo` / `getShowPlaysAndDownloadsPlatformsStats` | query | All-platforms geography and app/device breakdown |
| `getShowSegmentedAudienceTimeSeries` † | query | New vs returning listener daily time series (May 2026) |
| `getAudienceGrowthTimeSeries` † | query | Core fan / developing / new audience daily time series (Jun 2026) |
| `getAudienceGrowthMetricSummary` † | query | Core fan metric summary with period comparison (Jun 2026) |
| `getAudienceGrowthInsights` † | query | Core fan insights: retention and consumption vs total audience (Jun 2026) |

### Analytics — Discovery Tab (New: Jun 2026)

| Operation | Type | Description |
|-----------|------|-------------|
| `getShowDiscoveryFunnelStats` | query | Impressions → Plays → Avg Completion funnel with conversion rates (May 2026) |

### Analytics — Benchmark (New: Jun 2026)

| Operation | Type | Description |
|-----------|------|-------------|
| `getBenchmarkTotal` | query | Show vs benchmark percentiles (total, any BenchmarkMetricType) |
| `getBenchmarkTimeSeries` | query | Show vs benchmark percentiles over time |

### Analytics — AI Insights (New: Jun 2026)

| Operation | Type | Description |
|-----------|------|-------------|
| `generateAnalyticsInsight` | mutation | Trigger AI insight generation |
| `getAnalyticsInsight` | query | Fetch a generated AI insight by ID |
| `submitAnalyticsInsightFeedback` | mutation | Submit thumbs-up/down feedback on an insight |

### Episode-Level Queries

Called from the episode detail and analytics pages.

| Operation | Type | Description |
|-----------|------|-------------|
| `getEpisodeThumbnail` | query | Episode thumbnail URL |
| `getEpisodeChapters` | query | Chapter data |
| `getEpisodeChaptersOptIn` | query | Chapter feature opt-in state |
| `getEpisodePreviews` | query | Preview clip data |
| `getEpisodeTranscript` | query | Transcript text |
| `getEpisodeTranscriptAvailability` | query | Whether a transcript is available |
| `getEpisodeTranscriptsOptIn` | query | Transcript feature opt-in state |
| `getGuestsByEpisodeUri` | query | Guest information |
| `getTopicsByEpisodeUri` | query | Topic tags |
| `getCrossContentLinksByEpisodeUri` | query | Cross-content links |
| `getPollForEpisode` | query | Poll data |
| `getCommentsForEpisode` | query | Episode comments |
| `getCommentsOnForEpisode` | query | Whether comments are enabled |
| `getBlockedUsersForShow` | query | List of blocked users |
| `getEpisodePlaysTotal` | query | Total play count for an episode |
| `getFeatureEligibility` | query | Feature eligibility check (from episode detail page) |

### Episode List Page

| Operation | Type | Description |
|-----------|------|-------------|
| `WebGetIndexedEpisodeList` | query | Indexed episode list |
| `getEpisodesForShow` | query | Episode list for a show (used on the poll page) |

**`getEpisodesForShow` variables example:**
```json
{
  "showUri": "spotify:show:YOUR_SHOW_ID",
  "pageSize": 15,
  "pageToken": ""
}
```

### Episode Create / Settings Page

| Operation | Type | Description |
|-----------|------|-------------|
| `getChaptersEligibility` | query | Whether chapters can be used |
| `createEpisodeSmartlink` | mutation | Create an episode smart link |
| `getEverboardingModal` | query | Everboarding modal state |
| `getLatestCommentsForShow` | query | Latest comments for the show (dashboard home widget). Variables: `showUri`, `primaryFilters`, `typeFilters`, `showCommentsPageSize` |
| `getShowsForUser` / `WebGetUserShows` | query | Every show the signed-in user can manage — see [below](#getshowsforuser-list-all-shows-for-the-authenticated-user) |
| `updateEpisodeChapters`, `updateEpisodeChaptersOptIn`, `updateShowChaptersOptIn` | mutation | Chapter editing and opt-in (names from the bundle; not exercised) |
| `updateEpisodeTranscriptKnownKeywords`, `updateEpisodeTranscriptsOptIn`, `updateShowTranscriptsOptIn` | mutation | Transcript keyword list and opt-in (names from the bundle; not exercised) |
| `updateCommentsOnForEpisode` | mutation | Per-episode comments on/off (name from the bundle; not exercised) |
| `createBlockedWords` / `deleteBlockedWord` | mutation | Blocked-word list for comment moderation (names from the bundle; not exercised) |

### Comment Page Queries

| Operation | Type | Description |
|-----------|------|-------------|
| `getCommentsAcrossEpisodes` | query | All comments across all episodes — see [Get Comments for a Show](#get-comments-for-a-show-cross-episode) |
| `getEpisodesWithSearch` | query | Episode search (used for comment filters) |
| `getEpisodesWithInfiniteScroll` | query | Paged episode list for the comments page |
| `getCommentSummariesByShow` / `getCommentsSummaryForEpisode` | query | AI comment summaries |
| `GetCommentOrReply` | query | A single comment or reply by URI |
| `getReactionsListForComment` | query | Reactions on a comment |
| `getTranslatedComment` | query | Machine translation of a comment |
| `createTopLevelComment` | mutation | Post a top-level comment as the show (`episodeUri`, `commentStr`) |
| `commentReactByCommentUri` / `unreactToComment` | mutation | React to a comment as the show |
| `markAllEpisodesAsRead` / `markEpisodeAsRead` / `markShowCommentsAsRead` / `markCommentSummariesAsSeen` | mutation | Unread-state housekeeping |
| `unblockUserForShow` | mutation | Reverse of `blockUserForShow` (`showUri`, `username`) |

---

## Analytics Queries (Verified)

> Verified 2026-06-11 by schema introspection and live queries against a
> production show. **Historical:** the raw queries in this section stopped
> working when persisted queries became mandatory (October 2026). The schema
> they describe is unchanged as far as the registered documents show.

### Architecture: analytics are nested fields, not top-level operations

Operation names such as `getPerformanceStats` are **names of registered
documents**, not top-level Query fields. Inside every one of those documents
the data is reached through the same nested structure:

- Show level: `showByShowUri` → `Show.analytics(getShowAnalyticsRequest: …)`
- Episode level (older documents): `episodeByUri` → `Episode.analytics(getEpisodePlayCountRequest: …)`
- Episode level (current analytics documents): `coreEpisode(coreEpisodeRequest: …)` → `analyticsBatch(batchGetEpisodeAnalyticsItem: …)`

!!! warning "Introspection and ad-hoc queries no longer work"
    In June 2026 `/v2/graph-pq` accepted full query strings and standard
    introspection. Both are rejected now (`PersistedQueryIdMissing`). To get
    a metric, find a registered operation whose document requests it — the
    `…ByMetric` operations take the metric as a variable and are the most
    flexible:

    | Operation | Variables |
    |-----------|-----------|
    | `getEpisodeTotalByMetric` | `episodeUri`, `metricType`, `window` |
    | `getEpisodeTimeSeriesByMetric` | `episodeUri`, `metricType`, `window`, `aggregationType`, `customDateRange` |
    | `getShowTopEpisodesByMetric` | `showUri`, `metricType`, `dateRangeWindow`, `customDateRange` |
    | `getShowEpisodesByMetric` | paged episode list with one metric per episode |

### Show-Level Analytics

Shape of the nested request (schema reference — not sendable as a raw query):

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

`showUri` is a `ShowUri` scalar — pass the string `"spotify:show:YOUR_SHOW_ID"`.

#### `ShowAnalyticsMetricType` (selected values)

| Enum value | What it actually measures |
|-----------|---------------------------|
| `SHOW_PLAYS` | **Spotify-only** plays (matches the Spotify-only starts total from the podcasters API) |
| `SHOW_STREAMS` | **Spotify-only** streams (60s+ plays) |
| `SHOW_STREAMS_AND_DOWNLOADS` | **All platforms** streams + downloads — matches the dashboard "All platforms" figure |
| `SHOW_PLAYS_AND_OFF_PLATFORM_DOWNLOADS` | **All platforms** plays + downloads — the dashboard headline figure since June 2026. Current name of `SHOW_PLAYS_AND_DOWNLOADS` |
| `SHOW_PLAYS_AND_OFF_PLATFORM_DOWNLOADS_AUDIENCE` | All-platforms audience for the above |
| `SHOW_PLAYS_AUDIENCE` | Spotify-only audience |
| `SHOW_OFF_PLATFORM_DOWNLOADS_AUDIENCE` | Off-platform download audience |
| `SHOW_PLAYS_AND_DOWNLOADS` | Old name of `SHOW_PLAYS_AND_OFF_PLATFORM_DOWNLOADS`; not used by any registered document any more |
| `SHOW_ALL_PLATFORMS_LISTENERS` | All-platforms unique listeners — **removed from the enum** (confirmed 2026-11-09); use `SHOW_PLAYS_AND_OFF_PLATFORM_DOWNLOADS_AUDIENCE` |
| `SHOW_DOWNLOAD_LISTENERS` | Download listeners |
| `SHOW_OFF_PLATFORM_DOWNLOADS` | Off-platform downloads (RSS apps etc.) |
| `SHOW_LISTENERS` | Unique listeners (Spotify-scoped) |
| `SHOW_FOLLOWERS` | Follower count |
| `AUDIENCE_SIZE` | Audience size (returns `AudienceValue`) |

!!! warning "Metric names are misleading"
    Despite the generic name, `SHOW_PLAYS` matched the **Spotify-only**
    starts total from the podcasters API in our tests — it is *not* an
    all-platforms number. The true all-platforms figures are the
    `*_AND_DOWNLOADS` metrics. For our test show, the all-platforms total
    (`SHOW_STREAMS_AND_DOWNLOADS`) was roughly **1.6×** the Spotify-only
    total.

!!! info "Plays redefined on 2026-06-11 (30s / AMP standard)"
    The tests above were run on 2026-06-11, the day of Spotify's platform
    change; it is not recorded whether they ran before or after the change
    took effect. The change redefined a play as **30+ seconds listened** (AMP industry standard) and
    switched the dashboard headline metric to **Plays + Downloads**
    (Streams + Downloads is now "reference only"). Numerical relationships
    described above (e.g. `SHOW_PLAYS` ≒ starts total) may no longer hold
    under the new definition — see the [Changelog](changelog.md).

!!! info "Metric renames found in November 2026"
    Fetching the same episode under both names returned identical values
    (2026-11-09):

    | Old name | Current name |
    |----------|--------------|
    | `SHOW_PLAYS_AND_DOWNLOADS` | `SHOW_PLAYS_AND_OFF_PLATFORM_DOWNLOADS` |
    | `EPISODE_PLAYS_AND_DOWNLOADS` | `EPISODE_PLAYS_AND_OFF_PLATFORM_DOWNLOADS` |
    | `EPISODE_ALL_PLATFORMS_LISTENERS` | `EPISODE_PLAYS_AND_OFF_PLATFORM_DOWNLOADS_AUDIENCE` |

    Other observations from the same date:

    - Daily all-platforms plays + downloads = daily `SHOW_PLAYS` + daily
      `SHOW_OFF_PLATFORM_DOWNLOADS` (both returned by `getPerformanceStats`).
      The 30-day sum matched the 30-day total from `getPerformanceStatsNRT`.
    - `SHOW_IMPRESSIONS_FUNNEL` (Reached / Interested / Consumed) is **not
      requested by any registered document**, so it can no longer be fetched.
      `getShowDiscoveryFunnelStats` is the replacement and now returns
      impression and play **counts** as well as the completion rate.
    - Metrics that only appear in the tables on this page and in no
      registered document (for example `SHOW_LISTENERS`,
      `SHOW_DOWNLOAD_LISTENERS`, `AUDIENCE_SIZE`,
      `SHOW_WINDOWED_AVERAGE_COMPLETION_RATE`) can only be reached through an
      operation that takes the metric as a variable — and only if the enum
      still contains them, which has not been re-checked.

!!! tip "One call replaces a per-episode loop"
    The sum of `EPISODE_STREAMS_AND_DOWNLOADS` across all episodes equals
    `SHOW_STREAMS_AND_DOWNLOADS` (matched within <0.01% in our tests). If
    you need the show-level all-platforms total, one show-level call is
    enough — no need to loop over episodes.

#### `AggregationType`

| Value | Description |
|-------|-------------|
| `AGGREGATION_TYPE_TOTAL` | Total over the window |
| `AGGREGATION_TYPE_DAILY` | Daily time series |
| `AGGREGATION_TYPE_WEEKLY` | Weekly time series |
| `AGGREGATION_TYPE_MONTHLY` | Monthly time series |

#### `AnalyticsWindow`

| Value | Description |
|-------|-------------|
| `WINDOW_ALL_TIME` | All time |
| `WINDOW_LAST_SEVEN_DAYS` | Last 7 days |
| `WINDOW_LAST_THIRTY_DAYS` | Last 30 days |
| `WINDOW_LAST_NINETY_DAYS` | Last 90 days |
| `WINDOW_YEAR_TO_DATE` | Year to date |
| `WINDOW_CUSTOM` | Custom range (pass `customDateRange: { startDate, endDate }`) |

### Episode-Level Analytics

Shape of the nested request (schema reference — not sendable as a raw query):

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

`episodeUri` is an `EpisodeUri` scalar — pass `"spotify:episode:YOUR_EPISODE_ID"`.

#### `EpisodeAnalyticsMetricType` (selected values)

| Enum value | What it actually measures |
|-----------|---------------------------|
| `EPISODE_PLAYS` | Plays (Spotify-scoped in our tests) |
| `EPISODE_STREAMS` | Streams, 60s+ (Spotify-only) |
| `EPISODE_LISTENERS` | Unique listeners |
| `EPISODE_ALL_PLATFORMS_LISTENERS` | All-platforms unique listeners — old name of `EPISODE_PLAYS_AND_OFF_PLATFORM_DOWNLOADS_AUDIENCE` |
| `EPISODE_STREAMS_AND_DOWNLOADS` | **All platforms** streams + downloads |
| `EPISODE_PLAYS_AND_DOWNLOADS` | All platforms plays + downloads — old name of `EPISODE_PLAYS_AND_OFF_PLATFORM_DOWNLOADS` |
| `EPISODE_PLAYS_AND_OFF_PLATFORM_DOWNLOADS` | **All platforms** plays + downloads (current name) |
| `EPISODE_PLAYS_AND_OFF_PLATFORM_DOWNLOADS_AUDIENCE` | All-platforms audience (current name) |
| `EPISODE_PLAYS_AUDIENCE` | Spotify-only audience |
| `EPISODE_PLAYS_BY_AGE` / `EPISODE_PLAYS_BY_GENDER` | Demographic breakdowns |
| `EPISODE_COMMENTS` | Comment count |
| `EPISODE_OFF_PLATFORM_DOWNLOADS` | Off-platform downloads |
| `EPISODE_DOWNLOAD_LISTENERS` | Download listeners |
| `EPISODE_PERFORMANCE` | Audience retention |

For a recent episode of our test show, `EPISODE_STREAMS_AND_DOWNLOADS` was
roughly **2.5×** the Spotify-only starts — RSS-distributed platforms (Apple
Podcasts etc.) can account for the majority of early plays.

---

## Comment Queries

Most comment operations live in the **interactivity** bundle; the show- and
episode-level settings (`updateIsCommentsEnabledForShowByShowUri`,
`updateModerationPolicy`, `getCommentsOnForEpisode`,
`updateCommentsOnForEpisode`) and `getLatestCommentsForShow` are in the
**dashboard** bundle (see
[Where the hashes come from](#where-the-hashes-come-from)). The GraphQL
snippets in the comment and poll sections show only the **signature** of the
registered document — operation name and variable definitions, as of
2026-12-09. Send the operation name with those variables as a persisted
query.

### Get Comments for an Episode

```graphql
# Signature of the registered document. Full text: python tools/s4c_pq.py show getCommentsForEpisode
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

**`primaryFilters` values:**

| Value | Meaning |
|-------|---------|
| `LIST_COMMENT_PRIMARY_FILTER_PUBLISHED` | Published comments |
| `LIST_COMMENT_PRIMARY_FILTER_NEEDS_REVIEW` | Pending review comments |

**`commentTypesFilters` values:**

| Value | Meaning |
|-------|---------|
| `LIST_COMMENT_TYPE_FILTER_ROOT` | Root (top-level) comments |
| `LIST_COMMENT_TYPE_FILTER_REPLY` | Reply comments |

Registered variable types (2026-12-09): `$episodeUri: EpisodeUri!`,
`$primaryFilters: [ListCommentPrimaryFilter!]!`,
`$commentTypesFilters: [ListCommentTypeFilter!]!`,
`$secondaryFilters: [ListCommentSecondaryFilter!]!`,
`$repliesFilter: [ListCommentPrimaryFilter!]!`, `$pageSize: Int!`,
`$pageToken: String` (optional — pass the previous response's
`nextPageToken` to page).

**Variables example (fetch all comments):**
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

### Get Comments for a Show (Cross-episode)

*Schema verified 2026-06-23, corrected 2026-07-27; persisted-query route
added 2026-11-09.*

Two registered operations read `Show.showComments`:

| Operation | Bundle | Variables | Use |
|-----------|--------|-----------|-----|
| `getCommentsAcrossEpisodes` | interactivity | `showUri`, `primaryFilters`, `commentTypeFilters`, `secondaryFilters`, `repliesFilter`, `pageSize`, `pageToken` | Full comments page — pageable, returns author metadata, moderation flags and reply counts |
| `getLatestCommentsForShow` | dashboard | `showUri`, `primaryFilters`, `typeFilters`, `showCommentsPageSize` | Home-page widget — latest few comments plus an unread flag |

Note the spelling: `commentTypeFilters` here, but `commentTypesFilters` (with
an **s**) in `getCommentsForEpisode`.

**`getCommentsAcrossEpisodes` variables example:**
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

The response is `data.showByShowUri.showComments` with `nextPageToken` and a
`decoratedCommentOrReply[]` list. Each item carries `commentUri`,
`episodeUri`, `isBlocked`, `isShowMember` and the comment body under
`oneOfCommentOrReply`.

!!! note "Episode publish dates are not in this response"
    The `episode` object returned here has no publish date. Look dates up
    with `getEpisodesForShow` (`showUri`, `pageSize`, `pageToken` →
    `items[].publishedOn.seconds`) and join on the episode URI.

The underlying schema, as verified with a raw query in July 2026 (schema
reference — not sendable as written any more):

> The schema correction of 2026-07-27 still applies: `showComments` takes a
> `listShowCommentsRequest` input object and returns `decoratedCommentOrReply`
> items — not the simplified `primaryFilters:` / `comments{…}` shape shown in
> an earlier revision.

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

> **Warning:** In June 2026, including
> `LIST_COMMENT_PRIMARY_FILTER_NEEDS_REVIEW` in `primaryFilters` caused a
> `DataFetchingException` on `showComments`. Use
> `LIST_COMMENT_PRIMARY_FILTER_PUBLISHED` only unless you have re-tested it
> through `getCommentsAcrossEpisodes`. (Contrast with
> `getCommentsForEpisode`, which accepts both values safely.)

This query fetches comments across **all episodes of the show** in a single
request — useful for building a comment digest before each recording session.

#### Comment author metadata — discovered 2026-07-27

`DecoratedComment.oneOfAuthorDisplayMetadata` is a **union** with two possible
types:

| Type | Meaning | Fields |
|------|---------|--------|
| `UserAuthorDisplayMetadata` | A listener's comment | `username`, `userFullName`, `userCoverImageUrl` |
| `ShowAuthorDisplayMetadata` | A comment posted by the show (creator) | `showUri`, `showFullName`, `showCoverImageUrl` |

`userFullName` is the display name shown in the Spotify app; `username` is an
opaque id string. There is also a separate `authorMetadata.oneOfAuthorMetadata`
union (`UserIdString` \| `ParentEntityUriString`) carrying raw ids.

#### Full `DecoratedComment` field list (introspected 2026-07-27)

`commentUri`, `parentEntityUri`, `entityUri`, `authorMetadata`, `createDate`
(Long), `commentStr`, `language`, `initialModerationState`, `approvalDate`
(Long), `numberOfReplies` (Int), `hasParentEntityReacted`,
`hasParentEntityReplied`, `isAnySensitivityPolicyInitiallyViolated`,
`hasParentEntityPinned`, `containsBlockedWords`, `surfaceType`,
`oneOfAuthorDisplayMetadata`.

`hasParentEntityReplied` / `hasParentEntityPinned` are handy for building an
"unanswered comments" digest without fetching reply threads.

---

### Get Comment Replies

```graphql
# Signature of the registered document. Full text: python tools/s4c_pq.py show GetCommentReplies
query GetCommentReplies(
  $episodeUri: EpisodeUri!,
  $parentCommentUri: String!,
  $primaryFilters: [ListCommentPrimaryFilter!]!,
  $pageToken: String,
  $pageSize: Int
)
```

`$pageSize: Int` and `$pageToken: String` are optional in the registered
document.

**Variables example:**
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

### Get Pinned Comment

```graphql
# Signature of the registered document. Full text: python tools/s4c_pq.py show getPinnedCommentForEpisode
query getPinnedCommentForEpisode(
  $episodeUri: EpisodeUri!,
  $primaryFilters: [ListCommentPrimaryFilter!]!,
  $commentTypesFilters: [ListCommentTypeFilter!]!,
  $pageSize: Int!,
  $pageToken: String
)
```

**Variables example:**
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

## Comment Settings Mutations

These two operations are in the **dashboard** bundle, not the interactivity
one.

### Enable / Disable Comments

```graphql
# Signature of the registered document. Full text: python tools/s4c_pq.py show updateIsCommentsEnabledForShowByShowUri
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

### Set Moderation Policy

```graphql
# Signature of the registered document. Full text: python tools/s4c_pq.py show updateModerationPolicy
mutation updateModerationPolicy(
  $showUri: ShowUri!,
  $moderationSignal: ModerationSignal!,
  $moderationPolicy: ModerationPolicy!
)
```

| `moderationSignal` | Always use `"SENSITIVITY_OVERALL"` |
|--------------------|-------------------------------------|

**`moderationPolicy` values:**

| Value | UI label | Meaning |
|-------|----------|---------|
| `NO_FILTERING` | Low | No comments are held for review |
| `SOME_FILTERING` | Standard | Potentially inappropriate comments are held |
| `MAXIMUM_FILTERING` | High | All comments are held for review |

---

## Comment Management Mutations

All comment management mutations were confirmed from live browser traffic
captured on **2026-05-26** using a test show. Every mutation in this section
(approve, delete, reply, mark as read, pin, unpin, block, thread last-seen)
is still registered in the interactivity bundle on 2026-12-09; the two
settings mutations in the previous section are in the dashboard bundle. None
has been re-executed since persisted queries became mandatory.

### Approve a Comment

```graphql
# Signature of the registered document. Full text: python tools/s4c_pq.py show publishCommentByCommentUri
mutation publishCommentByCommentUri(
  $commentUri: CommentUri!
)
```

```json
{ "commentUri": "spotify:comment:7cXkaBSy1gocZ0hAtS9WsJ" }
```

!!! note
    Approving a comment also triggers `markCommentAsRead` automatically
    (two requests are sent in sequence).

### Delete a Comment

```graphql
# Signature of the registered document. Full text: python tools/s4c_pq.py show deleteCommentByCommentUri
mutation deleteCommentByCommentUri(
  $commentUri: CommentUri!,
  $filter: DeleteCommentFilter!
)
```

**`filter` values:**

| Value | Use |
|-------|-----|
| `DELETE_COMMENT_FILTER_PUBLISHED` | Delete a published comment |
| `DELETE_COMMENT_FILTER_NEEDS_REVIEW` | Delete a pending-review comment (inferred, not confirmed) |

```json
{
  "commentUri": "spotify:comment:7cXkaBSy1gocZ0hAtS9WsJ",
  "filter": "DELETE_COMMENT_FILTER_PUBLISHED"
}
```

### Reply to a Comment (as Creator)

```graphql
# Signature of the registered document. Full text: python tools/s4c_pq.py show createCommentReplyByCommentUri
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
    Replies are sent from the thread view (`?thread={COMMENT_ID}` URL
    parameter). After a reply, `GetCommentReplies` fires automatically to
    refresh the thread.

### Mark a Comment as Read

```graphql
# Signature of the registered document. Full text: python tools/s4c_pq.py show markCommentAsRead
mutation markCommentAsRead(
  $commentUri: CommentUri!
)
```

```json
{ "commentUri": "spotify:comment:7cXkaBSy1gocZ0hAtS9WsJ" }
```

Fires automatically alongside approve, reply, and delete operations.
You can also call it independently.

### Pin a Comment

```graphql
# Signature of the registered document. Full text: python tools/s4c_pq.py show pinComment
mutation pinComment(
  $commentUri: CommentUri!
)
```

```json
{ "commentUri": "spotify:comment:0tHI8bJTfued8QR8E2Rv6B" }
```

!!! note
    - Only applicable to **published** comments
    - Only one comment can be pinned per episode (UI constraint; not verified at the API level)
    - After pinning, `getPinnedCommentForEpisode` fires to refresh the UI

### Unpin a Comment

```graphql
# Signature of the registered document. Full text: python tools/s4c_pq.py show unPinComment
mutation unPinComment(
  $commentUri: CommentUri!
)
```

```json
{ "commentUri": "spotify:comment:0tHI8bJTfued8QR8E2Rv6B" }
```

### Block a User

```graphql
# Signature of the registered document. Full text: python tools/s4c_pq.py show blockUserForShow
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
    - `username` is the Spotify internal user ID (format: `21xxxxx`). Obtain
      it from `oneOfAuthorDisplayMetadata.username` (on
      `UserAuthorDisplayMetadata`) of a comment or reply in the
      `getCommentsForEpisode` response.
    - Blocking applies to the **entire show** (all episodes).
    - The UI presents an option to simultaneously delete the comment.
      If selected, `deleteCommentByCommentUri` fires in the same request batch.
    - `unblockUserForShow` exists with the same variables (`showUri`,
      `username`) — confirmed in the interactivity and dashboard bundles on
      2026-12-09; not executed.

### Update Thread Creator Last Seen

```graphql
# Signature of the registered document. Full text: python tools/s4c_pq.py show updateThreadCreatorLastSeen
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

Fires automatically when a creator opens a reply thread. Records the
timestamp of the creator's last view to manage unread badges.

---

## Comment URI Format

All comment operations identify comments by their URI:

```
spotify:comment:{COMMENT_ID}
```

Example: `spotify:comment:7cXkaBSy1gocZ0hAtS9WsJ`

You can retrieve comment IDs from the `getCommentsForEpisode` query response.

---

## Comment Operations Summary

| Operation | Who | Automatable via API |
|-----------|-----|---------------------|
| Post comment (listener) | Listener | No (no creator-side post UI) |
| Post comment (creator) | Creator | Yes — `createTopLevelComment` (`episodeUri`, `commentStr`; name from the bundle, not executed) |
| Fetch comments (one episode) | Creator | Yes — `getCommentsForEpisode` |
| Fetch comments (whole show) | Creator | Yes — `getCommentsAcrossEpisodes` |
| Approve comment | Creator | Yes — `publishCommentByCommentUri` |
| Delete comment | Creator | Yes — `deleteCommentByCommentUri` |
| Reply (creator) | Creator | Yes — `createCommentReplyByCommentUri` |
| Enable / disable comments | Creator | Yes — `updateIsCommentsEnabledForShowByShowUri` |
| Set moderation level | Creator | Yes — `updateModerationPolicy` |
| Pin comment | Creator | Yes — `pinComment` |
| Unpin comment | Creator | Yes — `unPinComment` |
| Block user | Creator | Yes — `blockUserForShow` |
| Unblock user | Creator | Yes — `unblockUserForShow` (not executed) |
| React to a comment | Creator | Yes — `commentReactByCommentUri` / `unreactToComment` (not executed) |
| Un-approve (revert to review) | Creator | **Not available — no UI or API for this** |

---

## Poll Mutations

### Create or Update a Poll (Upsert)

```graphql
# Signature of the registered document. Full text: python tools/s4c_pq.py show createPollForEpisode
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
    Creating and updating a poll use the **same mutation** (upsert behaviour).
    There is no separate `updatePollForEpisode` mutation.

**Variables example:**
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

| Parameter | Constraints |
|-----------|-------------|
| `question` | Max 140 characters |
| `options` | Min 2, max 7. Each `description` max 50 characters |
| `type` | `"SINGLE_CHOICE"` or `"MULTIPLE_CHOICE"` |
| `openingDate` / `closingDate` | Unix timestamp in seconds (declared as `Long!` in the registered document) |

Registered variable types (2026-12-09): `$episodeUri: EpisodeUri!`,
`$question: String!`, `$openingDate: Long!`, `$closingDate: Long!`,
`$type: PollType!`, `$options: [NewPollOptionInput!]!`.

### Delete a Poll

```graphql
# Signature of the registered document. Full text: python tools/s4c_pq.py show deletePollForEpisode
mutation deletePollForEpisode(
  $episodeUri: EpisodeUri!
)
```

```json
{ "episodeUri": "spotify:episode:1xouj0WrH2klavXKzDWZbq" }
```

!!! warning
    Deleting a poll also deletes all votes already cast.

---

## May 2026 Metrics (Raw-Query Era)

The three metric sections below were verified with raw nested queries in
June 2026. The queries are schema reference now; the registered operations
that return the same data are `getShowSegmentedAudience` /
`getShowSegmentedAudienceTotal` and `getShowDiscoveryFunnelStats`.

### `SHOW_SEGMENTED_AUDIENCE` — Audience Segmentation (New: May 2026)

> Verified 2026-06-12. Added in the May 2026 dashboard refresh (believed to be
> tied to the Investor Day announcement).

Corresponds to the "Audience Segment" view in the S4C dashboard. Returns
the split between new and returning listeners.

#### Total (aggregate) query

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

**Response type:** `SegmentedAudienceValue`

| Field | Type | Description |
|-------|------|-------------|
| `totalAudience` | `Long` | Unique listeners for the period (Spotify-scoped) |
| `newAudience` | `Long` | Listeners who heard the show for the first time in this period |
| `returningAudience` | `Long` | Listeners who already knew the show before this period |

#### Daily time-series query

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

**Note:** When `aggregationType` is `AGGREGATION_TYPE_DAILY`, the return type is
`TimeSeriesValue` where each `points[].value` resolves to `SegmentedAudienceValue`
— an inline fragment is required as shown above.

#### Metric semantics — verified asymmetry (important)

`newAudience` and `returningAudience` have fundamentally different counting
semantics:

| Metric | Counting method | Sum of daily values vs. period total |
|--------|----------------|--------------------------------------|
| `newAudience` | Period-unique — a listener is counted **once** no matter how many days they appear | Daily sum **equals** the period total |
| `returningAudience` | Daily count — a returning listener is counted **every day** they listen | Daily sum is **much larger** than the period total (e.g. ~9× in a 90-day window) |
| `totalAudience` | Period-unique listeners | Daily sum is **larger** than the period total (because a single listener can appear on multiple days) |

**Verification method (confirmed 2026-06-12):** `newAudience + returningAudience == totalAudience`
holds exactly for every single day in a 90-day series, confirming the internal
consistency of the data.

!!! warning "Do not sum daily `returningAudience` to get a period total"
    The daily `returningAudience` value counts each returning listener once per
    day they listen. Summing it over 90 days produces a cumulative listen-day
    count, not a unique-listener count. Use `AGGREGATION_TYPE_TOTAL` for the
    period-unique figure.

---

### `SHOW_DISCOVERY_FUNNEL` — Impressions → Plays Funnel (New: May 2026)

> Observed 2026-06-12 alongside `SHOW_SEGMENTED_AUDIENCE` work.

Returns an Impressions → Plays → Average Completion Rate funnel with
period-over-period comparison values.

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

**`DiscoveryFunnelStep` fields:**

| Field | Type | Description |
|-------|------|-------------|
| `stepName` | `String` | Internal name (`"impressions"`, `"plays"`, `"average_completion_rate"`) |
| `displayName` | `String` | Human-readable label (`"Impressions"`, `"Plays"`, `"Average Completion Rate"`) |
| `stepValue` | union | `CountValueLong { value }` for counts (impressions, plays) or `RatioValueFloat { value }` for rates. There is **no** direct `value` field on the step — earlier versions of this page were wrong |
| `conversionRateToNext` | `Float` | Step-to-step conversion rate (e.g. `0.15` = 15% impression-to-play rate) |
| `periodOverPeriodPercentageDiff` | `Float` | Change vs. previous equivalent period (e.g. `0.42` = +42%) |

---

### `SHOW_WINDOWED_AVERAGE_COMPLETION_RATE` — Period Average Completion Rate (New: May 2026)

> Observed 2026-06-12.

Returns the average completion rate across all episodes within the window,
as a `PercentageValueFloat` (e.g. `0.60` = 60%).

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

This is distinct from the episode-level `EPISODE_PERFORMANCE` (audience
retention curve). It is also distinct from `completion_rate` derived from
streams/starts — this is an aggregate average across the full window.

---

### New `Show` fields — existence confirmed, not yet tested (May 2026)

The following fields were added to the `Show` type in the May 2026 update.
They appeared in the schema via introspection (June 2026) but have **not
been tested with live queries**, and introspection is no longer available to
re-check them. Use with caution.

**Sponsorship:**

| Field | Return type | Notes |
|-------|-------------|-------|
| `sponsorshipAnalytics` | `ShowSponsorshipAnalytics` | Sponsorship analytics |
| `listSponsorships` | `ListSponsorshipsResponse` | List of sponsorships |

---

## Engagement Tab Queries (New: Jun 2026)

> Captured 2026-06-12 by extracting and reconstructing GraphQL ASTs from
> the S4C analytics JavaScript bundle
> (`microfrontend-analytics-cdn.spotifycdn.com`). All queries are confirmed
> to exist in the production bundle; live execution has not been independently
> verified for every query.
>
> **Updated 2026-12-09:** from here to the Enum Reference, each operation's
> GraphQL block marked *"Registered document as of 2026-12-09"* is the
> **current** document taken from the public bundle on that date, not the
> June reconstruction. The surrounding prose, response notes and enum
> descriptions still date from June 2026. The three `getAudienceGrowth*`
> operations and `getShowSegmentedAudienceTimeSeries` are no longer
> registered; their June reconstructions are kept and marked as such.
> Spotify edits these documents over time — for the text of the day, run
> `python tools/s4c_pq.py show <operation>`.

### `getEngagementStats` — Daily Engagement Time Series

Fires when the Engagement tab loads. Returns daily time-series data for
consumption time, average consumption time, comments, and follower growth.

*Registered document as of 2026-12-09 (from the public bundle). Variables: `$showUri: ShowUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$hasComments: Boolean!`.*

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

**New response types:**

| Type | Fields | Description |
|------|--------|-------------|
| `ConsumptionValue` | `totalConsumptionHours` | Total listening time in hours for the period/day |
| `AverageConsumptionTimeValue` | `averageConsumptionSeconds` | Per-listener average consumption in seconds. **Seen in the schema in June 2026; no registered document selects it as of 2026-12-09** |

**Corresponding dashboard metrics:**

| Dashboard label | MetricType | Response field |
|-----------------|-----------|----------------|
| 視聴時間 (Total consumption time) | `SHOW_CONSUMPTION` | `ConsumptionValue.totalConsumptionHours` |
| 平均視聴時間 (Avg consumption time / listener) | `SHOW_AVERAGE_CONSUMPTION_TIME` | The registered document (2026-12-09) selects only `ConsumptionValue.totalConsumptionHours` for `avgConsumptionTimeDaily` / `avgConsumptionTimeTotal`; what that value means for this metric has not been measured |

### `getEngagementStatsNRT` — Engagement Totals with Period Comparison

Returns aggregate totals for the period (not time-series), with
`periodOverPeriodPercentageDiff` for each metric. This is the near-real-time
(NRT) counterpart to `getEngagementStats`.

*Registered document as of 2026-12-09 (from the public bundle). Variables: `$showUri: ShowUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$includePeriodComparison: Boolean!`, `$hasComments: Boolean!`.*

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

**Key field:** `analyticsValue.periodOverPeriodPercentageDiff` — the
`+36.6%` / `+7.4%` figures shown in the dashboard are sourced from this
field (e.g. `0.366` = +36.6%).

### `getShowRetention` — Week-over-Week Retention Rate

Returns the weekly retention rate: the fraction of this week's listeners
who also listened the previous week.

*Registered document as of 2026-12-09 (from the public bundle). Variables: `$showUri: ShowUri!`, `$dateRangeWindow: AnalyticsWindow!`.*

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

**Response:** `RatioValueFloat.value` — a float between 0 and 1
(e.g. `0.537` = 53.7% retention rate shown in the dashboard).
Use `WINDOW_LAST_NINETY_DAYS` with `AGGREGATION_TYPE_WEEKLY` to reproduce
the 90-day retention chart.

### `getEpisodeCompletionRates` — Per-Episode Completion Rate (Latest 10)

Returns the average completion rate for each of the 10 most recently
published episodes, measured over the first 7 days after publication.

*Registered document as of 2026-12-09 (from the public bundle). Variables: `$showUri: ShowUri!`.*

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

**Response:** `PercentageValueFloat.value` — a float between 0 and 1
(e.g. `0.56` = 56% completion rate).

**New window value:** `WINDOW_FIRST_SEVEN_DAYS` — the 7-day post-publication
window used for the "エピソードの完全再生率" chart.

### `getEpisodeTimeSeriesByMetric` — Episode Metric Time Series

Returns a time series for a single episode and any `EpisodeAnalyticsMetricType`.

*Registered document as of 2026-12-09 (from the public bundle). Variables: `$episodeUri: EpisodeUri!`, `$metricType: EpisodeAnalyticsMetricType!`, `$window: AnalyticsWindow!`, `$aggregationType: AggregationType!`, `$customDateRange: CustomDateRangeInput`.*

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

**Notable:** `ConsumptionValue` also exposes `foregroundConsumptionPercent`
at the episode level.

---

## Audience Growth Queries (New: Jun 2026)

These queries use the `coreFanTimeSeries` / `coreFanMetricSummary` /
`coreFanInsight` fields on the `Show` type. Audience is segmented into three
tiers: **core fans** (highly engaged), **developing audience**, and
**new audience**.

### `getAudienceGrowthTimeSeries` — Core Fan Tier Daily Time Series

!!! warning "No longer registered"
    This operation was in the June 2026 bundle but is **not in any public bundle on 2026-12-09**, so it cannot be called any more. The reconstruction below is kept for reference.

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

**Variables:** `startDate` / `endDate` are `"YYYY-MM-DD"` strings (not
`AnalyticsWindow` enum values — unlike most analytics queries).

**Audience tiers:**

| Field | Description |
|-------|-------------|
| `coreFans` | Highly engaged listeners (full definition not published) |
| `developingAudience` | Listeners who are becoming more engaged |
| `newAudience` | First-time listeners in the period |
| `totalAudience` | All unique listeners |
| `*Percent` fields | Each tier as a percentage of `totalAudience` |

### `getAudienceGrowthMetricSummary` — Core Fan Summary with Period Comparison

!!! warning "No longer registered"
    This operation was in the June 2026 bundle but is **not in any public bundle on 2026-12-09**, so it cannot be called any more. The reconstruction below is kept for reference.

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

**`gainedCoreFans`** — net new core fans gained in the period.
`lookbackStartDate` / `lookbackEndDate` describe the prior period used for
comparison.

### `getAudienceGrowthInsights` — Core Fan Behavioral Insights

!!! warning "No longer registered"
    This operation was in the June 2026 bundle but is **not in any public bundle on 2026-12-09**, so it cannot be called any more. The reconstruction below is kept for reference.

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

**Purpose:** Shows how core fans behave vs. total audience —
`averageEpisodeRetentionCoreFansPercent` and
`averageConsumptionHoursCoreFans` quantify the difference.

---

## Benchmark Queries (New: Jun 2026)

Benchmark queries compare your show's metrics against percentile bands
from comparable shows.

### `getBenchmarkTotal` — Benchmark Totals

*Registered document as of 2026-12-09 (from the public bundle). Variables: `$showUri: ShowUri!`, `$window: AnalyticsWindow!`, `$benchmarkMetricType: BenchmarkMetricType!`, `$benchmarkEpisodePool: BenchmarkEpisodePool!`.*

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

### `getBenchmarkTimeSeries` — Benchmark Over Time

*Registered document as of 2026-12-09 (from the public bundle). Variables: `$showUri: ShowUri!`, `$window: AnalyticsWindow!`, `$benchmarkMetricType: BenchmarkMetricType!`, `$benchmarkEpisodePool: BenchmarkEpisodePool!`.*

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

Same structure as `getBenchmarkTotal` but with
`aggregationType: AGGREGATION_TYPE_DAILY`.

#### `BenchmarkMetricType` enum values

| Value | Description |
|-------|-------------|
| `BENCHMARK_ALL_PLATFORM_AUDIENCE` | All-platform unique audience |
| `BENCHMARK_AVG_CONSUMPTION_TIME` | Average consumption time |
| `BENCHMARK_COMMENTS` | Comment count |
| `BENCHMARK_CONSUMPTION_TIME` | Total consumption time |
| `BENCHMARK_EPISODE_COMPLETION_PERCENT` | Episode completion rate |
| `BENCHMARK_IMPRESSIONS` | Impressions |
| `BENCHMARK_OFF_PLATFORM_AUDIENCE` | Off-platform audience |
| `BENCHMARK_OFF_PLATFORM_DOWNLOADS` | Off-platform downloads |
| `BENCHMARK_PLAYS` | Plays |
| `BENCHMARK_PLAYS_AND_DOWNLOADS` | Plays + downloads |
| `BENCHMARK_RETENTION` | Week-over-week retention |
| `BENCHMARK_SPOTIFY_AUDIENCE` | Spotify-only audience |
| `BENCHMARK_WATCH_TIME_PERCENT` | Watch time percentage (video) |

#### `BenchmarkEpisodePool` enum values

| Value | Description |
|-------|-------------|
| `ALL_EPISODES` | All episodes in the benchmark comparison pool |
| `LAST_10_EPISODES` | Most recent 10 episodes only |

---

## Discovery Funnel Query (Updated: Jun 2026)

### `getShowDiscoveryFunnelStats` (Named Operation)

The browser uses a named operation `getShowDiscoveryFunnelStats` to load the
discovery funnel. The underlying metric is `SHOW_DISCOVERY_FUNNEL` (already
documented). This query reveals the exact field structure used by the
production app.

*Registered document as of 2026-12-09 (from the public bundle). Variables: `$showUri: ShowUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`.*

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

**Updated `DiscoveryFunnelStep` structure (corrected from earlier docs):**

| Field | Type | Description |
|-------|------|-------------|
| `stepName` | `String` | `"impressions"`, `"plays"`, `"average_completion_rate"` |
| `displayName` | `String` | Human-readable label |
| `startDate` / `endDate` | `String` | Date range for this step |
| `conversionRateToNext` | `Float` | Step-to-step conversion rate |
| `periodOverPeriodPercentageDiff` | `Float` | Change vs. previous period |
| `stepValue` | union | `CountValueLong` (impressions, plays) or `RatioValueFloat` (completion rate) |

**Note:** `stepValue` uses a union type with field aliasing (`countValue`,
`ratioValue`). The earlier documentation listed a `value` field directly on
`DiscoveryFunnelStep` — that was incorrect.

---

## Segmented Audience Queries (Updated: Jun 2026)

The browser uses named operations `getShowSegmentedAudienceTotal` and
`getShowSegmentedAudienceTimeSeries` (rather than anonymous queries).

### `getShowSegmentedAudienceTotal`

*Registered document as of 2026-12-09 (from the public bundle). Variables: `$showUri: ShowUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`.*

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

!!! warning "No longer registered"
    This operation was in the June 2026 bundle but is **not in any public bundle on 2026-12-09**, so it cannot be called any more. The reconstruction below is kept for reference.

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

## Overview Tab Queries (New: Jun 2026)

### `getShowStreamsAndDownloadsDaily` — All-Platforms Streams+Downloads

*Registered document as of 2026-12-09 (from the public bundle). Variables: `$showUri: ShowUri!`, `$aggregationType: AggregationType!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`.*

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

**Note:** `$aggregationType` is a variable here (unlike most queries where it is
hardcoded). Pass `AGGREGATION_TYPE_DAILY`, `AGGREGATION_TYPE_WEEKLY`, or
`AGGREGATION_TYPE_MONTHLY`.

### `getShowTopEpisodesByMetric` — Top Episodes for Any Metric

*Registered document as of 2026-12-09 (from the public bundle). Variables: `$showUri: ShowUri!`, `$metricType: EpisodeAnalyticsMetricType!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`.*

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

### `getShowTopEpisodesByImpressions` — Top Episodes by Impression Source

Returns top episodes ranked by impressions, with a breakdown by impression source.

*Registered document as of 2026-12-09 (from the public bundle). Variables: `$showUri: ShowUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`.*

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

**New `ShowAnalyticsMetricType` value:** `TOP_EPISODES_BY_IMPRESSIONS_FACETED`

---

## AI Analytics Insights (New: Jun 2026)

S4C now generates AI-powered insights about analytics trends.

### `generateAnalyticsInsight` — Trigger AI Insight Generation

*Registered document as of 2026-12-09 (from the public bundle). Variables: `$generateInsightRequest: GenerateInsightRequestInput!`.*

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

**Response fields:**

| Field | Type | Description |
|-------|------|-------------|
| `insightId` | `String` | Unique ID — use with `getAnalyticsInsight` to poll |
| `state` | `String` | Generation state (e.g. `"PENDING"`, `"COMPLETE"`) |
| `payload` | `String` | Generated insight text (populated when complete) |
| `generatedAt` | `String` | ISO timestamp |

### `getAnalyticsInsight` — Fetch a Generated Insight

*Registered document as of 2026-12-09 (from the public bundle). Variables: `$showUri: ShowUri!`, `$insightId: String!`.*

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

### `submitAnalyticsInsightFeedback` — Thumbs Up/Down Feedback

*Registered document as of 2026-12-09 (from the public bundle). Variables: `$submitAnalyticsInsightFeedbackRequest: SubmitAnalyticsInsightFeedbackRequestInput!`.*

```graphql
mutation submitAnalyticsInsightFeedback($submitAnalyticsInsightFeedbackRequest: SubmitAnalyticsInsightFeedbackRequestInput!) {
  submitAnalyticsInsightFeedback(submitAnalyticsInsightFeedbackRequest: $submitAnalyticsInsightFeedbackRequest) {
    feedbackId
  }
}
```

---

## Updated Enum Reference (Jun 2026)

### `ShowAnalyticsMetricType` — New Values

| Enum value | Description |
|-----------|-------------|
| `SHOW_CONSUMPTION` | Total listening time — returns `ConsumptionValue` |
| `SHOW_AVERAGE_CONSUMPTION_TIME` | Per-listener average consumption — returns `AverageConsumptionTimeValue` |
| `SHOW_RETENTION` | Week-over-week retention rate — returns `TimeSeriesValue<RatioValueFloat>` |
| `SHOW_BENCHMARK_EPISODE` | Benchmark comparison — requires `benchmarkParams` argument |
| `SHOW_STREAMS_AND_DOWNLOADS_AVERAGE` | Rolling average of streams+downloads |
| `SHOW_STREAMS_AND_DOWNLOADS_BY_APP` | Platform distribution (Apple, Spotify, Amazon, etc.) |
| `SHOW_STREAMS_AND_DOWNLOADS_BY_DEVICE` | Device type distribution |
| `SHOW_STREAMS_AND_DOWNLOADS_BY_GEO_ALL_PLATFORMS` | Geographic distribution across all platforms |
| `TOP_EPISODES_BY_IMPRESSIONS_FACETED` | Top episodes by impressions with source breakdown |
| `SHOW_IMPRESSIONS_FACETED` | Impressions with source facets |
| `SHOW_STREAMS_FACETED` | Streams with facets |
| `SHOW_FOLLOWER_GROWTH` | Follower growth time series |

### `EpisodeAnalyticsMetricType` — New Values

| Enum value | Description |
|-----------|-------------|
| `EPISODE_AVERAGE_COMPLETION_RATE` | Average completion rate (0–1 float) — use `WINDOW_FIRST_SEVEN_DAYS` |
| `EPISODE_AVERAGE_CONSUMPTION_TIME` | Per-listener average consumption time |
| `EPISODE_CONSUMPTION` | Total listening time |
| `EPISODE_AUDIENCE_SIZE` | Audience size |
| `EPISODE_IMPRESSIONS` | Impressions |
| `EPISODE_IMPRESSIONS_FACETED` | Impressions with facets |
| `EPISODE_IMPRESSIONS_FUNNEL` | Impressions funnel |
| `EPISODE_IMPRESSIONS_TO_PLAYS_RATE` | Impression-to-play conversion rate |
| `EPISODE_DISCOVERY_FUNNEL` | Episode-level discovery funnel |
| `EPISODE_PLAYS_FACETED` | Plays with facets |
| `EPISODE_STREAMS_FACETED` | Streams with facets |
| `EPISODE_RETENTION` | Episode-level retention |
| `EPISODE_SPOTIFY_PLAYS_BY_COUNTRY` | Spotify plays by country |

### `AnalyticsWindow` — New Values

| Value | Description |
|-------|-------------|
| `WINDOW_FIRST_SEVEN_DAYS` | First 7 days after episode publication |
| `WINDOW_FIRST_THIRTY_DAYS` | First 30 days after episode publication |
| `WINDOW_FIRST_SIXTY_DAYS` | First 60 days after episode publication |
| `WINDOW_LAST_SIXTY_DAYS` | Last 60 days |
| `WINDOW_SINCE_PUBLISHED` | Since episode publication date |
| `WINDOW_UNSPECIFIED` | Unspecified window (used for all-time averages) |

---

## Known Limitations

| Feature | Status |
|---------|--------|
| Ad-hoc queries and introspection | Rejected since October 2026 — see [Request Format](#request-format). Only fields selected by a registered document are reachable |
| `SHOW_IMPRESSIONS_FUNNEL` (Reached / Interested / Consumed) | No registered document requests it any more — not retrievable |
| Transcript editing | Never captured from live traffic (the test account showed "transcript feature unavailable"). The dashboard bundle registers `getEpisodeTranscript`, `updateEpisodeTranscriptKnownKeywords` and the transcript opt-in mutations; none has been executed |
| Chapter create / update / delete | Never captured from live traffic (test show ineligible). The dashboard bundle registers `updateEpisodeChapters($episodeUri, $chapters: [ChapterInput!]!)`; not executed |
| Mutations in general | Everything marked "not executed" is known by name and variables only. Test on a disposable show first |

---

## getShowsForUser — List All Shows for the Authenticated User

*Field verified with a raw query on 2026-06-21; registered operation names
confirmed in the bundles on 2026-12-09.*

Returns all shows managed by the currently authenticated user. Useful for
resolving show IDs without navigating the S4C dashboard. Two registered
documents select the top-level `showsForUser` field:

| Operation | Bundle | Filter | Fields returned |
|-----------|--------|--------|-----------------|
| `getShowsForUser` | analytics, interactivity | `showFilter: ALL` | `name`, `uri`, `authorName`, `description`, `hostingProvider`, `category` |
| `WebGetUserShows` | dashboard | `showFilter: HOSTED_ONLY` | `name`, `uri`, `stationId` (hosted shows), `permissionsV2`, `coverArt` |

Neither takes variables. `WebGetUserShows` is the convenient one if you also
need the numeric `stationId` for the REST API.

The registered `getShowsForUser` document:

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

### Response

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

The show ID is the last segment of the `uri` field: `spotify:show:<SHOW_ID>`.

### Python example

```python
# `graphql()` and the `analytics` hash map are defined under Request Format
shows = graphql(bearer, analytics, "getShowsForUser", {})["showsForUser"]["shows"]
for show in shows:
    show_id = show["uri"].split(":")[-1]
    print(show_id, show["name"])
```

### Notes

- In June 2026 the raw query returned 65+ shows in a single call (no
  pagination needed in practice).
- The `Show` type exposes many more fields, but only the ones a registered
  document selects can be fetched now.
- The anchor.fm REST endpoint `GET /v3/stations/status` covers the same
  use-case but returned 403 with the `spotifyconnector` Bearer token
  (June 2026). Use this GraphQL operation instead.
