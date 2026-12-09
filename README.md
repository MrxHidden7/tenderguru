# TenderGuru

TenderGuru is a runnable local procurement web application with a FastAPI API and a persistent SQLite catalogue. This initial implementation covers seven real Bankura tender notices from the official listing checked on 9 December 2026.

## Run locally

From this directory, with Python 3.12:

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn services.api.main:app --host 127.0.0.1 --port 8000
```

Open [TenderGuru](http://127.0.0.1:8000/) or [API documentation](http://127.0.0.1:8000/docs). The first start seeds the official snapshot. Create a local account with a password of at least 12 characters to save notices. There are no paid features.

Set `TENDERGURU_DB` to use a different database path. `TENDERGURU_ORIGIN` can set an explicit allowed request origin. `TENDERGURU_SECURE_COOKIE=1` sets the Secure attribute for HTTPS sessions. For publicly shareable URLs, the instance must have a publicly reachable HTTPS origin. This local implementation has no email verification, password recovery, or login rate limiting and should be run locally.

The included Dockerfile can package the local app. Mount a persistent volume at `/data` to keep the database between container replacements. The Docker image has not been built in this workspace.

## Catalogue and import

- [Bankura District tender listing](https://bankura.gov.in/notice_category/tenders/) supplies the seed records and official PDF links.
- The displayed status is inferred from the listing's date range in Indian Standard Time. Check the official PDF for precise deadlines. Financial values embedded in PDFs have not been indexed.
- Department labels on seed rows are broad classifications of the issuing authorities. The 54 department names come from the specification. The [state department directory](https://wb.gov.in/government-departments-page.aspx) is the reconciliation source. The district filter includes 23 names. The dataset currently covers Bankura.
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

The application supports one-pass checks for Bankura, Birbhum, Howrah and Purulia public district listings. Run `python -m services.api.district_sources` or use the optional AWS timer. These adapters check the first listing page. They record failures and preserve earlier records. GeM, state procurement portal sessions, and archive pagination require additional connectors.

Tender search supports optional listing deadline bounds and official, estimated, or undisclosed budget filters. The **Deadlines** tab shows saved notices closing within seven days. A tender detail page can download an iCalendar event and request Claude analysis of the official source PDF when the provider is configured.

### Automatic tender fetching

The Compose deployment starts a separate fetcher on launch. It synchronizes the four configured district listings, then waits six hours before its next pass. The AWS template enables its startup fetch and six-hour timer by default on new instances. Each adapter follows published next-page links within the source listing, up to 20 pages per district per pass. Administrators can see counts and errors under Source management. Existing EC2 installations need the updated image and timer installed to adopt these changes.
