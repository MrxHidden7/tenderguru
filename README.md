# TenderGuru

The new durable background-worker implementation, its deployment limits and the remaining production requirements are documented in [Background extraction engine](docs/background-engine.md). The Compose stack now includes Redis, Celery workers and Celery Beat; SQLite remains the default, with optional PostgreSQL support and a verified migration command. It is not yet the complete RDS/ECS architecture or verified all-source coverage requested in the latest specification.

TenderGuru is a procurement web application with a FastAPI API and a persistent SQLite or PostgreSQL catalogue. It includes 21 district connectors, a registry expanded from the supplied West Bengal source directory, and an hourly public-source discovery worker. The bundled seed is a Bankura snapshot; running collectors adds source-backed notices. Full West Bengal coverage is not yet complete: unresolved publication URLs, protected portals and unsupported layouts remain visible in Admin.

## Run locally

From this directory, with Python 3.12:

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn services.api.main:app --host 127.0.0.1 --port 8000
```

Open [TenderGuru](http://127.0.0.1:8000/) or [API documentation](http://127.0.0.1:8000/docs). The first start seeds the official snapshot. Create a local account with a password of at least 12 characters to save notices. There are no paid features.

Set `TENDERGURU_DB` to use a different database path. `TENDERGURU_ORIGIN` can set an explicit allowed request origin. `TENDERGURU_SECURE_COOKIE=1` sets the Secure attribute for HTTPS sessions. Public sharing requires a publicly reachable HTTPS origin. Configure production email, origin and cookies as described in `docs/aws-deployment.md`.

The included Dockerfile can package the local app. Mount a persistent volume at `/data` to keep the database between container replacements. The Docker image has not been built in this workspace.

## Catalogue and import

- [Bankura District tender listing](https://bankura.gov.in/notice_category/tenders/) supplies the seed records and official PDF links.
- The displayed status is inferred from the listing's date range in Indian Standard Time. Check the official PDF for precise deadlines. Financial values embedded in PDFs have not been indexed.
- Department labels on seed rows are broad classifications of the issuing authorities. The 54 department names come from the specification. The [state department directory](https://wb.gov.in/government-departments-page.aspx) is the reconciliation source. The district filter includes 23 names. Bundled records cover Bankura; fetched coverage depends on successful collection runs and is shown in Admin.
- An operator can import an authorized local capture of the Bankura listing with `python -m services.api.import_bankura notices.html --checked 2026-12-09`. The adapter validates the table and document links before writing. PDF document IDs allow repeated imports to update the same notices. Imports preserve records absent from the new capture because absence alone does not establish cancellation.

## Tests

```sh
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
node --check apps/web/app.js
```

For the browser suite, install Chromium with `python -m playwright install chromium`, run the app against a fresh test database, then use `TENDERGURU_TEST_URL=http://127.0.0.1:8000 python tests/browser_smoke.py`.

## Scope and acceptance

See [current implementation status](docs/upgrade-status.md) and the [original specification](docs/specification.md).

## Previous winners and operator imports

Open **Previous winners** to filter published awards by project district, department and work category. Amounts retain the published currency. The source for each record is displayed with the entry. Business email and website fields are optional and require a separate public provenance URL. The source list and catalogue counts are available in the operator console.

Create a local account and grant operator access by running:

```sh
python -m services.api.operator grant you@example.com
```

Refresh the browser and open **Admin**. Import official Bankura listing HTML or an array of reviewed contract awards. Use `data/awards.json` as an import format reference. Supply stable IDs and use the original ID for a correction. Import jobs are recorded in the console. The equivalent `revoke` command removes operator access.

## Claude assistant

Set `ANTHROPIC_API_KEY` and `TENDERGURU_CLAUDE_MODEL` in the server environment. Restart the app, sign in and open **Ask TenderGuru**. The assistant retrieves up to 20 matching public award or tender records and displays their source links. From a tender detail page, the assistant can send that notice’s official PDF to Claude and display available page citations. General catalogue queries use listing and award metadata. There are operational request limits of 12 calls per account per Indian calendar day and 120 calls instance-wide. The key stays in the API process. The model identifier must be available to the configured Anthropic account.

## Android and iOS

The initial Expo app in `apps/mobile` reads the same real tender and award APIs, filters results and invokes the native share sheet. It opens web account screens in the browser. Run it with Node.js 20.19 or later:

```sh
cd apps/mobile
npm ci
EXPO_PUBLIC_TENDERGURU_URL=https://your-api-host.example npm start
```

Use a device-reachable API origin. Android development can use a compatible Expo client or an Android SDK build. iOS simulator and native builds require macOS with Xcode. Apple and Google publisher credentials are required for distribution.

## Container runtime

`docker compose up --build -d` runs the app on host loopback port 8000 with a persistent catalogue volume. The Compose configuration is suitable for local development or a private evaluation on an existing AWS host. Configure Claude via shell environment variables or a private copy of `.env.example`. See the AWS deployment guide below for the single-instance stack and its scope.

## GitHub and AWS deployment

The [deployment guide](docs/aws-deployment.md) covers the GitHub verification workflow, CloudFormation parameters, S3 release artifact, HTTPS, and database backups.

The application has 18 district listing connectors. `python -m services.api.all_sources` runs those connectors and then public-source discovery across the expanded registry; Compose and the AWS timer schedule this worker hourly. District adapters follow published listing pagination up to 20 pages. Discovery resumes its saved queue on later passes. Failures preserve earlier records. Protected portals, unsupported layouts and exhaustive archive traversal still require dedicated integration work.

Tender search supports optional listing deadline bounds and official, estimated, or undisclosed budget filters. The **Deadlines** tab shows saved notices closing within seven days. A tender detail page can download an iCalendar event and request Claude analysis of the official source PDF when the provider is configured.

### Automatic tender fetching

The Compose deployment starts a separate fetcher on launch. It synchronizes the configured district listings, then starts the next pass 60 minutes after the prior start when the run finishes within an hour. The AWS template enables its startup fetch and hourly timer by default on new instances. Each adapter follows published next-page links within the source listing, up to 20 pages per district per pass. Administrators can see counts and errors under Source management. Existing EC2 installations need the updated image and timer installed to adopt these changes.

### Active tenders and corrigenda

Browse opens on Active tenders and drops closed tenders automatically based on the listing dates in Asia/Kolkata. Choose Closed or All notices and archive for historical records. Live corrigenda use a uniquely matched tender reference in the same district when available and otherwise use the corrigendum listing dates. Confirm revised deadlines against the official document.

If a scheduled listing check encounters a human-verification page, Admin → District sources shows the source as blocked. Existing notices stay visible and the rest of the scheduled run continues. Official PDF requests report verification separately from a missing or invalid PDF. Protected sources require an authorized feed for unattended access.

### Source directory coverage

The supplied West Bengal source directory is preserved in `data/source_requirements.json`.
All 252 table entries, municipality names, multi-domain entries and 58 prose paragraphs
are traced by `/api/sources/coverage` and shown in Admin under Full source coverage.
The runtime registry includes 420 source records: 18 existing district connectors and
402 pending source or discovery records. Seed URLs are not verified tender endpoints.
The hourly worker now runs `services.api.all_sources`: existing district connectors,
then bounded discovery of registered public authority websites. It follows published
procurement links, persists a resumable page queue, and saves document links and evidence
to an intake queue. A general table extractor imports only rows with a supported title,
explicit publication and closing dates, a known district, and an official PDF link.
Other documents remain in intake; they are not counted as live tender records.

Admin shows access errors, verification gates, unresolved authorities, remaining pages
and documents awaiting extraction. `/api/admin/source-intake` supports pagination.
PDF analysis accepts the registered authority hosts as well as the existing official
S3WaaS document hosts, retaining HTTPS, size, signature and redirect restrictions.
`python -m services.api.source_fetch --probe` checks access without importing records.

Discovery respects robots.txt and per-host delays, validates destinations, limits
response size and page depth, and continues after individual source failures. Runs are
serialized per host; the scheduled worker also prevents overlapping full passes through
a shared-volume lock. At most 12 pages per source are processed in a pass, with a
500-page frontier limit and three discovery levels; this is not exhaustive portal
pagination. A dedicated connector is still required for unsupported portal layouts,
JavaScript/API search, protected sources, archive completeness, and sources without URLs.
Full coverage remains incomplete until each source has a tested connector or shared
portal mapping and current LGD/subordinate-office directories have been reconciled.
Supporting datasets and newspapers are tracked separately from tender publishers.

The development access audit and bounded collection results are recorded in
[`docs/source-validation-2026-12-10.json`](docs/source-validation-2026-12-10.json).
These are development observations, not the live AWS catalogue or an assertion
of complete coverage. The pass imported 50 distinct notice records and recorded
5,807 distinct potential document links; 5,782 still required metadata extraction.

PostgreSQL catalogue support and the verified SQLite migration command are documented in [docs/postgresql.md](docs/postgresql.md). AWS provisioning and complete source coverage remain pending.

The [source follow-up](docs/source-followup-2026-12-10.md) records 94 direct publication routes, resumable pagination and a bounded live sample, including the distinction between historical and open notices.
