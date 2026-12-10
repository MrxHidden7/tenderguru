# Initial build status (superseded by upgrade-status.md)

| Specification area | Result | Evidence |
|---|---|---|
| FR-001 Authentication | Local signup, login, logout, hashed passwords, expiring sessions. Cognito, verification and recovery pending. | API test exercises signup, logout and login. |
| FR-007 to FR-010 Search | District, department, status, keywords and sorting. Advanced financial and semantic search pending. | API filter tests. |
| FR-011 EMD estimation | Official value takes priority. Default 2% assumption, explicit percentage, and EMD exclusions handled with Decimal. Snapshot financial fields remain unverified. | Budget tests. |
| FR-022, FR-024, FR-025, FR-074 and FR-075 | Official PDF links, WhatsApp message links, copy link, saved tenders and stable notice routes. PDF downloads use the source host. | API tests check document URLs and per-account saved state. |
| FR-044 and FR-045 | Department names supplied by the specification and manually imported Bankura listing captures. Dynamic source discovery and reconciliation pending. | Parser fixture tests and official snapshot. |
| FR-083, FR-084, FR-085, FR-088 | Responsive web UI, light and dark mode, labeled controls. Formal accessibility, visual review and regression acceptance pending. | JS syntax check. |
| FR-089 | All implemented public features are free. | No billing code, schema or configuration. |

## Unimplemented and unverified

The production specification remains incomplete. Pending work includes native Android and iOS, Super Admin, statewide scheduled connectors and historical archive coverage, tender awards and previous winners, contractor contacts and provenance, Claude chatbot and document analysis, alerts, team bid management, advanced sharing, full document vault, PostgreSQL/OpenSearch, AWS Terraform and deployment, CI/CD, independent security review, performance/load testing, backup recovery, and remaining acceptance tests.

Bankura's official page was accessible through the public web retrieval tool. A direct request from the execution environment timed out. The snapshot is a dated manual capture of selected records. The import adapter was tested using an HTML fixture. Live source polling was not validated. AWS access, source verification and Claude credentials would be needed for their respective live acceptance checks.

The implementation uses FastAPI with SQLite and a dependency-free JavaScript web UI for the local build. This differs from the target Next.js and PostgreSQL stack. The catalogue and user database are local to a running instance.

## Executed checks

- Four unittest cases passed for catalogue lookup and filtering, account and saved-list isolation, EMD arithmetic, and import validation.
- The running service returned HTTP success for health, the web entry point, and a filtered search for Goalbari.
- The web JavaScript passed the Node syntax check.
- The browser smoke suite could not start. The system Chromium launcher had no executable, and the Playwright Chromium download returned HTTP 403. Browser interactions and viewport checks remain unverified.

## Stage 1: foundations (branch claude/changes)

Implemented and tested (28 unit tests pass on Windows, Python 3.12.10; fixture-based, no live sources):
- services/api/budget.py: official budget priority, EMD x 50 default, explicit EMD percentage, no estimate for zero, missing, fixed, capped, ambiguous, exempt or unrecognised EMD, Decimal arithmetic, Indian rupee formatting, estimate tooltip.
- services/api/registry.py with data/districts.json (23 districts plus aliases), data/categories.json (38 categories), data/source_registry.json (12 sources) and the 10-level organisation hierarchy.
- New endpoints: /api/districts, /api/departments, /api/categories, /api/sources, /api/budget.
- tzdata added to requirements.txt (Windows has no timezone database); test temp folders tolerate Windows SQLite file locks.

Not done yet: department reconciliation with wb.gov.in, department aliases, organisation hierarchy storage, and every connector other than the four district listings. wbtenders.gov.in, GeM, CPPP, IREPS, CPWD, NHAI, MSTC and data.gov.in are registered as not_integrated; none is collected.

## Stage 2: filters, sharing, public pages (branch claude/changes)

Implemented and tested (53 unit tests pass; fixture-based; web UI checked once by hand in a browser on a local server):
- services/api/sharing.py: share message in the specified format built only from stored public fields. Estimated budgets are labelled, unavailable fields are omitted, unsafe links are dropped, and channel links (WhatsApp, Telegram, email) are percent-encoded. WhatsApp is omitted when the message is too long.
- GET /api/tenders/{id}/share (quick, detailed, custom with a field allowlist) and POST /api/share/bulk (up to 20 tenders).
- Public tender pages /tenders/{id} carry per-tender title, description, canonical URL and Open Graph tags (all HTML-escaped). Expired and cancelled tenders stay reachable and show their status. Set TENDERGURU_PUBLIC_URL for correct public links.
- /api/tenders filters: comma-separated districts and departments, district aliases, published_within, closing_within, emd_min, emd_max, zero_emd. Web filter form updated.
- Web cards: WhatsApp, Share (native share sheet, copy fallback), Copy link, Copy summary.

Not done: share PDF, share image card, QR codes, og:image previews, App Links and Universal Links, a share panel and bulk-share UI, category and eligibility filters, and mobile share changes. EMD, fee and duration are shown only when a record carries them; the current Bankura listing records have none, so the EMD filters match nothing until an adapter supplies those fields. Node.js is not installed here, so apps/web/app.js was not syntax-checked with node --check.

## Stage 3: contractors, bid pipeline, calendar (branch claude/changes)

Implemented and tested (80 unit tests pass on Windows with and without UTF-8 mode; fixture-based; the new web pages were exercised once by hand in a browser against a local server with the 5 seeded ADB award records):
- services/api/contractors.py: contractor profiles derived from published award records. Identity is an exact match on a normalised legal name (Ltd and Limited, & and and). Similar names are listed for admin review and never merged. Values are summarised per currency and never added across currencies. Contacts appear only when the award record carries its own public source URL. No registered business district is stored because the sources do not publish one.
- API: /api/contractors (search and filters), /api/contractors/{id}, /api/contractors/compare (2 to 5), saved contractors, /api/contractors/{id}/share, correction and removal requests (sign-in required, 10 open per user), admin views /api/admin/corrections and /api/admin/contractor-duplicates.
- services/api/pipeline.py: 13 default stages plus up to 10 custom stages per user, priority, internal deadline, private note, activity history. /api/pipeline endpoints. The original /api/workspace/bids endpoint still works; first-version stages show as Legacy.
- Calendar: /api/calendar (events and date-based reminders at 7, 3, 2 and 1 days) and /api/calendar.ics. Listings carry no closing time, so hour-level reminders are not offered.
- Web: Contractors search and profile pages, save and share, correction form, workspace pipeline cards, custom stage form, saved contractors, calendar and reminders.
- Fixed: data files were read without UTF-8, which corrupted characters such as the middle dot on Windows. A database created before this fix keeps the corrupted text in its stored award rows; delete the local database file to reseed.

Not done: contractor comparison page, drag-and-drop Kanban, team assignments and comments, attachments, bulk actions, document checklists, notification delivery (reminders are listed, not sent), contractor image/PDF share, contractor filters beyond district, department, category, minimum awards and contact availability, and a registered-district field. Contractors come only from 5 seeded ADB award records; no West Bengal PWD award data is loaded, so questions such as PWD contractors in Bankura cannot be answered yet.


## Stage 4 — AI features (verified with a fake provider only)

**Live Claude verification is PENDING.** No `ANTHROPIC_API_KEY` was available, so the real API call path (`AnthropicProvider`) is covered only by a mocked-SDK test. Before relying on it: set `ANTHROPIC_API_KEY`, run Analyse document on a real tender, and confirm the structured output validates. Cost estimates in `ai.PRICES` are from the SDK reference and should be checked against the billing page.

### Done
- `services/api/ai.py`: provider abstraction (official `anthropic` SDK, structured JSON output, refusal/max_tokens handled, key read server-side only), swappable via `ai.set_provider` for tests.
- Spend control: atomic reservation of worst-case cost before every call (`BEGIN IMMEDIATE`), settled to actual token usage, released on failure. Daily USD cap, per-user daily call cap, operator kill switch (`PUT /api/admin/ai`); usage at `GET /api/admin/ai`.
- Official PDFs only: https, `cdn.s3waas.gov.in` / `cdnbbsr.s3waas.gov.in`, `.pdf`, no redirects, 25 MB cap, `%PDF` check; text extracted locally with PyMuPDF. Scanned PDFs without a text layer are rejected (no OCR yet).
- Analysis cached by SHA-256 of the document, so an unchanged file is never analysed twice.
- Evidence rule: every fact, payment term, eligibility requirement and risk must carry a page number and a verbatim quote. The quote is checked against that page's text; failures are discarded and counted. Thresholds are kept only if the quoted text states that amount. Missing facts are listed as "not found". An estimated-cost fact is only a *candidate* official value and never replaces the budget.
- Prompt-injection handling: the document sits inside `<document>` tags, embedded closing tags are defused, the system prompt tells the model to ignore instructions in it, and its output is never trusted without the quote check.
- Eligibility ("Can I bid?"): deterministic comparison against the user's private credentials (turnover, similar work, registrations, certifications). A mandatory requirement the user clearly fails is a blocker and removes the match percentage. Unknowns are "add your details", never a pass. Always labelled guidance, not an official decision.
- Risk flags: document-backed risks plus listing-based flags (closing within 3 days, value not disclosed).
- Endpoints: `GET /api/ai/status`, `GET|PUT /api/company-credentials`, `GET|POST /api/tenders/{id}/ai-analysis`, `GET /api/tenders/{id}/eligibility`, `GET /api/tenders/{id}/risks`.
- Web: AI document review panel on tender pages (Analyse document, Can I bid?, risk flags) and a private credentials form in the workspace. With AI unconfigured the panel is hidden and everything else works.
- 29 new tests (109 total passing).

### Not done
- Live Claude run (see above); prompt quality has not been measured against real tenders.
- OCR for scanned PDFs; documents longer than ~120k characters are truncated to the pages that fit (reported as `pages_analysed`).
- Only the first listed document per tender is analysed; multi-attachment tenders, corrigenda and change detection are not handled.
- Bid-document checklist generation, bid/no-bid recommendation, competitor-aware insights, Hindi/Bengali output.
- The older `/api/assistant` still uses its own call path and quota (`ai_usage`), not the new spend ledger.
- Credentials are plain-text fields; no document upload or verification of the user's claims.


## Stage 5 — Global AI chatbot with typed tools (verified with a scripted provider only)

**Live Claude verification is PENDING** (no API key). The tool-use loop is tested against a scripted provider and a mocked SDK, not the real API. Check on first real run that Claude picks sensible tools, that replaying `response.content` between rounds is accepted, and that answers stay short.

### Done
- `services/api/chat.py`: Claude can only call 14 typed, read-only tools: `search_tenders`, `get_tender_details`, `get_tender_documents`, `compare_tenders`, `search_tender_awards`, `retrieve_award_evidence`, `search_contractors`, `get_contractor_profile`, `get_contractor_award_history`, `get_public_business_contacts`, `compare_contractors`, `get_department_statistics`, `get_district_statistics`, `get_source_coverage`. No SQL, shell, network or free-form query tool exists.
- Every tool validates arguments (unknown keys, types, ranges, district and department resolved against the registries with aliases such as PWD), pages results (default 10, max 20) and caps result size. Tool errors go back to the model so it can correct itself.
- Grounding enforced in code: citation numbers must match a tool call that ran; any email, phone number or link in the answer that no tool returned is replaced with "[removed: not in TenderGuru records]" and flagged. Tool results are passed as data and the system prompt says so.
- Spend: each model call is reserved and settled on the Stage 4 ledger, so the daily USD cap and kill switch apply. A chat turn uses one of the user's daily calls however many tool rounds it needs. Max 6 tool rounds per turn.
- `POST /api/chat` (sign-in required; history from the client, last 10 messages).
- Web: the Ask TenderGuru page is now a chat with suggested questions, history kept for the browser session, expandable evidence (tool, arguments, result count, links to tenders and contractors), a New chat button. The nav link is the persistent entry point on every page.
- The "10 PWD contractors in Bankura" case is tested at tool level with seeded award rows: unique contractors, capped at 10, sourced contacts only, "more available" flagged, and an explicit explanation when nothing matches.
- 22 new tests (131 total passing).

### Not done
- With the data TenderGuru ships today there are no real Bankura PWD awards, so that question honestly returns nothing. Real answers need real award data.
- No streaming, no saved server-side chat history, no save/share/export buttons inside chat answers, no structured tender cards or tables (answers are plain text plus links).
- `search_tender_documents` (needs the document vault) is not built; `get_tender_documents` returns official links only.
- Contacts are business emails and websites only; no phone numbers are held, so none can be given.
- The old `/api/assistant` endpoint still exists with its own quota and is no longer used by the web UI.
- Grounding checks emails, phones, links and citation numbers; it cannot verify every sentence of prose. Answers still need the evidence panel.


## Stage 6 (in progress) — Claude key from AWS Secrets Manager

### Done
- `infrastructure/aws.yml` has three new parameters: `ClaudeSecretArn` (full ARN, same region; empty = no AI), `ClaudeModel` (default `claude-opus-5-5`) and `AiDailyUsdLimit` (default 5).
- When `ClaudeSecretArn` is set, the instance role gets `secretsmanager:GetSecretValue` on that one secret only, and first boot copies the key from Secrets Manager into the 0600 `service.env` as `ANTHROPIC_API_KEY`. The key is never put in the template, a command line or logs. The secret can be the plain key or JSON with an `ANTHROPIC_API_KEY` field. If it cannot be loaded, boot continues with AI off and a warning (no secret content) in the cloud-init log.
- Template passes `cfn-lint 1.62.0 -r ap-south-1`. The key-parsing snippet was tested locally with fake values only. It has NOT been deployed or tested against a real secret.
- Fixed the CI browser smoke test broken by the Stage 5 chat page.

### Important for existing deployments
EC2 user data runs only on an instance's first boot. Updating a running stack with these parameters will not change the key on the existing instance, and forcing a replacement creates a new instance with a new root volume (the app's SQLite data lives in a Docker volume on it), so snapshot first. To add the key to a running instance without replacing it, use Session Manager to write `ANTHROPIC_API_KEY` into `/opt/tenderguru/service.env`, add `TENDERGURU_CLAUDE_MODEL`, then `docker restart tenderguru`. If the secret uses a customer-managed KMS key, the instance role also needs `kms:Decrypt` on it.

### Not done
- Nothing else from Stage 6 has been started. The in-app AWS key management in checklist section 22 (replace, live verify, rotation, fallback key, masked display) is not built; the key is read once from the environment.


## Stage 6 — In-app AI controls (verified with stubbed Anthropic calls only)

**Not verified against the real Anthropic API:** the live key check (`aiadmin.run_live_test`) is tested with a mocked SDK. First real use: replace a key in Admin > AI controls and confirm it activates; then use Test keys now.

### Done (Admin page, operators only)
- Kill switch, model selection (supported models only), daily and monthly USD limits, daily token limit, per-user daily requests, per-feature on/off and per-feature daily limits. USD limits and reservations are exact and atomic; the token limit counts settled usage only, so one request can overshoot it.
- Keys: primary and fallback, stored encrypted (Fernet) with a master key kept outside the database (`TENDERGURU_MASTER_KEY`). Versioned, with a unique active key per role. Replacing needs: the operator's password again, the version the form was loaded with (a concurrent change by another operator is refused with 409), and a live request to Anthropic that must succeed before the new key is activated. Failed or untested keys are never activated. Masked display only (last four characters). Without the master key, in-app storage is off and the UI says so.
- Rotation takes effect on the next request: keys are read per request, so there is no cache or shared flag to invalidate.
- Controlled fallback: order is stored primary, environment key, stored fallback. A later key is tried only when the earlier one is rejected as unauthorised, never on rate limits or outages. Each rejection is audited.
- Test keys now: one tiny request per configured key; test spend is recorded in the usage ledger (feature `admin_test`) and does not use up any user's allowance.
- Usage and cost this month grouped by feature, model, user or day (requests, input, output and cached tokens, cost); spend today and this month on the dashboard.
- Audit log of settings changes (old and new values), key activation and removal, key tests, rejected keys, wrong-password attempts and released reservations. No full key is ever written to the database, audit log or any response (tested). Five wrong passwords lock key actions for ten minutes.
- Reconciliation: reservations whose request never finished (older than 15 minutes) are released automatically.
- `aws.yml`: optional `MasterKeySecretArn` parameter loads the master key from Secrets Manager at first boot. Losing that secret makes stored keys unreadable.
- 19 new tests (150 total passing); browser smoke test passes.

### Not done
- Multi-factor authentication and session-age rules for re-authentication (password only today).
- Secrets Manager is not written to from the app: keys saved in-app live encrypted in the app database, not in Secrets Manager or KMS. Master key rotation is manual.
- Per-user (rather than per-feature) token and spend limits, concurrency limits, async AI processing, and reconciliation against Anthropic's own billing data.
- Other admin areas in checklist section 22 (tender and contractor management, source jobs, user management) are not built.


## Stage 7 — Live district data

Checked against the real district websites from a developer machine on 2026-12-10.

### Done
- Ran the existing sync for real. It collected tenders, but every district finished with an error: pages after the first that hold no table (Purulia's page 2 is empty although a "next" link exists) were treated as failures. Fixed: an empty page after the first ends the listing cleanly. An empty first page is still reported as a changed layout.
- Districts synchronised went from 4 to 18 (Alipurduar, Bankura, Birbhum, Cooch Behar, Darjeeling, Hooghly, Howrah, Jalpaiguri, Jhargram, Malda, Murshidabad, Nadia, North 24 Parganas, Paschim Bardhaman, Paschim Medinipur, Purba Medinipur, Purulia, Uttar Dinajpur). All 18 returned real notices with the existing parser and no errors in one full run: 220 notices.
- The source registry is now the single list of district sources (`district` field per row). The sync, the coverage page and the chatbot read the same data. Adding a district is one registry row.
- One district failing for any reason (including an unexpected bug) no longer stops the others; the error is recorded in the source run history and the exit code is non-zero.
- 7 new tests (157 total): pagination, empty last page, empty first page, repeat runs do not duplicate, failure isolation, registry consistency.

### Not done / limits
- Still `connector_available`, not `integrated`: each district was run once, not watched over repeated runs. Check Admin > recent source checks after deployment.
- Not collected: Kalimpong (different page layout, no table), Purba Bardhaman (timed out), Dakshin Dinajpur, South 24 Parganas and Kolkata (the guessed web addresses do not resolve). Their real addresses must be found and checked before adding them.
- Not collected: wbtenders.gov.in, CPPP, GeM, IREPS, CPWD, NHAI, MSTC. These need a compliant route (official data feed, API or manual capture). CAPTCHA is not bypassed.
- Department is "Unclassified" for every district notice; the district sites do not publish it. Tender value, EMD and eligibility are only known after document analysis.
- Awards (winners) still come only from the 5 seeded records; district listings carry tender notices, not results. Contractor intelligence and the 10-PWD-contractor questions stay limited until award data is loaded.
- Notices are never marked closed or removed when they disappear from a district page.


## Stage 8 — Department classification

District listings do not publish a department, so every live notice was "Unclassified". The department is now inferred from the notice wording, with the reason recorded.

### Done
- `services/api/classify.py`: rules in two evidence levels. The issuing office named in the notice (Gram Panchayat, Zilla Parishad, BDO, CMOH, Divisional Forest Officer, and similar) gives high confidence. A scheme, institution or asset that belongs to one department (NVBDCP, hospital, horticulture station, and similar) gives medium. Wording that only hints at a department is ignored. The title and the description are both searched, because the description usually names the issuing office.
- Equal evidence for two departments assigns nothing (a wrong department silently hides a tender from people who filter by it). District Magistrate offices are left unclassified on purpose: they buy for many departments.
- Every inferred department stores the matched phrase, confidence and rules version (`department_basis`), shown on the tender page ("inferred from ..."). The share message leaves out an unclassified department.
- A department set by the source or an operator is never overwritten. New notices are classified on import; the sync job re-runs the rules over all stored notices, so improved rules also fix older ones. Also `python -m services.api.classify`.
- Admin page: summary of how departments were set, the list of unclassified notices with any conflicting evidence, a department picker (operator choice is final and audited), and a re-run button.
- On the 220 live notices fetched on 2026-12-10 (7 seeded plus 213 district notices): 157 high confidence, 28 medium, 28 left unclassified. 17 new tests (174 total).

### Limits
- Rules, not a model. Accuracy was checked by reading the assignments and the descriptions behind the doubtful ones, not against an independent labelled set. Medium-confidence results are the likeliest to be wrong.
- Rules cover issuers seen in 18 districts' current notices. New wording (other spellings, new scheme names) will land in "unclassified" until a rule is added; that is the intended failure mode.
- The 54-department list is an initial registry and is not yet reconciled with wb.gov.in. Department is the issuing department, not the work type: work categories (road, drainage, supply) are not classified yet.
- Notices on the national portals are not collected, so they have no department either.


## Stage 9 — Work-type classification

Tenders now carry a work type (road, drainage, medicines, vehicle hiring ...) from the 38 registered categories, inferred from the notice text.

### Done
- `services/api/worktype.py`: rules with two evidence levels. WORK is the thing being built, bought or hired ("construction of road", "supply of medicine"): high confidence. HINT is a related mention or a generic "supply of": medium. A notice can have several work types, so all matching categories are kept with a primary one (evidence level, then specific work before generic work). Subcategories (Concrete road, Road repair, Culvert, Street lighting ...) are added only when their category matched. Sales, leases and auctions are labelled "Other work categories" and never as the thing sold.
- Every inferred label stores the matched phrase and rules version and is shown on the tender card ("inferred from ..."). An operator's choice is final and audited; the rules never overwrite it.
- Search: work-type filter on the tenders page, `GET /api/tenders?category=` (name or slug, comma-separated) and the chatbot's tender search (`category`), whose results carry `work_types` and whose statistics note that counts are lower bounds. Admin page: work-type review list with a picker. The sync job re-runs the rules over all stored notices; so does "Re-run rules".
- On the 220 live notices fetched on 2026-12-10: 60 high confidence, 21 medium, 139 without a work type. 15 new tests (189 total).

### Limits
- Most notices do not describe their work in the text (the details are in the PDF): about 63% of live notices have no work type. That is a limit of the source, not a missing rule, and counts by work type are lower bounds.
- Reading the document with Claude would fill many of these gaps; that is not wired up yet (it needs a live API key to test, and costs money per notice).
- Rules, not a model. Accuracy was checked by reading all 82 assigned notices and fixing 5 mistakes found that way, not against an independent labelled set. Medium-confidence labels, "vehicle hiring" for "supply of vehicle" and generic "goods supply" are the likeliest to be wrong.
- The 38-category list is an initial registry. Awards still carry a free-text category that does not use it, so tender and award categories are not comparable yet.


## Stage 10 — Reading tender documents with Claude

Most district notices say nothing about the work (about 63% had no work type after Stage 9); the official PDF does. This stage reads those PDFs to fill the gap.

### Done
- `services/api/docread.py`: for open tenders that still lack a work type or department and have an official PDF, it sends the first pages (at most 14,000 characters) to Claude and asks for up to 3 work types from the 38 registered categories, the issuing department from the department list, and a one-sentence description of the work. Each item must come with a page number and a verbatim quote. A claim is kept only if the quote appears on the cited page and the value is on the allowed list; anything else is discarded and counted.
- Precedence: values set by the source or an operator are never overwritten. A document read replaces a wording-rule guess, and the wording rules never undo a document read. Tender cards say "read from the official document, page N" and the one-line description is marked as AI-read.
- Cost controls: it uses the existing AI ledger, so the daily and monthly dollar limits, token limit, master switch and a new per-feature switch and daily call limit ("document_reading") all apply. It does not use up any user's personal allowance. A dry run (`python -m services.api.docread --dry-run`, or Admin > "Read tender documents") prices a pass in worst-case dollars before anything is spent. A run stops at the first limit, at rejected credentials, or after 3 model errors in a row.
- Automatic reading after each sync (at most 40 tenders) is off by default; an operator turns it on in AI controls. A reading failure never fails the sync.
- Retries: a tender is read once per prompt version; unreadable documents (scanned PDFs, download failures) are recorded and retried once at most.
- Admin: estimate and "Read documents now" (1–10 per click, audited), reading counts in the classification summaries; search and the chatbot also match the description.
- 24 new tests with a scripted model and generated PDFs (213 total). The admin card was also checked in a browser with the scripted model.

### Limits
- Not tested against the real Claude API or the live district PDFs: there is no key in this environment. Expect to adjust the prompt after the first real batch, and check the first results by hand.
- Only the first pages are read, so work described later in a long document is missed. Scanned PDFs have no text layer and are skipped (no OCR).
- Quotes prove the text exists on the page, not that the model understood it; the label is still the model's judgement. Medium-sized batches should be spot-checked.
- Cost: the worst case is about $0.04 a document on the default model (about $5 for 140 documents); typical use should be lower but has not been measured on real documents.
- Department and work type only. Payment terms, eligibility and risks are still the existing per-tender analysis, run on demand.


## Stage 11 — Award sources

The contractor and "previous winners" features need contract awards. This stage looked for real sources and built what could be built honestly.

### What I found (checked on 2026-12-10)
- The 18 district sites publish only tenders, announcements and recruitment. Across all 220 live notices, 2 are award notices (both "Work Order", Murshidabad), under 1%. Both PDFs are scanned images with no text layer, so their text cannot be read without OCR.
- The West Bengal e-procurement portal's result pages need a live session (a direct request returns "Unauthorised Access") and, in use, a captcha. I did not try to get around that and no connector was built. The central portals (CPPP, GeM) were not integrated: they are session- and captcha-gated or not an open results feed, and I did not verify a usable open feed for them.
- So there is no open, automatic award feed for West Bengal that I could verify. Awards currently come from the 5 seeded records, the JSON import and, from this stage, notices recorded by an operator.

### Done
- Award notices are now recognised ("Work Order", "Tender Result", "Result of e-Tender", "Award of Contract", "Acceptance of Tender", "Letter of Acceptance"). A title that also invites offers ("invites e-tender ... on work order basis", "Notice Inviting ...") stays a tender notice. Before this, a work order showed up as an open tender. Award notices now have their own status and filter, are left out of deadline alerts and are not sent for document reading.
- Admin > Award notices lists them with the official PDF. An operator reads the PDF and records the contractor, amount (optional), order date (optional), department and work category. The award is stored with the notice PDF as its source, so every record can be checked. The department and category come from the registries, so awards now share the tender categories. Recording again updates, a mistaken one can be removed (notice-created awards only), and both are audited. Awards feed the awards directory, contractor profiles and the chatbot as before.
- 12 new tests (225 total); the card was checked in a browser.

### Limits
- Manual: nothing here finds winners automatically. With under 1% of district notices being award notices, volume is low and each needs a person to read the PDF.
- Scanned notices could be read by Claude's PDF/vision input (no OCR service needed), but that is not built, and a model-read name or amount from a scan cannot be quote-checked, so a human would still need to confirm it.
- Real award data at scale needs a licensed or official bulk source (for example a data-sharing arrangement with the state e-procurement system) or permission to automate its results pages. That is a decision for the owner, not something to scrape around.


## Stage 12: operations, account recovery and reminders

Built and tested (259 tests pass):
- **Rate limits** (`services/api/ratelimit.py`): per-client sliding windows, in memory. Sign-in, sign-up and account endpoints 10 per 5 minutes; anything that can spend on Claude 30 per minute; other changes 120 per minute; reads 600 per minute. Health check and pages are exempt. The client is the last `X-Forwarded-For` entry (the one the load balancer appends, which a caller cannot forge). `TENDERGURU_RATE_LIMIT=off` disables it. It is per process and forgets on restart, which is fine for the single-server layout and is not a shared limit if the site is ever run on several servers.
- **Backups** (`services/api/backup.py`, `infrastructure/tenderguru-backup.*`): nightly online backup (SQLite backup API, safe while running), integrity-checked before it counts, gzipped, 14 kept in the data volume and the newest also copied to `/opt/tenderguru/backups`. `python -m services.api.backup verify FILE` and `restore FILE` (the live database is moved aside, not deleted). The restore drill is covered by tests. These copies are on the same disk as the database: they protect against mistakes and corruption, not against losing the server or disk. An off-server copy (for example to S3) is not set up.
- **Password reset and email confirmation** (`services/api/accounts.py`): single-use, hashed, short-lived tokens; reset signs the user out everywhere; the reset form answers identically whether or not the email has an account. Mail goes out by SMTP when `TENDERGURU_SMTP_HOST` (and, if needed, `TENDERGURU_SMTP_USER`, `TENDERGURU_SMTP_PASSWORD`, `TENDERGURU_SMTP_PORT`, `TENDERGURU_MAIL_FROM`) are set in `/opt/tenderguru/service.env`; nothing is configured yet, so no email is sent. Until then an operator can hand over a link: `python -m services.api.operator reset-link EMAIL`.
- **Deadline emails** (`services/api/notifications.py`, `infrastructure/tenderguru-notify.*`): opt-in checkbox on the Deadlines page, sent only to confirmed addresses, one mention per tender per closing date, open tender notices only. Needs the same SMTP settings.

Not built: Cognito or single sign-on, teams and roles, push notifications, an off-server backup copy, monitoring and alarms, multi-server rate limiting.


## Stage 13: analytics and map

New page `/analytics` (link in the top bar) backed by `GET /api/analytics` (public, uncached, `services/api/analytics.py`). It shows, counted from the notices currently listed:
- four headline figures: open tenders, closing within 7 days, districts with open tenders, and the total of official budgets on open tenders;
- a district map and a district table (open and listed counts; each district links to the tender list filtered to it, `/?district=Name`);
- open tenders closing on each of the next 14 days; notices published per week for the last 8 weeks (weeks start on Monday);
- the ten busiest departments and work types among open tenders, with the number that have no work type yet.

Limits, stated on the page too: counts cover only what the connected sources list, not every tender in West Bengal; money totals use official budgets only (estimated and undisclosed budgets are counted but never added); the map places a marker at an approximate district headquarters and draws no boundaries, because I do not have an official boundary file to draw from and a hand-drawn outline would mislead. The charts are drawn as SVG with text alternatives and the district table carries the same numbers. Tests: 13 in `tests/test_analytics.py` (hand-computed expectations) plus the Analytics page in `tests/browser_smoke.py` (tiles, 23 markers, charts, no horizontal overflow at three widths, district link filters the list).


## Stage 14: CSV export, monitoring, off-server backup

- **CSV export.** `GET /api/tenders.csv` takes exactly the same filters as `/api/tenders` (it calls the same search, so the rows cannot drift) and downloads a UTF-8 file with a byte order mark so Excel reads Indian-language text correctly. Thirteen columns: reference, title, department, district, status, published, closes, budget type, budget amount, EMD, work types, official notice link, TenderGuru page. Cells starting with `= + - @` are prefixed with an apostrophe so a hostile notice title cannot run as a spreadsheet formula. The "Download CSV" button on the search page exports whatever the current filters show (browse or saved). Tests: `tests/test_export.py`.
- **Monitoring and alerts.** `services/api/monitor.py` plus `infrastructure/monitor.sh` and a 5-minute timer; what it checks and how alerts are configured is in `docs/aws-deployment.md`. Alerts are de-duplicated (on change, on recovery, daily while unresolved) and a failed alert is retried. Tests: `tests/test_monitor.py` (16). Limit: it runs on the same instance, so a dead instance or load balancer needs an outside check. No alert channel is configured yet, so until you add a webhook or email nothing will notify you.
- **Off-server backup.** `infrastructure/offsite-backup.sh`, run after each nightly backup, uploads to S3 with server-side encryption and verifies the size. Off until `TENDERGURU_BACKUP_BUCKET` is set; the bucket and IAM policy are yours to create (steps in `docs/aws-deployment.md`). The shell script is syntax-checked and its not-configured path is run, but the upload itself has not been run against a real bucket.


## Stage 15: security tests, accessibility audit, load test, faster search

- **Security regression tests** (`tests/test_security.py`, 21): every route under `/api/admin` refuses anonymous callers and signed-in non-operators; private endpoints need a session; one user cannot see another's saved tenders; cross-origin writes are refused; SQL metacharacters in filters are inert; static files cannot be escaped with `..`; error bodies carry no internals; login does not reveal which emails exist; logout ends the session on the server; no hash or password comes back from the API; cookie is HttpOnly and SameSite (Secure over HTTPS); every response type carries the security headers; the policy forbids inline scripts and third-party sources; pages ship no inline scripts or handlers; hostile titles are escaped in HTML and defused in CSV. These pin existing properties; they are not a penetration test.
- **New headers.** `Permissions-Policy` (no geolocation, camera, microphone, payment, USB) on every response, and `Strict-Transport-Security` when the request arrived over HTTPS (via `X-Forwarded-Proto`, or `TENDERGURU_SECURE_COOKIE=1`).
- **Accessibility audit** (`tests/a11y_audit.py`, runs in CI after the browser smoke test): all seven pages in light and dark: language, title, landmarks, unique ids, image alt text, names on controls, links, buttons, dialogs and chart images, table headers, heading order, positive tabindex, focusable elements hidden from assistive tech, keyboard reach and visible focus on the first screen, and WCAG AA text contrast from computed colours. It reports 0 problems today and is shown to catch planted faults. It is an automated screen: reading order, focus order quality and screen-reader wording still need a person with a screen reader, and so does the formal review the specification asks for. A packaged engine (axe-core) was not added because installing a new dependency was not approved.
- **Load test** (`tests/load_test.py`): concurrent visitors over a realistic read mix with latency percentiles, error rate and optional pass/fail limits. It found a real problem: with about 2,100 tenders every search re-read and re-decorated every row, so 20 concurrent visitors got a 3.2 s median (8 requests/s). Two fixes, both with tests: decorated rows are kept in memory until the database file or the date changes (`catalog.decorated_rows`, with a guard for edits inside one file-time tick), and the tender list is serialised straight to JSON instead of through FastAPI's generic encoder (byte-identical output, checked). Same machine and mix afterwards: 73 requests/s, 0.22 s median, 0.42 s p95, no errors. Live data is about 220 tenders, so it is far below that load today. These numbers are from a development laptop with one server process, not from the EC2 instance, and were not run against the live site (its rate limiter would answer 429 from one address). The in-memory limiter and cache are per process: a second server would need a shared store.


## Stage 16: operator tools, teams, document vault, versions and duplicates

- **Operator tools** (Admin page): user list with operator grant/revoke (cannot remove yourself or the last operator) and "sign out everywhere"; per-district source health (ok, stale over 18 hours, failing after 3 runs in a row, never run) with a "Run now" button (one sync at a time, in the background); hide and restore tenders with a reason (hidden tenders leave listings, analytics and direct links, but not the database); every action is written to the audit log.
- **Contractor merging**: similar names are still never merged automatically. An operator can merge one into another from the duplicates list; the decision is stored, reversible, audited, and old links keep working.
- **Teams**: create a team, add people by email (same answer whether or not the address has an account), roles owner / editor / viewer, shared shortlist with notes, "Add to team shortlist" on every tender page. Non-members get "not found". The last owner cannot leave or be demoted. Limits: 10 owned teams, 25 members, 300 tenders per team.
- **Document vault**: private per-user files (PDF with selectable text, .txt, .md, .csv; 10 MB each, 100 files, 200 MB per user), optionally tied to a tender, searchable by text with page numbers. Files are stored inside the database, so the nightly and off-server backups include them (and grow with them). Scanned PDFs are refused because there is no OCR. Nothing is shared between users.
- **Versions and duplicates**: when a re-check finds a notice changed, the earlier text is kept (up to 20 versions; only the district's own fields count, not the site's classification). Operators see a report of notices that look like the same tender under different ids; nothing is hidden automatically.
- **CloudFormation template** now matches the running host: reminder, nightly backup and monitor timers, a generated master key if none is supplied, and an optional `BackupBucket` parameter with its IAM permission. cfn-lint runs in CI; the template has not been deployed to a new stack (only linted), so a replacement instance is untested.
- 27 new tests (teams roles and privacy, vault isolation and limits, operator tools, merges, versions, duplicates), signed-in browser flow in the smoke test, and the accessibility audit now covers the signed-in workspace. The admin page was checked by hand in a browser (0 accessibility problems, no overflow at 360px).

### Still not done
Captcha-gated sources (state e-procurement portal, GeM, CPPP, IREPS: not bypassed), municipal and PSU sources, source discovery against wb.gov.in, OCR for scanned notices, semantic search, the AI features that need a Claude key to verify (BOQ analyser, corrigendum intelligence, tender comparison), Cognito/SSO, push notifications, real-device mobile builds, a practised restore from the S3 backup, and a manual screen-reader review.


## Stage 17: comparison, similar tenders, change history, relevance search (no AI key needed)

- **Compare tenders**: a Compare button on every tender; the bar above the list opens `/compare` with 2 to 4 tenders side by side (status, dates, days left, budget, EMD, work type, official notice) and plain notes (closes first, lowest disclosed budget, how many do not disclose one). Values come from the listings; "not stated" is shown, never guessed.
- **Similar tenders**: on each tender page, up to 5 others by shared work type, department, district and title words; closed ones come last. A matching district alone is not enough to recommend.
- **Change history** (the corrigendum view): a tender page lists what the district changed since TenderGuru first saw the notice (dates, title, documents, EMD), using the version history from Stage 16. It only shows changes that were actually observed on a later check; it does not read corrigendum PDFs.
- **Best match sorting**: `sort=relevance` ranks search results by BM25 over title, reference, department, district, work summary and work type. It orders results; it does not change which ones match. This is keyword relevance, not semantic (embedding) search.
- 7 new tests; the browser smoke test covers the compare flow and the accessibility audit covers the compare and tender pages.

### Needs a Claude key or another service (not built, and not verifiable without it)
BOQ analyser, reading corrigendum PDFs, semantic (embedding) search, OCR of scanned notices, deeper document reading. Also still open: captcha-gated portals (not bypassed), municipal and PSU sources, mobile device builds, and the items that are yours (operator grant, Claude key, SMTP, alert destination, restore drill, screen-reader review).


## Stage 18: BOQ analyser and corrigendum reading (AI; switch on with a Claude key)

- **Analyse BOQ** on a tender page reads the schedule of items from the official PDF. Every row must carry a verbatim quote that is found on the page it cites, or it is dropped. Quantity x rate, the calculated total and any row whose printed amount disagrees are computed in code, never by the model, and the screen says the total covers only verified rows. Rates left blank for the bidder show as "not printed".
- **Corrigenda**: a tender page lists the corrigendum notices that belong to it (same district, and the same reference or a mostly shared title; no AI, free). On a corrigendum notice, **Read this corrigendum** extracts each announced change (closing date, EMD, scope, and so on) with the earlier and new value and a page-quoted proof.
- Both go through the same guarded path as the tender analysis: official document hosts only, the operator's spending limits, results cached per document, and they share the operator's `tender_analysis` switch and per-feature call limit (no new setting to find).
- **Verification status:** 12 new tests and a browser check use a fake model and generated PDFs. **They have not run against the real Claude model or a real BOQ.** Real tenders may print schedules in layouts the model reads badly; that is why unverifiable rows are dropped and the totals are labelled. Try one real BOQ after adding the key and tell me what comes out wrong.

### Still not built
Semantic (embedding) search: Anthropic has no embeddings endpoint, so it needs a separate embedding provider and key; relevance ranking (Stage 17) is the key-free version. Push notifications need a web-push library and keys. Cognito/SSO needs an AWS user pool. Mobile device builds need a device. Municipal and PSU sources and source discovery need live access to those sites.

## Stage 19: mobile-first redesign

- **Tender cards** rebuilt: a work-type tile (icon and colour per family: roads, bridges, buildings, water, power, health, tech, services, transport, agri and food, supplies, repairs; department or notice type when no work type is known), a status pill (Open, Closing soon, Closes today, Upcoming, Closed, Corrigendum, Cancelled, Award notice), district, department with an "inferred" marker, a three-line title, work-type tags, a short reference, and a footer with value or deadline, closing date and a countdown plus a bidding-window bar. Actions are Save, Compare, PDF and a More menu (Share, Copy link, Copy summary); WhatsApp is a round button on the card. The whole card opens the tender.
- **Readable titles**: titles typed in capitals are shown in title case, keeping acronyms (PWD, BPHC, CMOH, RCC and so on) and reference codes. The title as published is still on the tender page and in the tooltip. Dashes that a source decoded wrongly ("â") are shown as dashes.
- **Tender page**: header tile, status and district, key facts (value or closing date first, published, district), the bidding-window bar, a tidy action grid, then the notice details with the reasoning behind inferred department and work type.
- **Header and search**: a sticky compact header with a Menu button on phones and tablets, an icon theme switch that follows the device setting by default, live numbers in the hero (open tenders, closing this week, districts), quick chips (Open now, Closing in 7 days, New this week, Zero EMD) and a Filters toggle with an active-filter count on phones. Changing a dropdown reloads the list without pressing Search.
- **Sort**: "Closing soonest" now lists notices that are still open first, soonest deadline first, then past ones, most recently closed first. Before, long-closed notices came first.
- A floating **Ask TenderGuru** button, loading placeholders, and a compare bar that stays at the bottom of the screen.
- **Verification:** 369 unit tests, the browser smoke test (now also covering the phone menu, quick chips and the More menu) and the accessibility audit (0 problems in light and dark) pass. Checked by eye at 375px and 1366px in both themes.

## Source check and fixes (10 December)

Every URL in the supplied West Bengal source directory was checked live with the collector's own client. Full results, with the reason for every failure: [source-check-2026-12-10.md](source-check-2026-12-10.md). The admin coverage list shows the same result next to each directory row.

- **186 of 286 URLs now load for the collector** (37 of them only because of this change). Before, the collector refused most WB state sites: their servers lack secure renegotiation, or they leave out their intermediate certificate. The client now handles both the way browsers do, with certificate checks still on (`services/api/source_tls.py`).
- **26 moved addresses corrected** in `data/source_corrections.json`. The supplied directory is not edited.
- **2 hijacked domains switched off**: hrbc.in (now a proxy site) and wbbpe.org (now a gambling site).
- **District connectors: 21 of 23**, with South 24 Parganas, Dakshin Dinajpur and Kalimpong added. Kolkata has no working district site; Purba Bardhaman did not answer from the check network.
- **Not bypassed**: the WB e-Tender portals and CPPP show tender lists only after a CAPTCHA. They need an authorised data feed. Sites whose robots.txt forbids automated reading (29) are respected.
- "Working" means the page can be read. Outside the district connectors, a notice is published only when the text beside its document link gives its dates and district; other current documents wait in intake.

## Intake sorting (10 December)

The admin count of 5,782 documents "needing metadata extraction" came from the first development pass. Most of those links were old notices on department archive pages (WB Forest Development Corporation, ADDA, WBSETCL and university sites), not current tenders.

- The collector now reads the text printed beside each document link. It publishes a notice when that text gives a publication date, a labelled closing date and exactly one district.
- A document whose labelled closing date has passed, or whose newest date is more than 120 days old, is set aside as expired. It is kept as evidence but no longer counted or listed.
- Intake is re-sorted after every hourly pass, so existing waiting documents are sorted without fetching them again, and notices leave the list as they close.
- The admin intake list shows only current documents, each with what its text lacks: publication date, closing date or district.
- Sample of 3,051 documents from the eight largest sources: 19 published, 2,567 set aside, 465 still waiting. Those 465 state their closing date only inside the PDF, and many of those PDFs are scanned images.
- The district is the one district named in the row. For bodies such as WBSETCL that is often the issuing area office, which may differ from the work site.
