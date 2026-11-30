# Yaay retrieval alternatives — 2026-11-30

There are alternatives: a working public-video delivery path, a live saved-library
API, an official sign-in surface at **yaay.link**, account export, and the native
app on Apple Silicon. The user-supplied Cooking share link resolves through the public API to the
requested persimmon mochi save, by `doriss_dessert`, created November 29. All
14 Cooking videos returned valid MP4 headers without login. Its linked public
profile exposes 21 boards, 86 memberships and 85 distinct saves; eight are new
to the archive inventory. This supports a scheduled partial fallback. It does
not establish access to private or unfiled saves; authenticated library access
or an account export is still needed to verify the entire library.

The public-route research led to a collector fallback; live acquisition results
are recorded separately below. Public pages were read without sign-in; no verification code was requested, app installed, account changed, private board
published, or support/Instagram message sent.

## Official routes and their limits

| Route | Evidence checked on November 30 | What remains unverified |
| --- | --- | --- |
| **Authenticated saved-library API** | The live schema exposes full saved/board enumeration, ordered additional media, media URLs and email-code authentication. [GraphQL endpoint](https://yaaytravel.com/graphql) | Actual session transport, this account's authenticated pagination/media access and renewal. Existing code is a candidate, not authenticated acceptance. |
| **Alternative web sign-in: yaay.link** | Its live anonymous homepage presents a phone-number/code sign-in form for people who message Yaay. It also directs Instagram users to request a sign-in link in their Yaay DM. This is a real login surface, unlike the retired travel-site login. [Live sign-in](https://yaay.link/) | Whether it opens this existing account's saved-video library; whether its authentication is shared with the saved-library API; whether an email-based app account is linked to the messaging identity. |
| **Account data export** | The current privacy notice, updated November 16, explicitly offers access and a portable copy through `privacy@yaaytravel.com`, with account verification and a stated one-month response window (§11). It describes saves, videos/posts, boards/collections and notes as stored information (§1), retained while an account is active (§8). [Privacy notice](https://yaaytravel.com/c/privacy) | The export format, whether actual retained MP4/image bytes are included, preservation of carousel/section order, and any supported recurring export or API access. A policy-level export offer is not a promise to supply every third-party media file. |
| **Native Yaay app on iPhone/iPad or Mac** | The official listing requires iOS/iPadOS 18+, or macOS 12+ on M1 or newer. It is an iPad app labeled not verified for macOS. The listing describes an original clip attached to each saved pin and optional public Collections/Profiles with QR sharing. [App Store](https://apps.apple.com/us/app/yaay-save-places-plan-trips/id6742421480) | Actual behavior on this Mac, persistent sign-in, a Save Video/Files control, batch export, and unattended operation. The examined description and release history do not document bulk media export or offline video downloads. Absence from those pages does not establish that the app lacks them. |
| **Existing public/share links** | The supplied Cooking board exposes all 14 reported members, including the mochi recipe. Every video returned 32 MP4 bytes with HTTP 206. The linked public profile exposes 85 saves across 21 boards. | Private/unfiled coverage, full-file validity and acquisition require separate checks. No privacy setting was changed. |
| **Original source links** | An export or authenticated saved-record response may provide enough original URLs to feed the working Instagram acquisition path. | This is an engineering inference, not a verified Yaay export feature. Original URLs cannot recover a Yaay-only saved copy when the original has changed, disappeared or differs from the retained copy. |
| **Single-video screen recording** | Apple documents recording the iPhone screen to the Photos library, with possible app restrictions. [Apple instructions](https://support.apple.com/en-ie/guide/iphone/iph52f6e1987/27/ios/27) | Yaay-specific recording behavior has not been tested. This is a last-resort way to preserve one playable reference, not the original file, metadata, hierarchy or an automatic bulk archive. |

The privacy notice's 90-day inactivity limit applies specifically to **yaay.link
sign-in sessions** (§8). It must not be presented as the lifetime or renewal
policy of the travel app's or GraphQL collector's credentials. The notice also
mentions an Android app, but this research did not establish a current official
Google Play listing; the examined official landing page links to Apple.
[Privacy notice](https://yaaytravel.com/c/privacy),
[Yaay landing page](https://yaaytravel.com/).

iPhone Mirroring should not be assumed to solve Mac automation in this user's
region: Apple's current guide says it is unavailable in the European Union.
That does not prevent testing the separately listed Apple Silicon app.
[Apple iPhone Mirroring guide](https://support.apple.com/en-gb/guide/iphone/iph505911a40/27/ios/27).

## Live page checks and stale search results

### Direct API findings

Anonymous introspection of the [production GraphQL endpoint](https://yaaytravel.com/graphql)
returned 694 types on November 30. The schema provides:

- `saved.list/updates` and `board.list/updates`, with cursors and initial-sync
  semantics; media fields include `videoUrl`, `thumbnailUrl`, `externalUrl` and
  ordered `additionalContent`.
- Public saved/board queries and share-code lookup. A share code can resolve its
  saved item; a private saved ID alone is not the public external ID.
- Email `authenticate` and `magicCode`, returning a token. Logout describes an
  `auth-session` cookie. No general refresh-session mutation was found.
- Public saved content can be presented as an embed; a field named `videoUrl`
  does not guarantee a native file for every item.

The already-indexed public example below returned an approved video from
`vdn.yaayapp.com`. Standard curl, without cookies or authorization, received
**HTTP 206, exactly 32 bytes, and an MP4 `ftyp` header**. Python urllib received
403 for the same route. This proves bounded public-media access with curl, not
full-video validity, bulk coverage or private-library access. No media URL or
session value is retained in the report.

Schema SHA-256: `ac4b9345a6c9be3582563aa47eb6878d714288fe87ac5470a98be6e2fd445e24`.

The current [API adapter](../../clients/reference-media/yaay_api.py) assumes
`Authorization: Bearer`; that transport has **not** been verified with a real
Yaay token. Its [reconnection form](../../clients/reference-media/yaay_login.py)
checks authenticated status, but does not yet prove continuity with the existing
account. Before accepting a session, establish the same account and known saved
IDs. An empty newly created account must not be mistaken for an empty old library.
These are implementation-review findings, not claims made by the provider.

### Page observations

Direct anonymous HTTP reads returned the following. These are initial-HTML
observations, not authenticated UI or JavaScript-rendered playback acceptance.

The alternate-login observation used the operator Mac's ordinary `curl --fail
--silent --show-error --location --max-time 25 https://yaay.link/`, with no
cookies, custom headers or browser profile. It returned success and 28,594 HTML
characters. The web-reading tool could not open that URL, and an independent
Python urllib request received HTTP 403. Client-specific reachability therefore
remains a limitation; the curl result is not authenticated browser acceptance.

| Official URL | Observed result |
| --- | --- |
| [yaaytravel.com/login](https://yaaytravel.com/login) | App-only message; no video element or MP4 reference. |
| [yaay.link](https://yaay.link/) | Phone/code login and Instagram-DM sign-in-link guidance. Nothing was submitted. |
| [Public legacy explore example](https://yaaytravel.com/explore/list/?contentIds=019661d7-6225-7c42-8cbe-4691d3881d03&selected=019661d7-6225-7c42-8cbe-4691d3881d03&showSelectedItem=true) | App-only message. This content ID came from an indexed public page, not private account storage or enumeration. |
| [Advertised public creator example](https://yaaytravel.com/traveler/n/claudia.1122.ugc) | Public navigation shell; no video element or MP4 reference in initial HTML. This does not rule out subsequent API rendering. |
| [Traveler directory](https://yaaytravel.com/travelers) | Public creator-directory shell. Its cached search result contained substantially more profile content than the direct HTML read. |

Search results still returned a July 2025 privacy/terms version and the old
email-login description. Directly opened first-party policy pages instead carry
November 16/12, 2026 update dates. Treat the live policy and login surfaces as
current evidence; do not infer an operational login from an older search snippet.
[Current privacy](https://yaaytravel.com/c/privacy),
[current terms](https://yaaytravel.com/c/terms-and-conditions).

## User-supplied Cooking link and collector fallback

`share.expandShortLink` resolves the supplied link to a public board route with
board/profile identifiers. The public board returns 14 members in two sections;
the profile returns 21 boards with 86 memberships and 85 distinct saved IDs.
The user link and expanded identifiers are not included in Git.

The mochi item's Persian caption begins with the equivalent of “persimmon
mochi”; its author is `doriss_dessert` and native save time is
`2026-11-29 13:25:25` (API does not specify a timezone). English keyword search
alone missed it. It was absent from the prior archive inventory. An anonymous
request through the collector's actual Playwright request stack returned HTTP
206 and a valid 32-byte MP4 header. All fourteen Cooking media URLs also passed
the bounded curl check. These checks by themselves do not prove complete files.

Compared with the actual vault catalog, 77 of the 85 public saves were already
known, eight were new, and 623 of the 700 historical native IDs were absent from
this public surface. An earlier comparison against the last failed local scan
found zero prior IDs; that empty failed scan is not the historical inventory.
The catalog is the comparison baseline.

The collector adds an optional private `yaay_share_url` setting, preserved by
reinstallation. When normal Yaay authentication is unavailable, it resolves that
link and reads the visible profile plus the explicitly shared board. It reuses
native saved IDs, section order, memberships, media manifests and the existing
immutable acquisition/upload/publish flow. Media transport URLs remain in memory.

Every shared scan stays **partial**. It cannot retire old memberships, overwrite
All saved/Unfiled ordering, advance full-library success or claim private coverage.
The status message names the remaining private/unfiled gap. Fresh media URLs are
obtained for subsequent automatic batches despite that warning. Once visible
work drains, the existing hourly source retry applies. No board visibility or
account settings are changed, and a shared route requires no persistent login.

Local verification before installation: 56 Python client checks and 23 Node
display checks passed. The first sandboxed Python run could not bind the loopback
socket for two existing login tests; rerunning with loopback access passed all
56. No change was needed for those tests.

## Practical next checks

1. **Use the verified shared-board route in the automatic collector.** The
   supplied link identifies the requested recipe. Public profile discovery
   finds eight previously unknown saves; run normal scheduled acquisition and
   compare native receipts, files and display entries before claiming recovery.
2. **Test a normal authenticated route against one known saved video.** The native
   app is the clearest way to establish whether the mochi reference still exists
   and plays. The newly found web login is another candidate, but first confirm
   that it leads to the same saved library, rather than only messaging trips and
   plans. An authenticated test should record native item ID, collection, full
   duration, member count and any offered export/original-link action.
3. **Use the account export as the documented bulk-recovery fallback.** Request
   the fields below and ask explicitly about saved media bytes and repeatable
   access. Retain the response and compare every exported identity/membership to
   the archive before claiming completeness.
4. **For ongoing collection, validate the authenticated API candidate separately.**
   Public schema fields or a functioning login form alone do not prove access to
   this account, complete pagination, current media URLs or session renewal.
5. **Use original links or recording only for identified gaps.** Label a newly
   downloaded original or a screen recording according to its actual provenance;
   do not silently substitute either for a distinct retained Yaay copy.

The current terms permit personal downloading of content properly accessed (§3)
but also restrict automated extraction and unauthorized scripts (§9). A supported
export or explicitly supported integration is therefore the stronger long-term
contract than relying on an undocumented endpoint. This report does not resolve
the contractual applicability of a particular implementation.
[Yaay terms](https://yaaytravel.com/c/terms-and-conditions).

## Proposed export/support request — not sent

> Please provide a portable export of my Yaay saved library: native saved-item
> IDs, original URLs, titles/descriptions, boards and sections, membership and
> ordering information, notes and timestamps. Please include each retained
> video/image file or an authenticated download manifest, including saved copies
> whose original Instagram/TikTok post is unavailable. Please clarify whether
> download URLs expire, whether carousel order is preserved, and whether you
> support recurring read-only synchronization. This is an access/export request,
> not an account-deletion request.

Send through the account holder's normal email or in-app support only after the
user instructs sending. Use an account identifier privately; no password or
verification code belongs in the research report or chat.

## What is already recoverable locally

The private [November 29–30 archive audit](2026-11-29-reference-collector-recovery.md)
contains 700 historical Yaay saved records, representing 694 distinct Instagram
post URLs. **All 694 already have canonical archive receipts**, covering 1,501
distinct media objects. Receipt provenance is explicitly Yaay for ten posts,
Instagram for nine, and unspecified in 675 older receipts; do not label all of
them original-source downloads.

This explains the apparent contradiction between archived posts and 683 pending
Yaay versions: the queue requires separate proof for the retained native copy.
It does not mean 683 whole posts have no stored media. New saves after the last
complete Yaay inventory, such as the requested recipe, still require discovery.
The earlier [20-image-versus-two-image case](2026-11-04-reference-archive-audit.md#missing-yaay-saved-variant-despite-completion)
demonstrates why re-fetching original links alone cannot certify Yaay copies.

## Remaining verification gaps

- No account export was requested or received.
- No native app was installed or driven; Mac compatibility is store metadata.
- Neither alternate web login nor custom email-code login was authenticated.
- Public pages were not proof of bulk access or of private library disclosure.
- No statement here guarantees permanent login, offline-cache completeness,
  preserved original video quality, or a documented public developer API.

Public schema and sanitized probe evidence are retained outside Git at
`/Users/rafael/Library/Application Support/dothomelab-references/reconciliation/20261130-yaay-research/`.
They are operator-owned research evidence for the pending authenticated test;
retain until Yaay recovery is accepted. The Obsidian plugin requires no change for this fallback. The first scheduled
run exposed a second cause of missing native receipts: ten public saves,
including the mochi video, have Yaay state `unsupported_content` despite explicit
readable video URLs. The prior archive queued only saves marked `ready`.

The correction retains the source state and records a separate boolean for
explicit media URLs. A cover image alone, or an additional video with only a
thumbnail, does not set that flag. The archive and reconciliation check now
accept either normal ready state or a complete explicit media manifest as an
acquisition candidate. They still require actual downloaded files, media-kind
validation and ordered receipts before marking it archived. No schema change,
manual completion or relabeling of Yaay's source state is involved.

Verification for this follow-up: 57 client Python checks and 33 archive/transcript
Python checks pass. The prior 23 Node checks cover the unchanged display model.
Collector/endpoint revisions and final scheduled acquisition results follow below.


## Scheduled retry and catalog follow-up

The first scheduled batch completed 48 acquisitions without failure. Subsequent
scheduled work reached 84 of 85 shared native receipts, including the mochi
video. One later upload was interrupted by `BrokenPipeError`; a remaining local
temporary member and prior archive receipts were retained. A subsequent source
status/pending read worked. The interruption's external cause is not established.

The existing generic acquisition delay postponed that connection failure for two
hours. Connection interruptions now use a 60-second initial retry, increasing to
a 15-minute cap; existing stored connection failures are converted once to that
schedule. Source/download-validation failures retain their prior policy. A new
collector release with a configured share link requests an immediate scheduled
source check without forcing a new Instagram inventory.

The real catalog read took 50.25 seconds on the host and 51.08 seconds through
the restricted SSH endpoint. Query plans scanned source/membership tables for
each of 3,428 assets. Three lookup indexes and explicit stable result ordering
address that repeated work. An in-memory copy of 9,378 relevant real rows produced
identical results for 20 recent assets: 0.1403 seconds before indexing and 0.0006
after. This was a read-only source test; it is not the final live timing. The
indexes add no media, receipt, or inventory data migration. Their presence is
compatible with a code rollback.
