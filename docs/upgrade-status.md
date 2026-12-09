# TenderGuru implementation status

| Workflow | Included in this build |
|---|---|
| Tender discovery | Seven sourced Bankura notices, keyword and district/department/status filters, sorting, official PDF links and shareable routes. |
| Saved tenders | Local login and signup, account-isolated saved tenders, logout. |
| Historical awards | Five sourced ADB records across three districts. District, department, keyword and work-category filters. Source links, original currencies and optional sourced business email and website. Contact details are absent from the five initial records. |
| Operator console | Explicitly granted access, Bankura HTML and reviewed award JSON imports, import history and source registry. Registry entries marked pending have no active connector. |
| Claude | API adapter, authenticated and capped requests, scoped retrieval and evidence links for notices and awards. Testing uses configuration checks and a mock provider. A live Claude key was unavailable. |
| Android and iOS | Expo source with public tender and award search, source-document links and native share invocation. Account workflows open the web app. |
| Runtime | Python and Docker Compose with persistent SQLite. |

## Remaining scope

Statewide live coverage, automated historic award collection and contractor identity resolution are incomplete. The seed contains no confirmed Bankura PWD awards. No contractor contact details were invented. Full mobile account integration, app store distribution, PDF ingestion and OCR, secure document vault, advanced financial filters, bid collaboration, alerts, PostgreSQL/OpenSearch, AWS production IaC, backup restoration, load and accessibility acceptance are pending.

This implementation uses FastAPI, SQLite and plain JavaScript on the web. It follows the existing local architecture. The complete target remains in `docs/specification.md`.

## Sources

- Bankura District's official tender listing, captured 9 December 2026: https://bankura.gov.in/notice_category/tenders/
- ADB West Bengal drinking water project awards: https://www.adb.org/projects/49107-006/main
- ADB Kolkata environmental improvement project awards: https://www.adb.org/projects/42266-023/main and https://www.adb.org/projects/42266-025/main
- ADB Kolkata municipal resilience project awards: https://www.adb.org/projects/56287-001/main

## Verification performed

- Six automated Python tests passed for the catalogue, EMD arithmetic, account isolation, award search and operator import, source parsing, and assistant scoping.
- Chromium smoke passed at 360, 390, 768, 1024, 1440 and 1920 px. The browser flow exercised tender search, account creation, saved tenders, share-link clipboard, detail navigation, dark mode, previous-winner filtering, the assistant missing-data response, and operator access denial.
- The previous-winners desktop page was visually reviewed at 1440 px.
- Expo dependencies installed from the lockfile. Metro exported Android and iOS bundles. Device runtime, native signing and app-store builds were not verified.
- Docker was unavailable. The Compose configuration and container build were not run. No AWS account was accessed.

## Bug-fix release

- Saved tenders are shown independently of browse filters. Switching back restores the existing browse search and filters.
- Unavailable tender links return HTTP 404 and display a tender-specific message.
- Blank Bankura HTML imports return a validation error. Reordered columns are interpreted by header rather than position.
- The web app displays readable messages when the server returns a non-JSON error.
- Six automated test cases and browser smoke at six viewport widths passed, including regressions for saved searches, invalid links and capture parsing.

## GitHub and AWS handoff

This section supersedes earlier scope notes where they differ.

| Area | What this release includes |
|---|---|
| Live sources | One-pass, first-page imports for four official district sites and optional scheduled AWS checks. Multi-attachment rows retain all supported PDF links. A live check processed Bankura 10, Birbhum 10, Purulia 9, and Howrah 7 rows. |
| Smart filters and alerts | Date bounds and INR budget range/type filters, saved-tender deadline view and iCalendar downloads. Email/push reminders and persisted search subscriptions remain pending. |
| Historical contacts | Official business contact pages for all five seeded contractors, with published business email for four. Statewide history and contractor identity resolution remain pending. |
| Claude document analysis | Tender-specific official PDFs can be sent to Claude with page citations. A mock response validated the request and page-citation mapping. Live provider validation needs a configured Anthropic account. |
| GitHub and AWS | Verification workflow, Docker configuration, CloudFormation template and deployment/backup guide. CloudFormation lint passed for Mumbai. AWS deployment and restore testing require your account and infrastructure. |

The complete specification is still open. Major gaps include statewide discovery, GeM and state-portal connectors, historical archive backfill, comprehensive previous winners, contractor identity resolution, email and mobile push, team bid management, full document vault and sharing formats, full Super Admin, signed mobile releases and physical device tests, and the resilient ECS/RDS/OpenSearch/Terraform production architecture. The supplied stack runs one private EC2 host with SQLite and an HTTPS load balancer.

Ten automated tests passed. The Chromium smoke suite passed at six widths. The source check accessed public district listings directly and did not require portal sign-in. GitHub Actions and the CloudFormation stack were not run on the user's accounts.
