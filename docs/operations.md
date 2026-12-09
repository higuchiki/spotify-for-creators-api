# Operation Catalogue

Every GraphQL operation registered by the Spotify for Creators web app,
extracted from the three public JavaScript bundles on **2026-12-09**
(245 operations: 185 queries, 60 mutations). No login is needed to reproduce
this list — see [GraphQL API → Where the hashes come from](graphql.md#where-the-hashes-come-from).

!!! info "How to use this page"
    - An operation listed here can be called as a persisted query with its
      `operationName`, its hash, and the variables shown.
    - `!` marks a required variable. Types such as `ShowUri` and `EpisodeUri`
      are string scalars (`"spotify:show:…"`, `"spotify:episode:…"`).
    - Hashes are deliberately **not** listed: they rotate with web-app
      releases. Get the current ones with `python tools/s4c_pq.py hashes`.
    - To read the full document of one operation:
      `python tools/s4c_pq.py show <operationName>`.
    - Regenerate this table with `python tools/s4c_pq.py catalogue`.

!!! warning "Listed does not mean tested"
    Presence in a bundle proves the operation is registered, not that it has
    been executed by the authors. Operations that were actually exercised are
    described on the [GraphQL API](graphql.md) page. Treat every mutation
    here as unverified and try it on a disposable show first.

When the same operation name appears in more than one bundle it is listed
once, under the first bundle in the order analytics → interactivity →
dashboard.

---

## Analytics bundle

Entry page `https://creators.spotify.com/analytics/show` → `microfrontend-analytics-cdn.spotifycdn.com/analytics/_next/static/chunks/pages/_app-*.js`. Operations prefixed `getOrg…` belong to the organisation (network) view. 101 operations.

| Operation | Type | Variables |
|---|---|---|
| `generateAnalyticsInsight` | mutation | `$generateInsightRequest: GenerateInsightRequestInput!` |
| `getAnalyticsInsight` | query | `$showUri: ShowUri!`, `$insightId: String!` |
| `getBenchmarkTimeSeries` | query | `$showUri: ShowUri!`, `$window: AnalyticsWindow!`, `$benchmarkMetricType: BenchmarkMetricType!`, `$benchmarkEpisodePool: BenchmarkEpisodePool!` |
| `getBenchmarkTotal` | query | `$showUri: ShowUri!`, `$window: AnalyticsWindow!`, `$benchmarkMetricType: BenchmarkMetricType!`, `$benchmarkEpisodePool: BenchmarkEpisodePool!` |
| `getCreatorWrappedEligibility` | query | `$showUri: ShowUri!` |
| `getEngagementStats` | query | `$showUri: ShowUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$hasComments: Boolean!` |
| `getEngagementStatsNRT` | query | `$showUri: ShowUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$includePeriodComparison: Boolean!`, `$hasComments: Boolean!` |
| `getEpisodeAllPlatformsStatsNRT` | query | `$episodeUri: EpisodeUri!` |
| `getEpisodeAllTimeConsumption` | query | `$episodeUri: EpisodeUri!` |
| `getEpisodeBenchmarkTimeSeries` | query | `$showUri: ShowUri!`, `$window: AnalyticsWindow!`, `$benchmarkMetricType: BenchmarkMetricType!`, `$benchmarkEpisodePool: BenchmarkEpisodePool!` |
| `getEpisodeBenchmarkTotal` | query | `$showUri: ShowUri!`, `$window: AnalyticsWindow!`, `$benchmarkMetricType: BenchmarkMetricType!`, `$benchmarkEpisodePool: BenchmarkEpisodePool!` |
| `getEpisodeCompletionRates` | query | `$showUri: ShowUri!` |
| `getEpisodeDiscoveryFunnelStats` | query | `$episodeUri: EpisodeUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput` |
| `getEpisodeEngagementStats` | query | `$episodeUri: EpisodeUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$hasComments: Boolean!` |
| `getEpisodeEngagementStatsNRT` | query | `$episodeUri: EpisodeUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$hasComments: Boolean!` |
| `getEpisodeHeader` | query | `$episodeUri: EpisodeUri!` |
| `getEpisodeImpressions` | query | `$episodeUri: EpisodeUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$skipTotal: Boolean!` |
| `getEpisodeImpressionsFaceted` | query | `$episodeUri: EpisodeUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput` |
| `getEpisodeMetadata` | query | `$episodeUri: EpisodeUri!` |
| `getEpisodePerformanceAllTime` | query | `$episodeUri: EpisodeUri!` |
| `getEpisodePerformanceStats` | query | `$episodeUri: EpisodeUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$includeCombined: Boolean!`, `$includeSpotify: Boolean!`, `$includeOffPlatform: Boolean!` |
| `getEpisodePerformanceStatsNRT` | query | `$episodeUri: EpisodeUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$includeOffPlatform: Boolean!` |
| `getEpisodePlaysByAge` | query | `$episodeUri: EpisodeUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput` |
| `getEpisodePlaysByGender` | query | `$episodeUri: EpisodeUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput` |
| `getEpisodePlaysByGeo` | query | `$episodeUri: EpisodeUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput` |
| `getEpisodeSmartlinksStats` | query | `$episodeUri: EpisodeUri!`, `$dateRange: AnalyticsDateRangeInput` |
| `getEpisodeStreams` | query | `$episodeUri: EpisodeUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput` |
| `getEpisodeStreamsAndDownloadsDaily` | query | `$episodeUri: EpisodeUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput` |
| `getEpisodeStreamsNRT` | query | `$episodeUri: EpisodeUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput` |
| `getEpisodeTimeSeriesByMetric` | query | `$episodeUri: EpisodeUri!`, `$metricType: EpisodeAnalyticsMetricType!`, `$window: AnalyticsWindow!`, `$aggregationType: AggregationType!`, `$customDateRange: CustomDateRangeInput` |
| `getEpisodeTotalByMetric` | query | `$episodeUri: EpisodeUri!`, `$metricType: EpisodeAnalyticsMetricType!`, `$window: AnalyticsWindow!` |
| `getEpisodeVideoConsumptionStats` | query | `$episodeUri: EpisodeUri!` |
| `getOrgAudienceGrowthStatsAdmin` | query | `$organizationUri: OrganizationUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$networkUriFilters: [String!]`, `$showUriFilters: [String!]` |
| `getOrgAudienceGrowthStatsScoped` | query | `$organizationUri: OrganizationUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$networkUriFilters: [String!]`, `$showUriFilters: [String!]` |
| `getOrgCapabilities` | query | `$organizationUri: OrganizationUri!` |
| `getOrgDiscoveryFunnelStatsAdmin` | query | `$organizationUri: OrganizationUri!`, `$window: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$networkUriFilters: [String!]!`, `$showUriFilters: [String!]!` |
| `getOrgDiscoveryFunnelStatsScoped` | query | `$organizationUri: OrganizationUri!`, `$window: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$networkUriFilters: [String!]!`, `$showUriFilters: [String!]!` |
| `getOrgEngagementStatsAdmin` | query | `$organizationUri: OrganizationUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$networkUriFilters: [String!]`, `$showUriFilters: [String!]` |
| `getOrgEngagementStatsNrtAdmin` | query | `$organizationUri: OrganizationUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$networkUriFilters: [String!]`, `$showUriFilters: [String!]` |
| `getOrgEngagementStatsNrtScoped` | query | `$organizationUri: OrganizationUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$networkUriFilters: [String!]`, `$showUriFilters: [String!]` |
| `getOrgEngagementStatsScoped` | query | `$organizationUri: OrganizationUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$networkUriFilters: [String!]`, `$showUriFilters: [String!]` |
| `getOrgFilters` | query | `$organizationUri: OrganizationUri!` |
| `getOrgForShow` | query | `$showUri: ShowUri!` |
| `getOrgImpressionsSourcesStatsAdmin` | query | `$organizationUri: OrganizationUri!`, `$window: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$networkUriFilters: [String!]!`, `$showUriFilters: [String!]!` |
| `getOrgImpressionsSourcesStatsScoped` | query | `$organizationUri: OrganizationUri!`, `$window: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$networkUriFilters: [String!]!`, `$showUriFilters: [String!]!` |
| `getOrgImpressionsTrendStatsAdmin` | query | `$organizationUri: OrganizationUri!`, `$window: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$networkUriFilters: [String!]!`, `$showUriFilters: [String!]!` |
| `getOrgImpressionsTrendStatsScoped` | query | `$organizationUri: OrganizationUri!`, `$window: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$networkUriFilters: [String!]!`, `$showUriFilters: [String!]!` |
| `getOrgPerformanceStatsAdmin` | query | `$organizationUri: OrganizationUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$networkUriFilters: [String!]`, `$showUriFilters: [String!]` |
| `getOrgPerformanceStatsNrtAdmin` | query | `$organizationUri: OrganizationUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$networkUriFilters: [String!]`, `$showUriFilters: [String!]` |
| `getOrgPerformanceStatsNrtScoped` | query | `$organizationUri: OrganizationUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$networkUriFilters: [String!]`, `$showUriFilters: [String!]` |
| `getOrgPerformanceStatsScoped` | query | `$organizationUri: OrganizationUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$networkUriFilters: [String!]`, `$showUriFilters: [String!]` |
| `getOrgPermissions` | query | `$organizationUri: OrganizationUri!` |
| `getOrgPlaysAndDownloadsByGeoAdmin` | query | `$organizationUri: OrganizationUri!`, `$window: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$metricType: OrgAnalyticsMetricType!`, `$geoParams: AnalyticsGeolocationRequestParamsInput`, `$networkUriFilters: [String!]!`, `$showUriFilters: [String!]!` |
| `getOrgPlaysAndDownloadsByGeoScoped` | query | `$organizationUri: OrganizationUri!`, `$window: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$metricType: OrgAnalyticsMetricType!`, `$geoParams: AnalyticsGeolocationRequestParamsInput`, `$networkUriFilters: [String!]!`, `$showUriFilters: [String!]!` |
| `getOrgPlaysAndDownloadsPlatformsStatsAdmin` | query | `$organizationUri: OrganizationUri!`, `$window: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$networkUriFilters: [String!]!`, `$showUriFilters: [String!]!` |
| `getOrgPlaysAndDownloadsPlatformsStatsScoped` | query | `$organizationUri: OrganizationUri!`, `$window: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$networkUriFilters: [String!]!`, `$showUriFilters: [String!]!` |
| `getOrgPlaysByAgeAdmin` | query | `$organizationUri: OrganizationUri!`, `$window: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$networkUriFilters: [String!]!`, `$showUriFilters: [String!]!` |
| `getOrgPlaysByAgeScoped` | query | `$organizationUri: OrganizationUri!`, `$window: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$networkUriFilters: [String!]!`, `$showUriFilters: [String!]!` |
| `getOrgPlaysByGenderAdmin` | query | `$organizationUri: OrganizationUri!`, `$window: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$networkUriFilters: [String!]!`, `$showUriFilters: [String!]!` |
| `getOrgPlaysByGenderScoped` | query | `$organizationUri: OrganizationUri!`, `$window: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$networkUriFilters: [String!]!`, `$showUriFilters: [String!]!` |
| `getOrgPlaysByGeoAdmin` | query | `$organizationUri: OrganizationUri!`, `$window: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$metricType: OrgAnalyticsMetricType!`, `$geoParams: AnalyticsGeolocationRequestParamsInput`, `$networkUriFilters: [String!]!`, `$showUriFilters: [String!]!` |
| `getOrgPlaysByGeoScoped` | query | `$organizationUri: OrganizationUri!`, `$window: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$metricType: OrgAnalyticsMetricType!`, `$geoParams: AnalyticsGeolocationRequestParamsInput`, `$networkUriFilters: [String!]!`, `$showUriFilters: [String!]!` |
| `getOrgTimeSeriesByMetricAdmin` | query | `$organizationUri: OrganizationUri!`, `$metricType: OrgAnalyticsMetricType!`, `$window: AnalyticsWindow!`, `$aggregationType: AggregationType!`, `$showUriFilters: [String!]!`, `$customDateRange: CustomDateRangeInput` |
| `getOrgTimeSeriesByMetricScoped` | query | `$organizationUri: OrganizationUri!`, `$metricType: OrgAnalyticsMetricType!`, `$window: AnalyticsWindow!`, `$aggregationType: AggregationType!`, `$showUriFilters: [String!]!`, `$customDateRange: CustomDateRangeInput` |
| `getOrgTopEpisodesAdmin` | query | `$organizationUri: OrganizationUri!`, `$sortMetric: OrgTopEpisodesSortMetric!`, `$window: AnalyticsWindow!`, `$limit: Int`, `$offset: Int`, `$networkUriFilters: [String!]!`, `$showUriFilters: [String!]!`, `$customDateRange: CustomDateRangeInput` |
| `getOrgTopEpisodesScoped` | query | `$organizationUri: OrganizationUri!`, `$sortMetric: OrgTopEpisodesSortMetric!`, `$window: AnalyticsWindow!`, `$limit: Int`, `$offset: Int`, `$networkUriFilters: [String!]!`, `$showUriFilters: [String!]!`, `$customDateRange: CustomDateRangeInput` |
| `getOrgTopShowsAdmin` | query | `$organizationUri: OrganizationUri!`, `$sortMetric: OrgTopShowsSortMetric!`, `$window: AnalyticsWindow!`, `$limit: Int`, `$offset: Int`, `$networkUriFilters: [String!]!`, `$showUriFilters: [String!]!`, `$customDateRange: CustomDateRangeInput`, `$finalizedDataOnly: Boolean` |
| `getOrgTopShowsScoped` | query | `$organizationUri: OrganizationUri!`, `$sortMetric: OrgTopShowsSortMetric!`, `$window: AnalyticsWindow!`, `$limit: Int`, `$offset: Int`, `$networkUriFilters: [String!]!`, `$showUriFilters: [String!]!`, `$customDateRange: CustomDateRangeInput`, `$finalizedDataOnly: Boolean` |
| `getOrgTopShowsWithDiscoveryFunnelAdmin` | query | `$organizationUri: OrganizationUri!`, `$window: AnalyticsWindow!`, `$limit: Int`, `$offset: Int`, `$networkUriFilters: [String!]!`, `$showUriFilters: [String!]!`, `$customDateRange: CustomDateRangeInput` |
| `getOrgTopShowsWithDiscoveryFunnelScoped` | query | `$organizationUri: OrganizationUri!`, `$window: AnalyticsWindow!`, `$limit: Int`, `$offset: Int`, `$networkUriFilters: [String!]!`, `$showUriFilters: [String!]!`, `$customDateRange: CustomDateRangeInput` |
| `getOrgTotalByMetricAdmin` | query | `$organizationUri: OrganizationUri!`, `$metricType: OrgAnalyticsMetricType!`, `$window: AnalyticsWindow!`, `$showUriFilters: [String!]!`, `$customDateRange: CustomDateRangeInput` |
| `getOrgTotalByMetricScoped` | query | `$organizationUri: OrganizationUri!`, `$metricType: OrgAnalyticsMetricType!`, `$window: AnalyticsWindow!`, `$showUriFilters: [String!]!`, `$customDateRange: CustomDateRangeInput` |
| `getPerformanceStats` | query | `$showUri: ShowUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$includeOffPlatform: Boolean!` |
| `getPerformanceStatsNRT` | query | `$showUri: ShowUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$includePeriodComparison: Boolean!`, `$includeOffPlatform: Boolean!` |
| `getPermissionsForShow` | query | `$showUri: ShowUri!` |
| `getPublishedEpisodes` | query | `$showUri: ShowUri!`, `$publishedAfter: DateTime`, `$publishedBefore: DateTime` |
| `getShowAllPlatformsStats` | query | `$showUri: ShowUri!` |
| `getShowAllPlatformsStatsNRT` | query | `$showUri: ShowUri!` |
| `getShowDiscoveryFunnelStats` | query | `$showUri: ShowUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput` |
| `getShowEpisodesByMetric` | query | `$showUri: ShowUri!`, `$metricType: EpisodeAnalyticsMetricType!`, `$window: AnalyticsWindow!`, `$pageSize: Int!`, `$currentPage: Int!`, `$sortBy: CoreSortField`, `$sortOrder: CoreSortOrder`, `$search: String`, `$contentTypes: [CoreContentType!]` |
| `getShowImpressionsSourcesStats` | query | `$showUri: ShowUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput` |
| `getShowImpressionsTrendStats` | query | `$showUri: ShowUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput` |
| `getShowMetadata` | query | `$showUri: ShowUri!` |
| `getShowPlaysAndDownloadsByGeo` | query | `$showUri: ShowUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$metricType: ShowAnalyticsMetricType!`, `$geoParams: AnalyticsGeolocationRequestParamsInput` |
| `getShowPlaysAndDownloadsPlatformsStats` | query | `$showUri: ShowUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput` |
| `getShowPlaysByAge` | query | `$showUri: ShowUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput` |
| `getShowPlaysByGender` | query | `$showUri: ShowUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput` |
| `getShowPlaysByGeo` | query | `$showUri: ShowUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput`, `$metricType: ShowAnalyticsMetricType!`, `$geoParams: AnalyticsGeolocationRequestParamsInput` |
| `getShowRetention` | query | `$showUri: ShowUri!`, `$dateRangeWindow: AnalyticsWindow!` |
| `getShowSegmentedAudience` | query | `$showUri: ShowUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput` |
| `getShowSegmentedAudienceTotal` | query | `$showUri: ShowUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput` |
| `getShowSmartlinksStats` | query | `$showUri: ShowUri!`, `$dateRange: AnalyticsDateRangeInput` |
| `getShowStreams` | query | `$showUri: ShowUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput` |
| `getShowStreamsAndDownloadsDaily` | query | `$showUri: ShowUri!`, `$aggregationType: AggregationType!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput` |
| `getShowStreamsNRT` | query | `$showUri: ShowUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput` |
| `getShowTopClips` | query | `$showUri: ShowUri!` |
| `getShowTopEpisodesByImpressions` | query | `$showUri: ShowUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput` |
| `getShowTopEpisodesByMetric` | query | `$showUri: ShowUri!`, `$metricType: EpisodeAnalyticsMetricType!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput` |
| `getShowsForUser` | query | — |
| `hasVideoEpisodes` | query | `$showUri: ShowUri!` |
| `submitAnalyticsInsightFeedback` | mutation | `$submitAnalyticsInsightFeedbackRequest: SubmitAnalyticsInsightFeedbackRequestInput!` |

---

## Interactivity bundle (comments, polls)

Entry page `https://creators.spotify.com/interactivity/show` → `microfrontend-interactivity-cdn.spotifycdn.com/interactivity/_next/static/chunks/<number>-*.js`. 35 operations.

| Operation | Type | Variables |
|---|---|---|
| `GetCommentOrReply` | query | `$commentUri: CommentUri!` |
| `GetCommentReplies` | query | `$episodeUri: EpisodeUri!`, `$parentCommentUri: String!`, `$primaryFilters: [ListCommentPrimaryFilter!]!`, `$pageToken: String`, `$pageSize: Int` |
| `GetCurrentMembership` | query | `$showUri: ShowUri!` |
| `WebGetUser` | query | — |
| `blockUserForShow` | mutation | `$showUri: ShowUri!`, `$username: String!` |
| `commentReactByCommentUri` | mutation | `$commentUri: CommentUri!`, `$reaction: Reaction!` |
| `createCommentReplyByCommentUri` | mutation | `$parentCommentUri: CommentUri!`, `$replyStr: String!` |
| `createPollForEpisode` | mutation | `$episodeUri: EpisodeUri!`, `$question: String!`, `$openingDate: Long!`, `$closingDate: Long!`, `$type: PollType!`, `$options: [NewPollOptionInput!]!` |
| `createTopLevelComment` | mutation | `$episodeUri: EpisodeUri!`, `$commentStr: String!` |
| `deleteCommentByCommentUri` | mutation | `$commentUri: CommentUri!`, `$filter: DeleteCommentFilter!` |
| `deletePollForEpisode` | mutation | `$episodeUri: EpisodeUri!` |
| `getCommentSummariesByShow` | query | `$showUri: ShowUri!`, `$pageToken: String!`, `$pageSize: Int!` |
| `getCommentsAcrossEpisodes` | query | `$showUri: ShowUri!`, `$primaryFilters: [ListCommentPrimaryFilter!]!`, `$commentTypeFilters: [ListCommentTypeFilter!]!`, `$secondaryFilters: [ListCommentSecondaryFilter!]!`, `$repliesFilter: [ListCommentPrimaryFilter!]!`, `$pageSize: Int!`, `$pageToken: String!` |
| `getCommentsForEpisode` | query | `$episodeUri: EpisodeUri!`, `$primaryFilters: [ListCommentPrimaryFilter!]!`, `$commentTypesFilters: [ListCommentTypeFilter!]!`, `$secondaryFilters: [ListCommentSecondaryFilter!]!`, `$repliesFilter: [ListCommentPrimaryFilter!]!`, `$pageSize: Int!`, `$pageToken: String` |
| `getCommentsSummaryForEpisode` | query | `$episodeUri: EpisodeUri!` |
| `getEpisodeData` | query | `$episodeUri: EpisodeUri!`, `$primaryFilter: [ListCommentPrimaryFilter!]!`, `$typeFilter: [ListCommentTypeFilter!]!` |
| `getEpisodesForShow` | query | `$showUri: ShowUri!`, `$pageSize: Int!`, `$pageToken: String` |
| `getEpisodesWithInfiniteScroll` | query | `$showUri: ShowUri!`, `$pageSize: Int!`, `$pageToken: String` |
| `getEpisodesWithSearch` | query | `$showUri: ShowUri!`, `$search: String`, `$currentPage: Int` |
| `getPinnedCommentForEpisode` | query | `$episodeUri: EpisodeUri!`, `$primaryFilters: [ListCommentPrimaryFilter!]!`, `$commentTypesFilters: [ListCommentTypeFilter!]!`, `$pageSize: Int!`, `$pageToken: String` |
| `getPollForEpisode` | query | `$episodeUri: EpisodeUri!` |
| `getReactionsListForComment` | query | `$commentUri: CommentUri!`, `$reactionType: Reaction!`, `$pageSize: Int!`, `$pageToken: String` |
| `getShowData` | query | `$showUri: ShowUri!`, `$moderationSignal: ModerationSignal!` |
| `getTranslatedComment` | query | `$commentUri: CommentUri!`, `$targetLanguageCode: String!` |
| `markAllEpisodesAsRead` | mutation | `$showUri: ShowUri!`, `$primaryFilters: [ListCommentPrimaryFilter!]!` |
| `markCommentAsRead` | mutation | `$commentUri: CommentUri!` |
| `markCommentSummariesAsSeen` | mutation | `$showUri: ShowUri!` |
| `markEpisodeAsRead` | mutation | `$episodeUri: EpisodeUri!`, `$primaryFilters: [ListCommentPrimaryFilter!]!` |
| `markShowCommentsAsRead` | mutation | `$showUri: ShowUri!` |
| `pinComment` | mutation | `$commentUri: CommentUri!` |
| `publishCommentByCommentUri` | mutation | `$commentUri: CommentUri!` |
| `unPinComment` | mutation | `$commentUri: CommentUri!` |
| `unblockUserForShow` | mutation | `$showUri: ShowUri!`, `$username: String!` |
| `unreactToComment` | mutation | `$commentUri: CommentUri!`, `$reaction: Reaction!` |
| `updateThreadCreatorLastSeen` | mutation | `$parentCommentUri: CommentUri!`, `$primaryFilters: [ListCommentPrimaryFilter!]!` |

---

## Dashboard bundle (episode editor, settings, monetisation)

Entry page `https://creators.spotify.com/pod/dashboard/home` → `d1rx8vrt2hn1hc.cloudfront.net/builds/bundle-*.js`. 109 operations.

| Operation | Type | Variables |
|---|---|---|
| `CreateEpisodeCrossContentLink` | mutation | `$episodeUri: EpisodeUri!`, `$entityUri: String!` |
| `CreateSasSponsorship` | mutation | `$request: CreateSasSponsorshipRequestInput!` |
| `CreateSponsorship` | mutation | `$showUri: ShowUri!`, `$sponsorship: SponsorshipInputInput`, `$sponsor: SponsorInputInput`, `$sponsorId: String` |
| `DeleteEpisodeCrossContentLink` | mutation | `$linkId: String!`, `$episodeUri: EpisodeUri!` |
| `GetEarlyAccessDefaults` | query | `$showUri: ShowUri!` |
| `GetEpisodeMembershipConfiguration` | query | `$episodeUri: EpisodeUri!` |
| `GetEpisodeMembershipConfigurationsForPage` | query | `$showUri: ShowUri!`, `$currentPage: Int!`, `$pageSize: Int!`, `$search: String!`, `$sortBy: CoreSortField!`, `$sortOrder: CoreSortOrder!`, `$statuses: [CoreEpisodeStatus!]!`, `$contentTypes: [CoreContentType!]` |
| `GetMonetizationEligibility` | query | `$showUri: ShowUri!`, `$product: MonetizationProductV3!` |
| `GetPaidPodcastBannerByShowUri` | query | `$showUri: ShowUri!` |
| `GetSellerProfileCountry` | query | — |
| `InitializeSpotifyPayoutsShowOwnerSellerInfo` | mutation | `$showUri: ShowUri!`, `$sellerType: SellerType!`, `$countryCode: String!` |
| `MonetizationSppSnapshot` | query | `$showUri: ShowUri!` |
| `UpdateEpisodeMembershipConfiguration` | mutation | `$benefit: EpisodeMembershipBenefit`, `$episodeUri: EpisodeUri!`, `$membershipTierUris: [String!]!`, `$membershipUri: String!`, `$earlyAccess: EarlyAccessInput` |
| `UpdateSasSponsorship` | mutation | `$request: UpdateSasSponsorshipRequestInput!` |
| `UpdateSponsorship` | mutation | `$uri: SponsorshipUri!`, `$sponsorship: SponsorshipUpdateInputInput`, `$targetUpdate: UpdateTargetInputInput` |
| `WebGetIndexedEpisodeList` | query | `$showUri: ShowUri!`, `$pageSize: Int!`, `$currentPage: Int!`, `$sortOrder: SortOrder`, `$sortBy: Field`, `$search: String`, `$filter: FilterType`, `$includeMembershipTiers: Boolean!`, `$analyticsWindow: AnalyticsWindow`, `$customDateRange: CustomDateRangeInput` |
| `WebGetNetworkPermissions` | query | `$networkUri: NetworkUri!`, `$permissions: [PermissionKind!]!` |
| `WebGetOrganizationHierarchy` | query | `$organizationUri: OrganizationUri!` |
| `WebGetOrganizationPermissions` | query | `$organizationUri: OrganizationUri!`, `$permissions: [PermissionKind!]!` |
| `WebGetUserOrganizations` | query | — |
| `WebGetUserShows` | query | — |
| `WebGetUserShowsWithMetadata` | query | — |
| `WebMoveShowOrganization` | mutation | `$moveShowOrganizationRequest: MoveShowOrganizationRequestInput!` |
| `addEpisodeMembershipTier` | mutation | `$episodeUri: EpisodeUri!`, `$membershipUri: String!`, `$membershipTierUri: String!` |
| `createAdBreaksForEpisode` | mutation | `$episodeUri: EpisodeUri!` |
| `createBlockedWords` | mutation | `$showUri: ShowUri!`, `$blockedWord: [String!]!` |
| `createEpisodeSmartlink` | mutation | `$episodeUri: EpisodeUri!`, `$name: String!`, `$isAutoGenerated: Boolean` |
| `createPaidPodcastBanner` | mutation | `$showUri: String!`, `$paidShowUri: String!` |
| `createShowSmartlink` | mutation | `$showUri: ShowUri!`, `$name: String!`, `$isAutoGenerated: Boolean` |
| `deleteBlockedWord` | mutation | `$showUri: ShowUri!`, `$blockedWord: String!` |
| `deleteClip` | mutation | `$clipUri: ExpressionUri!` |
| `deletePaidPodcastBanner` | mutation | `$showUri: String!` |
| `experimental_s4cGetSignedUploadUrls` | mutation | `$episodeUri: EpisodeUri!`, `$mimeType: String!`, `$chunkCount: Int!`, `$mediaType: MediaType!`, `$fileName: String!`, `$uploadOrigin: String!` |
| `getAdBreakStrategyForShow` | query | `$showUri: ShowUri!` |
| `getAdBreaksForEpisode` | query | `$episodeUri: EpisodeUri!`, `$isSponsorshipsEnabled: Boolean!` |
| `getBannerEligibleShows` | query | — |
| `getBlockedUsersForShow` | query | `$showUri: ShowUri!` |
| `getChaptersEligibility` | query | `$showUri: ShowUri!` |
| `getCommentsOnForEpisode` | query | `$episodeUri: EpisodeUri!` |
| `getCrossContentLinksByEpisodeUri` | query | `$episodeUri: EpisodeUri!` |
| `getCusMediaUploadStatus` | query | `$episodeUri: EpisodeUri!`, `$getMediaUploadRequest: GetMediaUploadRequestInput!` |
| `getEarningsChart` | query | `$showUri: ShowUri!`, `$range: String!`, `$monetizationProduct: MonetizationProduct!` |
| `getEarningsChartRanges` | query | `$showUri: ShowUri!`, `$monetizationProduct: MonetizationProduct!` |
| `getEpisodeAssetDownloadUrl` | query | `$episodeUri: EpisodeUri!` |
| `getEpisodeChapters` | query | `$episodeUri: EpisodeUri!` |
| `getEpisodeChaptersOptIn` | query | `$episodeUri: EpisodeUri!` |
| `getEpisodeClipDialogs` | query | `$episodeUri: EpisodeUri!` |
| `getEpisodeClips` | query | `$episodeUri: EpisodeUri!` |
| `getEpisodeClipsAnalytics` | query | `$episodeUri: EpisodeUri!`, `$showUri: String` |
| `getEpisodeContentMediaUrls` | query | `$episodeUri: EpisodeUri!` |
| `getEpisodeMembershipTiers` | query | `$episodeUri: EpisodeUri!` |
| `getEpisodePlaysTotal` | query | `$episodeUri: EpisodeUri!`, `$dateRangeWindow: AnalyticsWindow!`, `$customDateRange: CustomDateRangeInput` |
| `getEpisodePreviews` | query | `$episodeUri: EpisodeUri!` |
| `getEpisodeSmartlinks` | query | `$episodeUri: EpisodeUri!` |
| `getEpisodeThumbnail` | query | `$episodeUri: EpisodeUri!` |
| `getEpisodeThumbnailImageSpecs` | query | `$episodeUri: EpisodeUri!` |
| `getEpisodeTranscript` | query | `$episodeUri: EpisodeUri!` |
| `getEpisodeTranscriptAvailability` | query | `$episodeUri: EpisodeUri!` |
| `getEpisodeTranscriptKnownKeywords` | query | `$episodeUri: EpisodeUri!` |
| `getEpisodeTranscriptsOptIn` | query | `$episodeUri: EpisodeUri!` |
| `getEverboardingModal` | query | `$showUri: ShowUri!` |
| `getFeatureEligibility` | query | `$showUri: ShowUri!` |
| `getGuestsByEpisodeUri` | query | `$episodeUri: EpisodeUri!` |
| `getLatestCommentsForShow` | query | `$showUri: ShowUri!`, `$primaryFilters: [ListCommentPrimaryFilter!]!`, `$typeFilters: [ListCommentTypeFilter!]!`, `$showCommentsPageSize: Int!` |
| `getLifecycleStates` | query | `$showUri: ShowUri!` |
| `getMembershipTierOptionsForShow` | query | `$showUri: ShowUri!` |
| `getPayoutIssues` | query | `$showUri: ShowUri!` |
| `getPendingAdBreaksForEpisode` | query | `$episodeUri: EpisodeUri!` |
| `getPublishedEpisodeCount` | query | `$showUri: ShowUri!` |
| `getSasSponsorshipTargets` | query | `$sponsorshipUri: SponsorshipUri!`, `$pageToken: String!` |
| `getShowBannerData` | query | `$showUri: ShowUri!` |
| `getShowChapterHooksOptIn` | query | `$showUri: ShowUri!` |
| `getShowChaptersOptIn` | query | `$showUri: ShowUri!` |
| `getShowCoverArt` | query | `$showUri: ShowUri!` |
| `getShowOverviewStatsNRT` | query | `$showUri: ShowUri!` |
| `getShowPreviewsOptIn` | query | `$showUri: ShowUri!` |
| `getShowSmartlinks` | query | `$showUri: ShowUri!` |
| `getShowTopEpisodes` | query | `$showUri: ShowUri!` |
| `getShowTranscriptRSSDistributionStatus` | query | `$showUri: ShowUri!` |
| `getShowTranscriptsOptIn` | query | `$showUri: ShowUri!` |
| `getShowTranslationsSetting` | query | `$showUri: ShowUri!` |
| `getThumbnailSignedUrl` | mutation | `$contentType: String!`, `$episodeUri: String`, `$episodeUriV2: EpisodeUri!`, `$fileName: String`, `$platformType: PlatformType!`, `$thumbnailType: ThumbnailType!` |
| `getTopicsByEpisodeUri` | query | `$episodeUri: EpisodeUri!` |
| `getUserMetadata` | query | — |
| `getUserPayoutsTaxStatus` | query | — |
| `listAdvertiserCategories` | query | — |
| `listSasSponsorships` | query | `$showUri: ShowUri!`, `$pageSize: Int!`, `$pageToken: String!`, `$filter: SasSponsorshipFilterInput` |
| `listSponsorships` | query | `$showUri: ShowUri!`, `$filter: ListSponsorshipsFilterInput` |
| `monetizationUpdateAdBreakStrategy` | mutation | `$showUri: ShowUri!`, `$preset: AdBreakStrategyPreset!`, `$custom: AdBreakStrategyInput` |
| `removeEpisodeMembershipTier` | mutation | `$episodeUri: EpisodeUri!`, `$membershipUri: String!`, `$membershipTierUri: String!` |
| `searchTopHits` | query | `$query: String!`, `$limit: Int!` |
| `updateAdBreaksForEpisode` | mutation | `$episodeUri: EpisodeUri!`, `$adBreaks: [AdBreakInputInput!]!`, `$isSponsorshipsEnabled: Boolean!`, `$sponsorshipCuepointsToCreate: [NewSponsorshipCuepointInputInput!]`, `$sponsorshipCuepointsToModify: [SponsorshipCuepointInput!]` |
| `updateCommentsOnForEpisode` | mutation | `$episodeUri: EpisodeUri!`, `$isEnabled: Boolean!` |
| `updateEpisodeChapters` | mutation | `$episodeUri: EpisodeUri!`, `$chapters: [ChapterInput!]!` |
| `updateEpisodeChaptersOptIn` | mutation | `$episodeUri: EpisodeUri!`, `$mlChaptersSetting: MLChaptersSetting!` |
| `updateEpisodeGuests` | mutation | `$episodeUri: EpisodeUri!`, `$activeGuests: [GuestInput!]!`, `$archivedGuests: [GuestInput!]!` |
| `updateEpisodePreviewsOptIn` | mutation | `$episodeUri: EpisodeUri!`, `$previewsSetting: PreviewsSetting!` |
| `updateEpisodeTopics` | mutation | `$episodeUri: EpisodeUri!`, `$activeTopics: [TopicInput!]!`, `$archivedTopics: [TopicInput!]!` |
| `updateEpisodeTranscriptKnownKeywords` | mutation | `$updateEpisodeTranscriptKnownKeywordsRequest: UpdateEpisodeTranscriptKnownKeywordsRequestInput` |
| `updateEpisodeTranscriptsOptIn` | mutation | `$episodeUri: EpisodeUri!`, `$transcriptReadAlongSetting: TranscriptReadAlongSetting!` |
| `updateIsCommentsEnabledForShowByShowUri` | mutation | `$showUri: ShowUri!`, `$isEnabled: Boolean!` |
| `updateModerationPolicy` | mutation | `$showUri: ShowUri!`, `$moderationSignal: ModerationSignal!`, `$moderationPolicy: ModerationPolicy!` |
| `updateShowChapterHooksOptIn` | mutation | `$showUri: ShowUri!`, `$chapterHooksSetting: ChapterHooksSettingType!` |
| `updateShowChaptersOptIn` | mutation | `$showUri: ShowUri!`, `$mlChaptersSetting: MLChaptersSetting!` |
| `updateShowPreviewsOptIn` | mutation | `$showUri: ShowUri!`, `$previewsSetting: PreviewsSetting!` |
| `updateShowTranscriptRSSDistribution` | mutation | `$showUri: ShowUri!`, `$setting: DisplayTranscriptsInRssFeedSetting!` |
| `updateShowTranscriptsOptIn` | mutation | `$showUri: ShowUri!`, `$setting: TranscriptReadAlongSetting!` |
| `updateShowTranslationsSetting` | mutation | `$showUri: ShowUri!`, `$setting: TranslationsSettingType!` |
| `uploadThumbnailComplete` | mutation | `$episodeUri: EpisodeUri!`, `$thumbnailUuid: String!` |
