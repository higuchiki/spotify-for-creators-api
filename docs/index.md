# Spotify for Creators API (Unofficial)

!!! danger "Unofficial API — Use at your own risk"
    This documentation covers **unofficial, reverse-engineered** internal APIs
    used by Spotify for Creators (formerly Anchor.fm). These APIs are
    undocumented and may change or break without notice. The authors are not affiliated
    with Spotify.

This site documents the internal HTTP and GraphQL APIs powering
[Spotify for Creators](https://creators.spotify.com) (formerly Anchor.fm),
discovered through browser traffic analysis, GraphQL schema introspection,
and JavaScript bundle AST analysis.

**Last research: 2026-12-09** · [Changelog](changelog.md)

!!! danger "API change (October 2026): GraphQL now requires persisted queries"
    Since about 2026-10-01 the GraphQL endpoint rejects raw query strings and
    schema introspection. Only operations registered by the official web app
    can be called, identified by `operationName` + `sha256Hash`. The hashes
    are published in the web app's public JavaScript bundles — see
    [GraphQL API → Request Format](graphql.md#request-format). The REST API
    is unaffected.

!!! info "Platform change (2026-06-11): Plays redefined"
    On 2026-06-11 Spotify redefined **Plays** as *30+ seconds listened = 1 play*,
    aligning with the AMP industry standard. The S4C dashboard headline metric
    switched from **Streams + Downloads** to **Plays + Downloads** (all platforms);
    the old metric was demoted to "reference" status. New features shipped
    alongside: an **Engagement tab** (consumption time, retention, completion
    rates), **benchmarks** (percentile comparison), and **audience segments**
    (core fans / new / returning). Metric semantics documented before this date
    may reflect the old definitions — see the [Changelog](changelog.md).

---

## Architecture Overview

Spotify for Creators runs on **two distinct backend systems** that are used
together:

```
Spotify for Creators (creators.spotify.com)
         │
         ├─ anchor.fm Internal REST API  (api-v5.anchor.fm)
         │    └─ Episode read/write, show settings, user state
         │       ← Still active post-Anchor acquisition. Callable with Python + requests.
         │
         ├─ GraphQL API  (creators-graph.spotify.com/v2/graph-pq)
         │    └─ Analytics, comments, polls, transcripts, chapters, etc.
         │       ← New features are migrating here.
         │       ← Persisted queries only (since Oct 2026).
         │
         ├─ Next.js Data API  (creators.spotify.com/interactivity/_next/data/)
         │    └─ SSR data fetch for the comments page
         │
         └─ spotifyconnector / generic.wg.spotify.com/podcasters/v0
              └─ Bearer token retrieval, episode list (unofficial Python library)
```

### When to use which

| Goal | Use |
|------|-----|
| Read/write episode title, description, or publish date | anchor.fm REST API |
| Create an episode, upload or replace audio/video, schedule it | anchor.fm REST API |
| List episodes including scheduled ones | anchor.fm REST API (`episodePage`) |
| Fetch analytics or comments, moderate comments, manage polls | GraphQL API (persisted queries) |
| Change the publish date of an already-published episode | Browser automation |
| Obtain a Bearer token | `spotifyconnector` library |

---

## Quick Start

```python
from spotifyconnector import SpotifyConnector
import requests

# 1. Obtain a Bearer token
connector = SpotifyConnector(
    base_url="https://generic.wg.spotify.com/podcasters/v0",
    client_id="05a1371ee5194c27860b3ff3ff3979d2",
    podcast_id="YOUR_SHOW_ID",
    sp_dc="YOUR_SP_DC",
    sp_key="",  # required arg, but ignored — sp_dc alone authenticates
)
connector._authenticate()
bearer = connector._bearer

# 2. Fetch episode overview
anchor_id = 123456789  # see ID Conversion (1-A)
r = requests.get(
    f"https://api-v5.anchor.fm/v3/episodes/{anchor_id}/overview"
    "?isMumsCompatible=true&returnWebIds=true",
    headers={"Authorization": f"Bearer {bearer}", "Accept": "application/json"},
)
print(r.json())
```

See [Authentication](auth.md) for how to obtain `sp_dc` and a Bearer token.

---

## Pages in This Documentation

| Page | Contents |
|------|---------|
| [Authentication](auth.md) | Obtaining the `sp_dc` cookie and Bearer tokens |
| [REST API](rest-api.md) | All anchor.fm REST endpoints (1-A through 1-Z, including episode delete), media upload (6-A to 6-D), recovering from a failed upload, replacing the audio of a published episode |
| [GraphQL API](graphql.md) | The persisted-query request format and where to get hashes; analytics (overview / engagement / retention / benchmarks / discovery funnel / AI insights), comments, polls |
| [Operation Catalogue](operations.md) | All 245 registered GraphQL operations with their variables, generated from the public bundles |
| [Recipes](recipes.md) | End-to-end Python implementation examples |
| [Browser Automation](browser-automation.md) | Playwright recipes for the Episode Wizard |
| [Changelog](changelog.md) | Research dates and update history |

---

## Research Methodology

Endpoints were discovered through four complementary methods:

- **Browser traffic capture** — injecting JavaScript `fetch` and `XHR` interceptors
  via DevTools, capturing live traffic, and performing real operations
  (episode create, update, delete, comment approve/delete/reply, pin, block)
  on a test show to capture mutation payloads
- **GraphQL schema introspection + live queries** against a production show
  (possible until September 2026; the endpoint no longer allows either)
- **JavaScript bundle AST analysis** — extracting the registered GraphQL
  documents and their hashes from the three public web-app bundles
  (analytics, interactivity, dashboard). This is now the only way to learn
  what the GraphQL API offers, and it needs no login
- **Production use** — the upload, scheduling, audio-replacement and
  analytics routes documented here run in the author's own publishing and
  reporting scripts, which is where most of the corrections since June 2026
  come from

Initial research: **2026-05-25 to 2026-05-26** /
Last research: **2026-12-09** (see [Changelog](changelog.md))

### How confident is each statement?

Pages mark claims with the date they were observed. As a rule of thumb:

| Marking | Meaning |
|---------|---------|
| "verified" / "measured" + date, or "confirmed" with a live source named | Observed in a live API response or browser session on that date |
| "confirmed in the bundle" / "registered" + date | Present in a public JavaScript bundle on that date — proof that the operation exists, not that it was run |
| "from the bundle", "not executed" | Known by name and variables only; the authors have not run it |
| "inferred" | A guess from naming or symmetry |

Observations dated May–July 2026 come from the original research sessions
and were not repeated for later updates unless a page says so.

Anything older than a few months may have changed — these are private APIs.

---

## Contact

Found an error or noticed an API change? Feel free to reach out on X (Twitter): [@HiguchiKi](https://x.com/HiguchiKi)
