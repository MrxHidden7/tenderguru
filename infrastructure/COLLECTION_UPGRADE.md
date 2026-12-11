# Upgrade the live collection runtime

On 11 December 2026 the public deployment at tenderguru.mouchaak.com returned
828 indexed notices: 322 Open, 15 Upcoming, 441 Closed, 38 Corrigendum,
9 Cancellation notice and 3 Award notice. The default active filter therefore
returned 337; there was no 337-row display limit. These are indexed counts,
not a measurement of all West Bengal tenders.

The deployment's OpenAPI document lacked the extraction-engine routes already
merged on main. The old host updater started only the API and a legacy sync
timer, leaving the new durable collectors undeployed.

This release:

- sends district sources through the resumable frontier rather than restarting
  the first 20 pages on every scheduled run;
- continues newly discovered pages after a successful batch, without waiting
  for the next hourly refresh or consuming failure retries;
- keeps jobs due during a polling delay queued, avoiding alternate-hour skips;
- preserves verification/robots restrictions even after a successful first page;
- exposes `/api/catalogue-status` with indexed counts, a release fingerprint,
  source states, unvisited pages and recent worker/scheduler activity;
- starts a private Redis, one bounded worker and one scheduler on the API's
  existing data mounts. Existing API networking and data volumes are retained.

## Existing host

Run the repository's `infrastructure/update-host.sh` as root through the host's
normal administrative channel (for example AWS Systems Manager). The default
`ENABLE_ENGINE=1` builds both images before replacing the API. It backs up the
existing SQLite database, checks the API, starts the workers, and prints
`DEPLOY_OK` only after the worker responds and the scheduler is running. Worker
startup failure restores previous worker containers and the previous API image.

`TENDERGURU_WORKER_CONCURRENCY` defaults to 1; supported values are 1..4.
`ENABLE_ENGINE=0 ENABLE_SYNC=1` explicitly retains the legacy timer instead.
Never start a second scheduler against the same catalogue.

## Verify after deployment

1. `/api/catalogue-status` responds with the new release fingerprint.
2. Both `runtime.scheduler.recent` and `runtime.worker.recent` become true.
3. Inspect the protected extraction-engine dashboard for source failures,
   verification holds and retained frontier pages.
4. Confirm source checks and new document evidence persist across worker restarts.
5. Compare counts after initial backfill, excluding closed notices from active totals.

## Coverage limits

This upgrade does not establish complete statewide coverage. The frontier keeps
up to 500 discovered URLs per source and reports discovery limits for review.
Unsupported page layouts, HTTP errors, documents lacking reliable metadata and
verification-gated portals remain visible operational gaps. No CAPTCHA bypass
or invented tender records are included. Additional connectors and authorized
access are still required where a source cannot be collected.
