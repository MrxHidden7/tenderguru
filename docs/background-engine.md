# Background extraction engine

This implementation runs independently of web sessions. It does not require government API keys.
The API and catalogue default to SQLite. PostgreSQL can now be configured through `TENDERGURU_DATABASE_URL`; see [PostgreSQL deployment and migration](postgresql.md). AWS resources and full autoscaling are not provisioned.

## Run

`docker compose up --build -d` builds the API and browser-worker images, starts private Redis with an append-only queue volume, starts two Celery worker processes and one Celery Beat scheduler. Redis has no published host port. Chromium, ChromeDriver, and English/Bengali Tesseract are installed in the worker image. Stop the legacy `tenderguru-sync.timer` when adopting this Compose stack: do not run both schedulers.

Existing AWS installations created by the original single-container CloudFormation template are **not automatically migrated** to this Compose stack. Back up the catalogue and test restoration first. The existing named production Docker volume must be explicitly mapped to the Compose `catalogue` volume before switching an existing installation; otherwise Docker will create a different, empty volume. No AWS resources have been provisioned by this change.

Do not scale this stack across hosts or mount the SQLite catalogue on network storage. Use the PostgreSQL migration before moving the catalogue across hosts, and complete the remaining shared-storage, session, rate-limit and AWS deployment checks before autoscaling.

## Schedules

| Operation | Default interval |
| --- | --- |
| Source collection | 60 minutes, also on worker startup |
| Known corrigendum source checks | 30 minutes |
| Closed/cancelled notice status snapshot | 15 minutes |
| Job, catalogue, backup and disk health | 15 minutes |
| Document synchronization | 60 minutes, also on startup |
| Evidence-backed award extraction | 6 hours |
| Database archive and verification | 24 hours |
| Outbox delivery and abandoned-job recovery | 30 seconds |

The source's existing listing refresh interval and robots policy still apply. A 30-minute corrigendum dispatch does not override a source configured for a slower refresh. Discovery retains its bounded page/depth limits; these schedules are not a claim of exhaustive source coverage.

## Extraction and verification

Existing working district adapters remain on HTTP. Other sources default to HTTP-first automatic mode, using a browser when the accessible page contains scripts but no discoverable static procurement links/documents. Admin can choose HTTP, automatic, Playwright or SeleniumBase per source. Optional permitted form actions are configured through the operator connector endpoint. No arbitrary browser JavaScript execution is exposed.

Browser process groups have a 90-second capture limit and are recycled after each capture. Authorized session profiles are kept under `/data/browser-sessions` with private directory permissions. SeleniumBase uses ordinary headless mode with `uc=False`; there is no stealth mode or CAPTCHA solver. Source quarantines and verification restrictions from the latest source corrections remain enforced. Actual website extraction still needs source-specific validation; selecting a browser mode does not mark a source integrated.

Verification failures create a source-specific administrator request, pause further scheduled work for that source, and preserve all earlier notices. The retry control records who requested a re-check; it does not claim the CAPTCHA was solved or clear a quarantined domain. Authorized manual session provisioning and any source-approved verification integration remain separate operational work; there is no remote verification browser UI in this implementation.

## Documents and winners

Downloads validate registered HTTPS hosts, redirects, file signatures, PDF readability and archive limits. PDFs, ZIP, Word and Excel files are stored by SHA-256; changed contents create a new immutable version. Office XML is read without running macros or formulas. Legacy `.doc`/`.xls` and ZIP files are retained as binary downloads. Excel text is raw cells/shared strings, not a semantic BOQ calculation.

Set `TENDERGURU_DOCUMENT_BUCKET` to an existing private S3 bucket to store documents there; otherwise the persistent local volume is used. AWS SDK credentials come from the runtime's IAM role, not GitHub or user-supplied government credentials. The API role needs `s3:GetObject` and the worker role needs `s3:PutObject` for the `tender-documents/` prefix. Objects request SSE-S3 encryption; downloads receive a five-minute signed URL. Bucket creation, IAM policies and production encryption configuration are not provisioned by this patch.

Conditional HTTP caching avoids downloading unchanged files when the source provides validators. Unchanged content hashes avoid repeated uploads/OCR. Every readable PDF is cached for the existing Claude document reader. Scanned PDFs use local Tesseract when `TENDERGURU_OCR=1`; OCR is limited to ten scanned pages per document and text extraction to 100 pages. A file can be successfully stored while text extraction still requires attention.

New PDF-only tenders are admitted only when publication date, submission deadline, tender reference and district are explicitly labelled and unambiguous. Page numbers and quotes are kept. Existing listing/operator records are not overwritten by this conservative extractor. Other documents remain in intake. Claude's existing automatic-reading switch, budgets and key controls are preserved; this upgrade does not silently enable paid AI processing.

Winner extraction requires an existing indexed `Award notice`, a downloaded PDF text layer, and exactly one explicitly labelled successful bidder/contract award recipient. The contractor and supporting page quote are stored. Ambiguous/pending results stay for review. Missing contract values, award dates or business contacts are not invented. Award documents existing only in intake still need metadata/source-specific admission before this winner extractor can use them.

## Recovery and status

Jobs are recorded in a transactional catalogue outbox before Redis publication. Duplicate delivery is rejected by atomic job claims. Fencing tokens prevent an abandoned worker from completing a reclaimed job. A Redis host lease lasts longer than the Celery hard task limit, preventing concurrent worker jobs on one source host. Busy-host deferrals do not consume failure retries. Failures back off, source circuit breakers hold repeatedly failing sources, and expired worker claims are recovered.

Admin shows persisted jobs, retries, verification requests and connector modes. Worker/scheduler timestamps indicate recorded activity, not proof of ongoing process health. Full CPU/memory dashboards, CloudWatch and Secrets Manager deployment are not implemented here. Existing health checks and optional alert channels remain available.

## Tests and remaining acceptance

`tests/test_engine.py` covers claims, fencing, retry timing, verification holds, access protection, document versions, OCR, labelled PDF admission and conservative winners. The worker CI job builds `Dockerfile.worker`, exercises both actual browser engines on local JavaScript fixtures and sends a job through a real Redis/Celery broker. Tests with mocks do not establish live portal coverage.

Still required for the full supplied specification: RDS provisioning and cross-host operational acceptance; all missing publication URLs and source-specific connectors; complete archive traversal; remote authorized verification; richer PDF/BOQ metadata; award intake admission; AWS account-specific RDS, ElastiCache, ECS/EC2, S3, IAM, Secrets Manager, CloudWatch and autoscaling provisioning; and a new source-by-source live acceptance audit. The old audit remains historical evidence, not verification of this engine on every source.
