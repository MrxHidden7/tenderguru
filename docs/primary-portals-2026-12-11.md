# Primary procurement portals — 11 December 2026

This release adds dedicated collectors and admission rules. It does **not**
establish complete West Bengal coverage or verified unattended access to all
three publishers.

| Publisher | Observed interface | Implementation | Remaining acceptance |
| --- | --- | --- | --- |
| WB Tenders | JavaScript homepage exposes ten latest tenders and public detail metadata. Active search and the tested PDF download require CAPTCHA. | Ordinary browser follows the public latest titles, opens details and reads dates, value and identity. Documents remain portal-only. | Run the new collector on the AWS host. Full search/PDF access remains gated. |
| CPPP eProcurement | `/eprocure/app` opened login; Home led to `/nggepnic/`. Latest details are public; Active Tenders requires CAPTCHA. | Dedicated public latest collector uses the current interface. Central notices without explicit West Bengal scope remain in review. | Run on AWS. The latest panel is a sample, not all active tenders. |
| GeM | The user supplied the official all-bids HTML. Its script defines public search payloads, result fields, pagination and document controllers. No rendered bid records were present in the saved file. The user's browser loads the bid page; this session's browser could not open it. | Ordinary HTTP session obtains a fresh CSRF value from the current public page, sends the published West Bengal keyword search, retains a page cursor, and queues valid public document links. | No live GeM request was made from this development environment after the browser access denial. Real response/host acceptance is still required. |

WB's public announcements also direct fresh notices from specified departments
to `tenders.wb.gov.in`. That separate portal could not be opened in this session
and remains an unresolved coverage requirement. Keeping the older host working
does not cover the migrated departments automatically.

## Scope and data quality

- No CAPTCHA submission, stealth browser mode, authentication bypass or invented
  feed is included. Robots restrictions and verification holds remain effective.
- WB/CPPP latest collection is limited to the ten published latest titles each
  pass. It cannot reconstruct the protected full search from that sample.
- GeM's keyword search can match a title, buyer or consignee. A keyword match
  alone is retained for review. An explicit West Bengal purchasing authority
  can be admitted with that scope basis; its execution district remains unknown.
- GeM's page script formats date index values using UTC components. The collector
  retains original values and uses date precision without claiming a confirmed
  bid deadline time zone. WB/CPPP detail times retain their portal timestamps.
- Direct public document links are checked through the existing size, signature,
  redirect and verification controls. Portal-only rows have no pretend PDF URL
  and are excluded from automated document reading.
- Separate portal tender IDs remain separate lots even when references match.
  Metadata updates retain stable IDs and the existing version history.
- Ambiguous metadata is stored in `portal_captures`; it does not inflate the
  active tender count. Admission/capture counts are not unique tender totals.

## Scheduling

The existing hourly dispatcher prioritizes these primary portal jobs and skips
redundant source aliases. GeM processes up to five pages per task and continues
its cursor after a short delay while initial backfill remains. Failures still
back off; verification holds stop unattended work. The public latest collectors
ignore obsolete generic frontiers so they cannot loop continuously on the same
ten latest titles. One worker and one scheduler remain the deployment default. On the first new
worker start, a versioned scope transition preserves old review reasons and
requeues the new public collectors once. Any verification hold encountered by
the new collector remains active across subsequent worker restarts.

## Operator import

Admin provides a saved-page import for supported rendered detail/search tables
and GeM bid cards. The address must match the selected publisher. Scripts in an
uploaded file are parsed as data, never executed. Imports require administrator
access and are audited. Saved JavaScript shells without rows are rejected.
The supplied GeM CSRF value is never reused, stored or committed.

`GET /api/portal-status` reports all three publishers, retained capture counts,
live-capture evidence and GeM pagination. Every publisher still reports
`coverage_complete: false`. Registry integration status remains unverified
until a production acceptance run is observed.

## Validation and rollout

Unit/API tests cover metadata, dates, source scope, stable IDs, PDF gates,
authorization, alias deduplication, old-frontier loops, fresh GeM CSRF values,
cursor resumption and changed-response handling. CI also exercises the real
browser lifecycle with local fixtures, stops at a verification form, and runs
portal workflows against PostgreSQL. These fixtures are not live portal proof.

Deploy through `infrastructure/update-host.sh` on the existing host, then inspect
`/api/portal-status` and the protected source jobs. Confirm successful source
runs and source-backed records before claiming a connector works in production.
