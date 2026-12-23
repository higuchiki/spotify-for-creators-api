# Changelog

## 2026-12-24 — Authenticated read-only re-measurement

**Source:** Read-only calls (GraphQL queries and REST GETs, no mutations)
made on 2026-12-24 against a production show.

- Raw `query` strings and schema introspection still return
  `PersistedQueryIdMissing`.
- **Correction:** a registered hash sent together with `"query": ""` was
  **accepted** (it returned HTTP 400 on 2026-11-09). Still leave the field
  out — see [Request Format](graphql.md#request-format).
- `getEpisodePerformanceStatsNRT` was re-registered with a new hash; the new
  document's root field is `coreEpisode(coreEpisodeRequest: …)` instead of
  `episodeByUri`. The previous hash is **still accepted** and still answers
  with `episodeByUri`, so clients that pin a hash keep working — but a client
  that refreshes the hash automatically must read the new root field.
- Executed successfully with their registered hashes: `getPerformanceStatsNRT`,
  `getPerformanceStats`, `getShowAllPlatformsStatsNRT`,
  `getShowStreamsAndDownloadsDaily`, `getShowSegmentedAudience`,
  `getShowsForUser`, `WebGetUserShows`.
- `getShowDiscoveryFunnelStats` works for `WINDOW_LAST_THIRTY_DAYS` and
  `WINDOW_LAST_NINETY_DAYS` but returned `DataFetchingException` for
  `WINDOW_LAST_SEVEN_DAYS`.
- REST: `legacyIds` (1-L), `episodePage` (1-X) and `/overview` (1-B)
  respond as documented. The onboarding endpoints (1-K / 1-Y) and
  `/v3/stations/status` returned 403 `HOSTED_OWNER_ONLY` for a non-owner
  account, so which ID their path takes remains undetermined.
- Bundle drift since 2026-12-09: 246 operations now (added: `getShowConsumptionOrder`; removed: none). The [Operation Catalogue](operations.md) still shows the 2026-12-09 extraction — run `python tools/s4c_pq.py catalogue` for today's list.
- Not re-tested: mutations, uploads, and anything that writes.

## 2026-12-09 — Persisted queries, operation catalogue, upload and state corrections

**Source:** Changes observed in the author's production scripts between
August and December 2026, plus a fresh extraction of the three public
web-app bundles on 2026-12-09. Statements dated earlier than 2026-12-09 were
observed on that date and not re-run for this update; in particular **no
authenticated API call was made on 2026-12-09**.

### GraphQL — breaking change

- **Persisted queries became mandatory** between 2026-09-28 and 2026-10-01.
  Raw query strings return `PersistedQueryIdMissing`; a self-computed hash
  returns `PersistedQueryNotFound`; `"query": ""` plus the extension returns
  HTTP 400. Only `operationName` + the registered `sha256Hash` works
  (resolved 2026-11-09). Introspection and ad-hoc nested queries are gone.
  This supersedes the 2026-06-11 entry below.
- **Hashes are in the public JavaScript bundles** (no login): analytics,
  interactivity and dashboard. Added the request format, an extractor, and
  `tools/s4c_pq.py` to the repository.
- **New page: [Operation Catalogue](operations.md)** — all 245 registered
  operations (185 queries, 60 mutations) with variables, as of 2026-12-09.
- Replaced the June reconstructions in the Engagement / Benchmark /
  Discovery / Segmented Audience / Overview / AI Insights sections with the
  **currently registered documents**. Check the variables before calling:
  for example `getEngagementStats` and `getEngagementStatsNRT` require
  `$hasComments`, and `getPerformanceStats` / `getPerformanceStatsNRT`
  require `$includeOffPlatform`.
- **No longer registered:** `getAudienceGrowthTimeSeries`,
  `getAudienceGrowthMetricSummary`, `getAudienceGrowthInsights`,
  `getShowSegmentedAudienceTimeSeries` (use `getShowSegmentedAudience`),
  `getShowAudienceAllPlatformsStats`, `getShowAudienceAllPlatformsGeoStats`,
  `getShowAudienceDemographicsStats`, `getShowAudienceDiscoveryStats`,
  `getShowOnSpotifyStats`, `getShowOnSpotifyStatsNRT`.
- **Metric renames** (2026-11-09, identical values under both names):
  `*_PLAYS_AND_DOWNLOADS` → `*_PLAYS_AND_OFF_PLATFORM_DOWNLOADS`;
  `EPISODE_ALL_PLATFORMS_LISTENERS` →
  `EPISODE_PLAYS_AND_OFF_PLATFORM_DOWNLOADS_AUDIENCE`.
  `SHOW_ALL_PLATFORMS_LISTENERS` was removed from the enum.
  `SHOW_IMPRESSIONS_FUNNEL` is no longer requested by any registered document.
- **Comments:** documented `getCommentsAcrossEpisodes` (the registered way to
  read comments across a show) and `getEpisodesForShow` for publish dates;
  `unblockUserForShow` and `createTopLevelComment` are confirmed to exist;
  listed the other interactivity operations. Corrected variable types
  (`CommentUri`, `EpisodeUri`, `Long` for poll dates).
- `showsForUser` section renamed to **`getShowsForUser`** and rewritten for
  the registered operations (`getShowsForUser`, `WebGetUserShows`); removed
  a real show name and ID from the sample response.
- Chapter and transcript mutations are now known by name from the dashboard
  bundle (not executed).

### REST

- **Fixed wrong sample timestamps.** `1748732400` is in 2025; the correct
  value for 2026-05-31T21:00:00Z is `1780261200`. The cURL sample also paired
  it with an ISO string one day off.
- **State matrix extended** with *Overdue*, and `isDraft` documented as
  unusable (it is `true` for scheduled episodes; confirmed 2026-11-08).
  Corrected the claim that scheduling flips `isPublished` to `true`.
- `/overview` fields added: `publishOnUnixTimestamp`, `isDraft`,
  `totalDuration`, `episodeAudios`. The "drafts return 403" warning is
  narrowed — it did not hold for an empty draft in November 2026.
- 1-L sample: `userId` placeholder corrected (`YOUR_USER_ID`).
- 1-T: resend the full object; `podcastDescription` is plain text.
- 1-X: documented `episodePage` (lists scheduled episodes and drafts, with
  paging). 1-Y: `/v3/stations/status` returns 403 with the script token.
- **Upload flow:** file names must be ASCII-safe (HTTP 400 otherwise);
  `Content-Length` and split timeouts for the PUT; the S3 audio
  `process_upload` body uses `fileKey` + `isMultipartUpload: false`; the poll
  response has a second shape (`request.state`, `isAnchorFormatFileReady`).
- **New sections:** *Recovering from a failed upload* and *Replacing the
  audio of a published episode* (run 6-A…6-D only), including how to check
  the live file through the RSS enclosure's CloudFront `ETag`.

### Browser automation

- Corrected the page's premise: an upload API does exist (documented in REST
  since June); Playwright is needed for re-dating published episodes.
- **Fixed the contradictory `1970-01-01` troubleshooting row** — the cause is
  an ISO string sent as `publishOn`, not seconds versus milliseconds.
- Added: Braze announcement modals blocking clicks (2026-11-11) with an
  init-script remover, pinning `locale="en-US"`, and the draft-resume URL.
- "htmlDescription" corrected to the actual field name `description`.

### Recipes

- Recipes 3 and 4 rewritten for persisted queries (they sent `"query": ""`).
  Recipe 3 now pages. Added Recipe 5 (list registered operations).
- Media upload recipe aligned with the corrected flow.

### All pages

- "Last research" dates updated; added a note on how to read confidence
  markings. Both language versions were brought back in sync.

---

## 2026-10-17 — `sp_key` cookie no longer required

**Source:** Re-authentication after a cookie expiry, followed by controlled tests.

### All pages

- **Only `sp_dc` is needed.** `sp_key` no longer appears in the browser's cookie
  list for `creators.spotify.com`, and authentication ignores its value entirely —
  an empty string and an arbitrary value both authenticated successfully
  (2026-10-17). This confirms the 2026-07-27 observation below.
- `spotifyconnector` still requires `sp_key` as a constructor argument, so all code
  samples now pass `sp_key=""`.
- Removed `SP_KEY` from the `.env` templates and the `sp_key` cookie from the
  Playwright `add_cookies` example.

## 2026-07-27 — Comment author metadata discovered; showComments schema corrected

**Source:** Live introspection and production queries while adding author names
to a comment digest tool.

### graphql.md / graphql.ja.md

- **Comment author names are available** — `DecoratedComment.oneOfAuthorDisplayMetadata`
  is a union of `UserAuthorDisplayMetadata { username, userFullName, userCoverImageUrl }`
  (listener comments) and `ShowAuthorDisplayMetadata` (creator-posted comments).
  `userFullName` is the display name shown in the Spotify app.
- **Corrected the `showComments` signature** — the previously documented simplified
  shape (`primaryFilters:` as direct args, `comments{…}` result) does not match the
  schema. The verified working shape takes a `listShowCommentsRequest` input object
  (`commentFilters` / `sortOrder` / `pagingInfo`) and returns
  `decoratedCommentOrReply[]` with `oneOfCommentOrReply … on DecoratedComment`.
- Added the full introspected `DecoratedComment` field list — includes
  `numberOfReplies`, `hasParentEntityReplied`, `hasParentEntityPinned`,
  `containsBlockedWords`, `initialModerationState`, useful for building
  "unanswered comments" views without fetching reply threads.
- Auth note: the `sp_dc` cookie alone was sufficient to re-authenticate after a
  cookie expiry; `sp_key` was absent from the browser's cookie list entirely
  (2026-07-27 observation, spotifyconnector flow).
- Follow-up (same day): `ShowAuthorDisplayMetadata` fields confirmed by
  introspection — `showUri`, `showFullName`, `showCoverImageUrl` (creator-posted
  comments carry the show identity, not a user identity).

## 2026-06-24 — Bidirectional EN/JA documentation sync

**Source:** Manual diff and sync pass across all three doc pairs.

### graphql.ja.md

- Added Operations Reference tables for Analytics — Engagement Tab, Discovery Tab,
  Benchmark, and AI Insights (mirroring the EN structure)
- Added Analytics Overview Tab and Audience Tab operation tables with all Jun 2026
  operations (`getShowMetadata`, `getShowStreams`, `getPerformanceStats`, etc.)
- Added Episode List Page and Episode Create/Settings Page sections
- Added full GraphQL query bodies for `getEngagementStats`, `getEngagementStatsNRT`,
  `getShowRetention`, and `getEpisodeTimeSeriesByMetric` (including
  `foregroundConsumptionPercent` note)
- Added variables examples and `!!! note` blocks for comment mutations
  (approve, delete, reply, `markCommentAsRead`, pin, unpin, block)
- Added `pagination` field to `showsForUser` query (matching EN)

### rest-api.ja.md

- Added ID System table describing the four ID types and their usage
- Added cURL samples alongside Python samples for 1-A, 1-B, 1-C, and 1-L
- Added `!!! warning` block for draft episode 403 behavior in 1-B
- Added field description table (`stationId` / `userId` / `webStationId`) in 1-L

---

## 2026-06-24 — Document showByShowUri.showComments (cross-episode comment fetch)

**Source:** Live API testing while building a pre-recording comment digest tool.

### graphql.md / graphql.ja.md

- **`getLatestCommentsForShow` is a PQ alias, not a real query field** — the
  operation name appears in browser network traffic but does not exist in the
  `/v2/graph-pq` schema. Sending it as an ad-hoc query returns a `ValidationError`.
- **Correct path: `showByShowUri` → `Show.showComments(…)`** — same entry point
  used for analytics, with `showComments` as the nested field instead of
  `analytics`. Returns comments across all episodes of the show in a single request.
- **`NEEDS_REVIEW` filter causes `DataFetchingException`** — `primaryFilters` must
  contain only `LIST_COMMENT_PRIMARY_FILTER_PUBLISHED` when using `showComments`.
  Contrast with `getCommentsForEpisode`, which accepts both filter values safely.
- Added full query schema and working variables example (`pageSize: 20`, root
  comments only).

---

## 2026-06-17 — Fix publishOn integer requirement; document S3 audio upload path

**Source:** Live EP upload testing against ぼくらの戦略論 show (52.5 MB mp3, S3 path).

### rest-api.md / recipes.md

- **`publishOn` corrected to Unix integer** — sending an ISO 8601 string silently
  corrupts the value (API parses leading digits `"2026"` as 2026 seconds from epoch
  → `1970-01-01T00:33:46.000Z`). `wizardDraftedToPublishOn` is the opposite: it
  requires ISO 8601 and returns HTTP 400 if given an integer.
- **Audio upload routes to AWS S3, not GCS** — signed URL response for audio returns
  `{ requestUuid, signedUrl, fileKey }` instead of `{ uploadId, url, headers }`.
  process_upload and poll endpoints also use `requestUuid` for audio.
- **Poll endpoint returns 404 transiently for audio** — up to ~60 s after
  `process_upload` completes before the record is available. Retry with backoff.
- Fixed `userId` (not `stationId`) in video process_upload request body.

---

## 2026-06-12 — Engagement Tab and New Metrics Documented (Jun 2026 Research)

**Research method:** JavaScript bundle analysis — extracted and reconstructed
GraphQL ASTs from the S4C analytics microfrontend bundle
(`microfrontend-analytics-cdn.spotifycdn.com`). All operation names and
query structures are taken directly from the production bundle.

### New operations documented

**Engagement Tab (newly confirmed):**
- **`getEngagementStats`** — daily time series for consumption time
  (`SHOW_CONSUMPTION` → `ConsumptionValue.totalConsumptionHours`) and
  average consumption time
  (`SHOW_AVERAGE_CONSUMPTION_TIME` → `AverageConsumptionTimeValue.averageConsumptionSeconds`)
- **`getEngagementStatsNRT`** — period totals with
  `periodOverPeriodPercentageDiff` (source of the `+36.6%` / `+7.4%`
  dashboard badges)
- **`getShowRetention`** — weekly retention rate using
  `SHOW_RETENTION` / `AGGREGATION_TYPE_WEEKLY` →
  `TimeSeriesValue<RatioValueFloat>` (e.g. `0.537` = 53.7%)
- **`getEpisodeCompletionRates`** — per-episode completion rate for latest
  10 episodes using `EPISODE_AVERAGE_COMPLETION_RATE` /
  `WINDOW_FIRST_SEVEN_DAYS` → `PercentageValueFloat`
- **`getEpisodeTimeSeriesByMetric`** — single-episode time series for any
  `EpisodeAnalyticsMetricType`; also exposes
  `ConsumptionValue.foregroundConsumptionPercent`

**Audience Growth (three-tier core fan model):**
- **`getAudienceGrowthTimeSeries`** — daily breakdown into core fans /
  developing audience / new audience via `coreFanTimeSeries` field
  (uses string dates, not `AnalyticsWindow` enum)
- **`getAudienceGrowthMetricSummary`** — summary with `gainedCoreFans` and
  lookback period comparison via `coreFanMetricSummary`
- **`getAudienceGrowthInsights`** — behavioral comparison between core fans
  and total audience (retention %, consumption hours) via `coreFanInsight`

**Benchmark:**
- **`getBenchmarkTotal`** and **`getBenchmarkTimeSeries`** — compare show
  metrics against percentile bands (20/40/50/60/80th) using
  `SHOW_BENCHMARK_EPISODE` with `benchmarkParams`
- Documented `BenchmarkMetricType` enum (13 values) and
  `BenchmarkEpisodePool` enum (`ALL_EPISODES`, `LAST_10_EPISODES`)

**Overview Tab:**
- **`getShowStreamsAndDownloadsDaily`** — all-platforms time series with
  variable `$aggregationType` (daily / weekly / monthly)
- **`getShowTopEpisodesByMetric`** — top episodes for any
  `EpisodeAnalyticsMetricType` via `analyticsBatch` on episodes
- **`getShowTopEpisodesByImpressions`** — top episodes by impressions with
  per-source breakdown; uses new `TOP_EPISODES_BY_IMPRESSIONS_FACETED` metric
- **`getShowStreams`**, **`getShowStreamsNRT`** — Spotify-only streams daily /
  total
- **`getShowAllPlatformsStats`**, **`getShowAllPlatformsStatsNRT`** — all-time
  all-platforms totals using `SHOW_STREAMS_AND_DOWNLOADS_AVERAGE` /
  `SHOW_STREAMS_AND_DOWNLOADS`
- **`getPerformanceStats`**, **`getPerformanceStatsNRT`** — daily/total plays,
  audience, follower growth
- **`getShowMetadata`** — show metadata including all-time plays total
- **`getShowEpisodesByMetric`** — paginated episode list with per-episode metric

**Discovery Funnel (corrected):**
- Named operation **`getShowDiscoveryFunnelStats`** confirmed; corrected
  `DiscoveryFunnelStep.stepValue` field structure (union:
  `CountValueLong` for impressions/plays, `RatioValueFloat` for completion rate)

**Segmented Audience (named operations confirmed):**
- Named operations **`getShowSegmentedAudienceTotal`** and
  **`getShowSegmentedAudienceTimeSeries`** confirmed (previously documented
  as anonymous queries)

**AI Insights:**
- **`generateAnalyticsInsight`** (mutation), **`getAnalyticsInsight`** (query),
  **`submitAnalyticsInsightFeedback`** (mutation) — AI-powered analytics
  insight generation and feedback loop

### New enum values documented
- `ShowAnalyticsMetricType`: `SHOW_CONSUMPTION`, `SHOW_AVERAGE_CONSUMPTION_TIME`,
  `SHOW_RETENTION`, `SHOW_BENCHMARK_EPISODE`, `SHOW_STREAMS_AND_DOWNLOADS_AVERAGE`,
  `SHOW_STREAMS_AND_DOWNLOADS_BY_APP`, `SHOW_STREAMS_AND_DOWNLOADS_BY_DEVICE`,
  `SHOW_STREAMS_AND_DOWNLOADS_BY_GEO_ALL_PLATFORMS`,
  `TOP_EPISODES_BY_IMPRESSIONS_FACETED`, `SHOW_IMPRESSIONS_FACETED`,
  `SHOW_STREAMS_FACETED`, `SHOW_FOLLOWER_GROWTH`
- `EpisodeAnalyticsMetricType`: `EPISODE_AVERAGE_COMPLETION_RATE`,
  `EPISODE_AVERAGE_CONSUMPTION_TIME`, `EPISODE_CONSUMPTION`,
  `EPISODE_AUDIENCE_SIZE`, `EPISODE_IMPRESSIONS`, `EPISODE_IMPRESSIONS_FACETED`,
  `EPISODE_IMPRESSIONS_FUNNEL`, `EPISODE_IMPRESSIONS_TO_PLAYS_RATE`,
  `EPISODE_DISCOVERY_FUNNEL`, `EPISODE_PLAYS_FACETED`, `EPISODE_STREAMS_FACETED`,
  `EPISODE_RETENTION`, `EPISODE_SPOTIFY_PLAYS_BY_COUNTRY`
- `AnalyticsWindow`: `WINDOW_FIRST_SEVEN_DAYS`, `WINDOW_FIRST_THIRTY_DAYS`,
  `WINDOW_FIRST_SIXTY_DAYS`, `WINDOW_LAST_SIXTY_DAYS`, `WINDOW_SINCE_PUBLISHED`,
  `WINDOW_UNSPECIFIED`

### Endpoint count update
| Category | Count |
|----------|-------|
| anchor.fm REST endpoints | 25 |
| GraphQL queries | ~50 (+15 new) |
| GraphQL mutations | ~15 (+3 new AI insight mutations) |

---

## 2026-06-12 — Episode Delete Endpoint Documented

**Research method:** browser traffic capture during a live wizard
upload + delete cycle on a production show, then direct API verification.

- **`POST /v3/episodes/{ANCHOR_ID}/delete`** — documented the episode
  deletion endpoint (REST API → 1-Z). Empty `{}` body, returns `200`.
  Verified on disposable test episodes (works on drafts, scheduled, and
  published episodes). Irreversible — no trash/restore step.

## 2026-06-12 — May 2026 New Metrics Documented

**Research method:** schema introspection + live GraphQL queries against a
production show. Metrics believed to have been added in the May 2026
dashboard refresh (tied to Spotify Investor Day announcement).

- **`SHOW_SEGMENTED_AUDIENCE`** — new metric returning `SegmentedAudienceValue`
  (`totalAudience` / `newAudience` / `returningAudience`). Both
  `AGGREGATION_TYPE_TOTAL` and `AGGREGATION_TYPE_DAILY` verified. Daily mode
  returns `TimeSeriesValue` with inline `SegmentedAudienceValue` per point.
- **Key semantic finding — `newAudience` vs `returningAudience` are asymmetric:**
  `newAudience` is period-unique (daily sum = period total);
  `returningAudience` is counted every day a returning listener appears
  (daily sum >> period total — roughly 9× in a 90-day window). Verified by
  confirming `new + returning == total` holds for every day in a 90-day series.
- **`SHOW_DISCOVERY_FUNNEL`** — new metric returning `DiscoveryFunnelValue`.
  Three-step funnel: Impressions → Plays → Average Completion Rate, with
  `conversionRateToNext` and `periodOverPeriodPercentageDiff` on each step.
- **`SHOW_WINDOWED_AVERAGE_COMPLETION_RATE`** — confirmed returning
  `PercentageValueFloat` for the window-average completion rate.
- **New `Show` fields (schema-confirmed, untested):** `coreFanTimeSeries`,
  `coreFanMetricSummary`, `coreFanInsight`; `sponsorshipAnalytics`,
  `listSponsorships`; `analyticsInsight`, `getEpisodeInsights`.

See [GraphQL API → Analytics Queries](graphql.md#analytics-queries-verified).

## 2026-06-11 — Platform Change: "Plays" Redefined (30s / AMP Standard)

**Not an API research entry — a Spotify platform change that affects metric
semantics throughout this documentation.**

- Spotify redefined **Plays** as **30+ seconds listened = 1 play**, aligning
  with the Podcast Plays definition of the AMP (Alliance for Measurement in
  Podcasting). Previously a play was counted on start. Source: Spotify
  Newsroom, [2026-06-11](https://newsroom.spotify.com/2026-06-11/spotify-for-creators-tools-plays-analytics-updates/).
- The S4C dashboard headline metric for all platforms switched from
  **Streams + Downloads** to **Plays + Downloads**. The old Streams + Downloads
  figure remains available but is demoted to "reference" status.
- New features shipped alongside: the **Engagement tab** (consumption time,
  retention, completion rates), **benchmarks** (percentile comparison against
  similar shows), and **audience segments** (core fans / new / returning).
  The corresponding GraphQL operations are documented in the
  2026-06-12 entry above.
- **Caution:** play-count semantics captured before this date (e.g. notes that
  `SHOW_PLAYS` matched the podcasters-API *starts* total) reflect the old
  definition and may no longer hold numerically.

## 2026-06-11 — Analytics Queries Verified

**Research method:** schema introspection + live GraphQL queries against a
production show.

- **Confirmed `/v2/graph-pq` accepts full GraphQL query strings** — Persisted
  Queries are not required, and schema introspection is enabled
  *(no longer true since October 2026 — see the 2026-12-09 entry)*
- Discovered the real access path for analytics data: browser-captured
  operation names (`getShowAudienceAllPlatformsStats` etc.) are **not**
  top-level Query fields; data is accessed via
  `showByShowUri → Show.analytics(getShowAnalyticsRequest)` and
  `episodeByUri → Episode.analytics(getEpisodePlayCountRequest)`
- Documented `ShowAnalyticsMetricType` / `EpisodeAnalyticsMetricType` /
  `AggregationType` / `AnalyticsWindow` enums with verified semantics
- **Key finding — metric names are misleading:** `SHOW_PLAYS` is
  Spotify-only; the all-platforms figures (matching the dashboard
  "All platforms" view) are the `*_AND_DOWNLOADS` metrics
- Verified `SHOW_STREAMS_AND_DOWNLOADS` equals the sum of per-episode
  `EPISODE_STREAMS_AND_DOWNLOADS` (within <0.01%) — one call replaces a
  per-episode loop
- Documented daily/weekly/monthly time series and window options, the
  `ShowUri` / `EpisodeUri` scalars, and the no-argument
  `analyticsStarts { startsCount }` field (Spotify-only starts)

See [GraphQL API → Analytics Queries](graphql.md#analytics-queries-verified).

## 2026-05-25 to 2026-05-26 — Initial Research

**Research method:** Claude in Chrome MCP with JavaScript fetch/XHR
interceptors and console log capture.

### 2026-05-25 — Core API discovery

- Discovered the two-backend architecture: anchor.fm REST API and GraphQL API
- Documented authentication flow: `sp_dc` / `sp_key` → Bearer token via `spotifyconnector`
- Captured core episode endpoints:
    - **1-A**: Spotify Episode ID → Anchor numeric ID conversion
    - **1-B**: Episode overview (`GET /v3/episodes/{id}/overview`)
    - **1-C**: Episode update (`POST /v3/episodes/{id}/update`)
- Confirmed `publishOn` timezone handling (UTC), state matrix, and scheduling behaviour
- Documented known quirks: `description` HTML transformations, draft 403 behaviour

### 2026-05-26 — Extended API coverage

Additional pages explored on a test show (STATION_ID: YOUR_STATION_ID) using a
dedicated test account:

**New REST endpoints discovered:**

- **1-D**: Region endpoint
- **1-E / 1-Q**: Sponsored content status (GET / PUT)
- **1-F**: Cover art color extraction
- **1-G**: Episode form data batch
- **1-H**: Show metadata (`GET /v3/stations/{id}/metadata`) — full field list captured
- **1-I**: Partner IDs
- **1-J**: User verification
- **1-K**: Onboarding status
- **1-L**: Spotify Show ID → anchor numeric IDs (`legacyIds`) — **new key endpoint**
- **1-M**: Episode list index update
- **1-N**: Show form data
- **1-O**: Distribution settings — full field list captured
- **1-P**: User terms and contactability settings
- **1-R**: Monetisation lifecycle sync
- **1-S**: Episode creation — allocate empty episode record
- **1-T**: Show metadata update
- **1-U**: Vanity slug update
- **1-V**: Image upload pipeline (cover art + episode thumbnail)
- **1-W**: Monetisation endpoints (paywalls, wallet)
- **1-X**: Show settings page endpoints
- **1-Y**: Distribution page endpoints

**New GraphQL operations discovered:**

- Analytics: `getShowOnSpotifyStats`, `getShowOnSpotifyStatsNRT`, `getShowOverviewStatsNRT`, `getEpisodePlaysTotal`, `WebGetIndexedEpisodeList`
- Audience tab: `getShowAudienceDemographicsStats`, `getShowAudienceAllPlatformsGeoStats`
- Distribution: `getPublishedEpisodeCount`
- Episode create: `getChaptersEligibility`, `createEpisodeSmartlink`, `getEverboardingModal`, `getLatestCommentsForShow`

**Comment management — live-action capture:**

A listener account posted a comment on the test show. The creator account
then performed real UI operations: approve, reply, delete, pin, unpin,
block — all captured via the interceptor.

Confirmed mutations:
- `publishCommentByCommentUri` (approve)
- `deleteCommentByCommentUri` (delete, with `filter` field)
- `createCommentReplyByCommentUri` (creator reply)
- `markCommentAsRead` (auto-fires on approve / reply)
- `pinComment` / `unPinComment`
- `blockUserForShow`
- `updateThreadCreatorLastSeen`

Confirmed queries:
- `getPinnedCommentForEpisode`
- `GetCommentReplies`
- `getEpisodeData`

Confirmed absence:
- **Un-approve (revert to pending review)**: no such UI action or API call exists in the S4C interface.

**Media upload pipeline — confirmed:**

- Audio files use `uploadType: "default"` (not `"audio"`)
- Video files use `uploadType: "video"` with `isExtractedFromVideo: true`
- GCS ETag must be stripped of surrounding double-quotes before use in `parts`

**Known limitations noted:**

- Transcript editing mutation: unavailable on the test account (feature disabled)
- Chapter create/update/delete mutations: could not be reached (test show ineligible)

---

## Coverage Summary (as of 2026-12-09)

| Category | Count |
|----------|-------|
| anchor.fm REST sections | 26 lettered sections (1-A to 1-Z) plus the media upload flow (6-A to 6-D); several sections group more than one endpoint |
| GraphQL operations registered in the public bundles | 245 (185 queries, 60 mutations) — all listed in the [Operation Catalogue](operations.md) |
| GraphQL operations described in detail | about 60, on the [GraphQL API](graphql.md) page |
