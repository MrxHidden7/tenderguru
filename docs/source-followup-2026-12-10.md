# Tender source follow-up, 10 December 2026

This report describes an isolated development run. It does not change the live AWS catalogue or establish statewide completeness.

94 published procurement routes from the earlier official-source access audit are now used directly instead of rediscovering each site from its homepage. Each route retains its observation and evidence URL. Kolkata now uses the official Collectorate notices page. Sources keep their existing integration status until extraction receives separate acceptance.

## Bounded live sample

| Source | Listing pages | Indexed notices | Candidate documents | Result |
| --- | ---: | ---: | ---: | --- |
| Kolkata | 1 | 0 | 4 | partial |
| Urban Development and Municipal Affairs | 1 | 562 | 3602 | partial |
| Tourism | 1 | 0 | 0 | connector_required |
| Bidhannagar Municipal Corporation | 1 | 0 | 0 | partial |
| HIDCO | 0 | 0 | 0 | fetch_error |
| WBSETCL | 1 | 0 | 852 | partial |
| WB Medical Services Corporation | 0 | 0 | 0 | response_too_large |
| Kalyani University | 1 | 0 | 7 | partial |

The 562 indexed UDMA notices comprise **15 open by their published date ranges** (submission times were not extracted), 546 closed and one cancellation. The combined sample discovered 4,465 distinct document URLs. These are not 4,465 verified live tenders. Two Kolkata procurement PDFs were downloaded and signature-validated; one scanned page produced 1,838 OCR characters. Metadata admission for those PDFs was not established by this download/OCR check.

Purba Bardhaman and PHED listing requests returned HTTP 503 to the collector, and the Panchayat and Rural Development listing returned HTTP 403. Their official publication routes can be identified without claiming that backend collection currently works. No alternate fingerprint, proxy or CAPTCHA bypass was introduced. WBMSC exceeded the bounded listing size; HIDCO timed out.

## Collection changes

- Next/page controls remain at the same listing depth, allowing resumable pagination beyond four pages. Links to other sections still have a three-level limit. Already queued or recently checked pages are not appended again, and older due pages are refreshed fairly. The 500-URL source cap remains explicit.
- Departmental start/end date labels and known extensionless PDF download routes are recognized. PDF signatures and registered-host redirect checks remain mandatory. Ambiguous multiple dates stay in intake.
- Large UDMA listings have an explicit 8 MB limit; the default remains 2 MB. This does not lift verification or robots restrictions.
- Revisiting a listing preserves intake records already admitted through PDF metadata extraction.
- Corrigendum dispatch considers all eligible publishing sources, including those without a previously indexed corrigendum. Source polling intervals and verification holds still apply; the 30-minute dispatch does not override a slower configured source interval.
- Source/scheduler jobs are sent at higher Redis priority than documents. Known live tender documents precede unknown intake files and archived documents. This is ordering of waiting jobs; a running task is not preempted.
- Quarantined/restricted sources are excluded from automatic document-host admission. HTTPX includes its optional SOCKS support for configured outbound proxies.

## Acceptance and remaining work

Unit/API regressions, real PostgreSQL workflows and the actual Redis/browser container test cover this change. The Redis smoke checks that urgent work is consumed before an older low-priority job. These checks do not establish live extraction on every portal.

Complete source coverage still requires missing publication URLs, source-specific layouts, protected-source authorization, complete archive/backfill acceptance and repeated live reconciliation. AWS deployment and production database migration remain separate operations. Detailed counts and source results are in [the JSON audit](source-followup-2026-12-10.json).
