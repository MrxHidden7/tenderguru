# TenderGuru: Feature and Function Checklist

Tick `[x]` when you have verified the item yourself.

---

## 1. Product rules
- [ ] Web application
- [ ] Android app (React Native / Expo)
- [ ] iOS app (React Native / Expo)
- [ ] Super Admin portal (separate, secure)
- [ ] Brand: name, tagline "Discover. Analyze. Bid Smarter."
- [ ] Currency INR with Indian number formatting
- [ ] Timezone Asia/Kolkata (UTC storage)
- [ ] English only
- [ ] NO subscriptions, billing, payments, pricing pages, paywalls or trials
- [ ] NO billing or subscription tables, APIs or UI
- [ ] NO Bengali Intelligence feature
- [ ] All registered users get all standard features (roles only restrict admin features)
- [ ] Technical rate limits and AI spend limits exist (not monetization)

## 2. Departments, hierarchy and geography
- [ ] Dynamic department registry (54 starting departments)
- [ ] Verification against wb.gov.in
- [ ] Auto-handling of new, renamed or merged departments
- [ ] Department aliases
- [ ] Hierarchy: Govt Type → Department → Directorate → Organization → Region → Circle → Division → Subdivision → Section → Procurement Authority
- [ ] All 23 districts seeded
- [ ] District aliases and administrative changes
- [ ] Blocks, municipalities, PIN codes
- [ ] Multi-district tenders
- [ ] Statewide tenders
- [ ] Unknown-district handling
- [ ] Authority location is separate from project location
- [ ] Tender counts as West Bengal-relevant by work or delivery location, even if the issuer is outside WB

## 3. Source coverage (connectors and registry)
### Portals
- [ ] wbtenders.gov.in (top priority)
- [ ] GeM / BidPlus
- [ ] CPPP (eprocure.gov.in)
- [ ] IREPS
- [ ] PMGSY portals
- [ ] CPWD
- [ ] NHAI
- [ ] MSTC
- [ ] data.gov.in
- [ ] wb.gov.in
### Organization groups
- [ ] State infrastructure bodies and development authorities
- [ ] Municipal corporations, municipalities and urban local bodies
- [ ] District, Zilla Parishad, Panchayat Samiti, Gram Panchayat, BDO and SDO offices
- [ ] Electricity and energy bodies
- [ ] Railways and transport
- [ ] Coal, steel and PSUs
- [ ] Oil, gas, ports and airports
- [ ] Healthcare procurement
- [ ] Education and research
- [ ] Agriculture and food
- [ ] Defence, police and public administration
- [ ] Other bodies (post, telecom, banks, societies, PDFs, bulletins, newspapers)
- [ ] Commercial databases only through authorized APIs or licenses
### Source registry
- [ ] Registry with all required attributes (ID, domain, parent, URLs, access method, CAPTCHA, polling, health, completeness, etc.)
- [ ] Auto discovery from directories and department sites
- [ ] Admin approval and verification of discovered sources
- [ ] Source NOT marked "integrated" until its connector is validated
- [ ] Coverage inventory (discovered, active, healthy, failed, needs verification, unsupported)
- [ ] No 100% coverage claim without evidence

## 4. Extraction engine
- [ ] API, feed, RSS and HTML adapters
- [ ] JavaScript-rendered page adapter (Playwright)
- [ ] PDF, Excel and CSV adapters
- [ ] Authorized browser sessions
- [ ] Operator-assisted extraction
- [ ] Pagination
- [ ] Incremental sync
- [ ] Historical extraction
- [ ] Document discovery
- [ ] Award extraction
- [ ] Retries and exponential backoff
- [ ] Rate limiting
- [ ] Checkpoints
- [ ] Health monitoring
- [ ] Extraction logs
- [ ] Procurement types: NIT, NIQ, EOI, RFP, RFQ, RFI, e-auction, reverse auction, rate contract, empanelment, AMC, supply, service, consultancy, EPC
- [ ] Re-tenders, corrigenda and cancellations
- [ ] Financial results, Award of Contract, work orders, LoA and LoAw
- [ ] Conditional HTTP requests and content hashing
- [ ] Distributed locks
- [ ] Idempotency
- [ ] Dead-letter queues
- [ ] Circuit breakers
- [ ] Duplicate job prevention
- [ ] Previous data retained and freshness shown when a source is down
- [ ] Polling: major portals 15–30 min, corrigenda 15 min, others configurable
- [ ] Never overloads government sites

## 5. CAPTCHA and verification service
- [ ] Detects image CAPTCHA
- [ ] Detects text CAPTCHA
- [ ] Detects interactive challenges
- [ ] Detects JS challenges
- [ ] Detects expired sessions
- [ ] Detects login walls
- [ ] Detects rate limiting
- [ ] Detects access denied
- [ ] Pauses job and saves checkpoint
- [ ] Creates verification task
- [ ] Notifies operator
- [ ] Isolated browser verification session
- [ ] Encrypted authorized session storage
- [ ] Job resumes after verification
- [ ] Verification events recorded
- [ ] Source health updated
- [ ] Super Admin verification queue
- [ ] Automated CAPTCHA solving only where explicitly authorized by the source
- [ ] Never bypasses security controls

## 6. Tender data fields
- [ ] General: IDs, reference, title, description, source URL, hierarchy, type, category
- [ ] Geographic: districts, block, municipality, location, delivery, consignee, PIN
- [ ] Financial: budget (official and estimated), EMD, EMD %, fees, exemptions (EMD/MSME/startup), security deposit, performance guarantee, awarded value
- [ ] Dates: publication, download window, bid window, pre-bid, technical and financial opening, award, completion
- [ ] Contractual: completion period, duration, bid validity, eligibility, documents, payment terms, penalties, warranty, DLP, site visit, contacts
- [ ] Documents: NIT, BOQ, specs, drawings, annexures, corrigenda, award docs, work orders
- [ ] Status, verification status, extraction time and last verified time
- [ ] Original source record preserved
- [ ] Field-level provenance

## 7. Budget estimation
- [ ] Official budget shown as "Official Budget" and always wins
- [ ] EMD × 50 estimate shown as "Estimated Budget"
- [ ] Tooltip text exactly as specified
- [ ] ₹20,000 EMD gives ₹10,00,000
- [ ] ₹1,00,000 EMD gives ₹50,00,000
- [ ] Explicit EMD % overrides the default (EMD ÷ %)
- [ ] Claude-found official value replaces the estimate (history retained)
- [ ] No estimate for zero, missing or negative EMD
- [ ] No estimate for fixed, capped, ambiguous or exempt EMD
- [ ] "Budget Not Disclosed" shown when no estimate is possible
- [ ] Decimal arithmetic
- [ ] Official, estimated and awarded values stored separately
- [ ] Estimated budgets labelled everywhere (cards, share, PDF, image, export)

## 8. Normalization, deduplication and versioning
- [ ] Deterministic matching (reference, source ID, authority)
- [ ] Controlled fuzzy matching (title, location, dates, EMD, hash, similarity)
- [ ] Similar titles alone never merge tenders
- [ ] All source references preserved
- [ ] Version history for deadlines, budget, EMD, fee, eligibility, payment terms, description, BOQ, documents, corrigenda, status, cancellation and award
- [ ] Admin merge
- [ ] Admin unmerge

## 9. Search and filters
### Geography and department
- [ ] District (multi-select), block, municipality, location, PIN, statewide
- [ ] Govt type, department, directorate, organization, circle, division, subdivision, authority
### Category (dynamic)
- [ ] About 40 categories with subcategories (civil, roads, bridges, electrical, solar, water, IT, medical, security, manpower, etc.)
### Financial
- [ ] Min and max budget
- [ ] Official only, estimated only, undisclosed
- [ ] EMD range
- [ ] Zero EMD
- [ ] EMD, MSME and startup exemption
- [ ] Tender fee range
- [ ] Zero fee
- [ ] Security deposit
- [ ] Performance guarantee
### Dates
- [ ] Published today, yesterday, 3, 7, 15 and 30 days, custom range
- [ ] Closing today, tomorrow, 24h, 3d, 7d, custom range
- [ ] Recently extended
- [ ] Upcoming pre-bid
### Status
- [ ] Active, upcoming, closing soon, expired, cancelled, re-tendered, corrigendum issued
- [ ] Technical evaluation, financial evaluation, awarded, archived
### Other
- [ ] Source, tender type, duration, completion period
- [ ] Eligibility match, turnover, similar experience, registration class
- [ ] OEM, certifications, risk, payment conditions
- [ ] Documents and BOQ available, mandatory site visit, pre-bid meeting
### Capabilities
- [ ] Reference search
- [ ] Keyword search
- [ ] Exact phrase search
- [ ] Full-text search
- [ ] Document content search
- [ ] Semantic search
- [ ] Natural-language search
- [ ] Typo tolerance
- [ ] Autocomplete and suggestions
- [ ] Recent searches
- [ ] Saved searches
- [ ] Search within results
- [ ] Facets with live counts
- [ ] Shareable filter URLs
- [ ] All filters combine
- [ ] Card, table and compact views
- [ ] Cursor pagination
- [ ] OpenSearch indexes: tenders, contractors, awards, documents
- [ ] Index rebuild and reconciliation tools

## 10. Claude AI platform
- [ ] Backend-only Claude integration (keys never reach clients)
- [ ] Configurable models
- [ ] Structured JSON output
- [ ] Tool calling
- [ ] RAG
- [ ] Prompt caching
- [ ] Token accounting
- [ ] Request deduplication
- [ ] Retries and timeouts
- [ ] Primary and fallback keys
- [ ] Model availability test
- [ ] Prompt-injection protection (documents treated as untrusted)
- [ ] Evidence for every AI claim
- [ ] "Not found" stated explicitly when information is absent
- [ ] Approved embedding provider (not assumed from Claude)
- [ ] Core features keep working if Claude is down

## 11. AI tender features
### Executive summary
- [ ] All 16 structured fields
- [ ] Short and expandable detailed view
- [ ] Source doc and page citations
- [ ] Copy, download and share
### Payment terms
- [ ] Advance and mobilization advance
- [ ] RA bills and milestones
- [ ] Percentages and release conditions
- [ ] Invoice rules
- [ ] Retention, security deposit and PBG
- [ ] Processing period, DLP and warranty
- [ ] LD, penalties, escalation, GST and deductions
- [ ] Visual payment timeline
- [ ] Official text separated from AI interpretation
### Eligibility ("Can I Bid?")
- [ ] Compares all 16 company criteria
- [ ] Match score
- [ ] Satisfied, partial, missing and unknown items
- [ ] Mandatory blockers override the score
- [ ] Recommended actions and evidence
- [ ] Disclaimer: not official approval
### Risk analyzer
- [ ] All 13 risk types
- [ ] Low / Moderate / High / Insufficient information ratings
- [ ] Evidence for each risk
### Document checklist
- [ ] Generated per tender (technical, financial, registrations, experience, financials, affidavits, authorizations, EMD and fee proof, annexures)
- [ ] 5 statuses (Completed, Pending, Missing, N/A, Requires verification)
- [ ] Linked to the bid workspace
### BOQ analyzer
- [ ] XLS, XLSX, CSV and PDF input
- [ ] Extracts item, description, unit, quantity, rate and amount
- [ ] High-value and high-quantity items
- [ ] Searchable and sortable tables
- [ ] Financial summary and export
- [ ] Original file unmodified
### Chat with tender
- [ ] Per-tender chat
- [ ] Answers from documents and database only
- [ ] Clickable citations
- [ ] Never fabricates
### Corrigendum intelligence
- [ ] Detects deadline, EMD, budget, eligibility, BOQ, spec, payment, period and cancellation changes
- [ ] Old versus new comparison
- [ ] Highlights important changes
- [ ] Notifies followers
- [ ] Invalidates outdated AI analysis
### Comparison and recommendations
- [ ] Compare tenders on 11 criteria
- [ ] Personalized recommendations with explanations
- [ ] Financial requirement calculator (EMD, fee, security, retention, advance)
- [ ] User working-capital inputs

## 12. Historical awards
- [ ] Archived tenders and results
- [ ] Comparative statements
- [ ] Bidder lists
- [ ] Award of Contract, LoA and LoAw
- [ ] Work orders and GeM contracts
- [ ] Amendments, re-awards and cancellations
- [ ] Completion certificates
- [ ] All 35 award fields extracted
- [ ] Status types: bidder, technically qualified, financially qualified, L1, recommended, confirmed awardee, contract issued, in progress, completed, cancelled, terminated, unknown
- [ ] L1 never treated as a confirmed winner without award evidence
- [ ] Multiple winners and lots
- [ ] JVs and consortiums
- [ ] Partial awards
- [ ] Amendments handled
- [ ] Duplicate award counting prevented

## 13. Contractor Intelligence
### Pages
- [ ] All Contractors
- [ ] Previous Tender Winners
- [ ] Recent Awards
- [ ] District-wise
- [ ] Department-wise
- [ ] Category-wise
- [ ] Contractor Search
- [ ] Contractor Comparison
- [ ] Saved Contractors
- [ ] Contractor Market Analytics
### Master profile
- [ ] ID, legal name, trading name, aliases, type
- [ ] Registration info, website, address
- [ ] Registered district and operational districts
- [ ] Phone, email, contact page
- [ ] Specializations, departments, authorities
- [ ] Award history, count, total value, average and largest
- [ ] Earliest and latest award
- [ ] Completion history, sources, last verified date
### Identity resolution
- [ ] Matches by name, identifiers, domain, address and evidence
- [ ] Aliases, abbreviations, proprietorships, JVs, name changes
- [ ] Similar names alone never merge businesses
- [ ] Admin review queue
### Public business contacts
- [ ] Sourced from award docs, work orders, directories and official sites
- [ ] Stores type, value, source URL, document, dates and verification status
- [ ] Business contacts only (no private or leaked data)
- [ ] Never guessed
- [ ] "Public business contact not available." shown when none
- [ ] Contact correction mechanism
- [ ] Contact removal mechanism
### Filters
- [ ] Registered district versus project district
- [ ] Multi-district
- [ ] Block and municipality
- [ ] Statewide
- [ ] Department hierarchy
- [ ] Work categories
- [ ] Award value ranges
- [ ] Total, average and largest value
- [ ] Award count
- [ ] Year, custom range, 30d, 90d, 12m, 3y, 5y, all
- [ ] Multi-department
- [ ] Multi-district
- [ ] Completed projects
- [ ] Contact availability filters
### Profile page
- [ ] 10 tabs: Overview, Awarded Tenders, Departments, Districts, Categories, Financials, Completion, Contacts, Documents, AI Summary
- [ ] Trend and distribution charts
- [ ] Largest and recent projects
- [ ] Links to the original tender and award evidence
- [ ] Not shown as revenue or profit
- [ ] Comparison
- [ ] Watchlist
- [ ] New-award notifications

## 14. Global TenderGuru AI chatbot
- [ ] Understands intent and extracts filters
- [ ] Validates parameters
- [ ] Runs authorized typed tools
- [ ] Grounded answers with citations and links
- [ ] Tool: search_tenders
- [ ] Tool: search_contractors
- [ ] Tool: search_tender_awards
- [ ] Tool: get_tender_details
- [ ] Tool: get_tender_documents
- [ ] Tool: get_contractor_profile
- [ ] Tool: get_contractor_award_history
- [ ] Tool: get_public_business_contacts
- [ ] Tool: get_department_statistics
- [ ] Tool: get_district_statistics
- [ ] Tool: compare_contractors
- [ ] Tool: compare_tenders
- [ ] Tool: search_tender_documents
- [ ] Tool: retrieve_award_evidence
- [ ] Tool: get_source_coverage
- [ ] No arbitrary SQL or shell access
- [ ] Authorization, validation, privacy and pagination on all tools
- [ ] Acceptance test: "Find me 10 PWD contractors in Bankura and their contact details."
  - [ ] Uses real PWD award records
  - [ ] Filters project district = Bankura
  - [ ] Unique contractors, up to 10
  - [ ] Names, registered locations, award history
  - [ ] Verified phone and email where available
  - [ ] Award evidence
  - [ ] Profile links
  - [ ] Explains the limitation when fewer than 10 are found
  - [ ] Nothing fabricated
- [ ] UI: chat history, suggested questions, streaming
- [ ] UI: structured tender cards, contractor tables
- [ ] UI: citations and expandable evidence
- [ ] UI: follow-up actions (save, share, export)
- [ ] Persistent AI entry point on all pages

## 15. Document vault
- [ ] Collects NIT, BOQ, specs, drawings, annexures, corrigenda, conditions, awards and work orders
- [ ] In-browser PDF viewer
- [ ] Mobile preview
- [ ] Single download
- [ ] Download all (ZIP)
- [ ] Document search
- [ ] Version history
- [ ] File type and size shown
- [ ] Download status
- [ ] Original source links
- [ ] Integrity (SHA-256)
- [ ] AI document analysis
- [ ] Sharing where permitted
- [ ] S3 private buckets and signed short-lived URLs
- [ ] Malware scanning
- [ ] Safe archive extraction
- [ ] Size limits and content type checks
- [ ] Failure reason and official link shown when retrieval fails
- [ ] Split-screen document workspace (PDF on one side, AI panels on the other)
- [ ] Citation click jumps to the page
- [ ] Full-screen view

## 16. Sharing system
- [ ] WhatsApp one-click on every tender card and row
- [ ] Share button on every tender card and row
- [ ] Copy Link on every tender card and row
- [ ] Present on dashboard, search, detail, AI recs, saved, pipeline, comparison, chatbot, historical and mobile
- [ ] Share buttons never hidden in menus
- [ ] Message uses real data, labels estimates and omits blanks
- [ ] Share panel: WhatsApp, link, summary, email, Telegram, native, PDF, image, document link
- [ ] Only supported channels shown
- [ ] Copy confirmations
- [ ] Formats: Quick, Detailed, AI Summary, Document, Custom (field selection)
- [ ] Image cards: portrait and landscape, with logo, QR code and verification date
- [ ] PDF summary labelled as not official
- [ ] Permanent public URL /tender/[slug]
- [ ] Viewable without login
- [ ] Expired and cancelled links stay live with updated status
- [ ] Open Graph metadata
- [ ] Dynamic preview images
- [ ] Canonical URLs
- [ ] Android App Links
- [ ] iOS Universal Links
- [ ] Bulk share: combined summary, shortlist link, comparison PDF, copy and export
- [ ] Contractor sharing with privacy controls
- [ ] Native Android and iOS share sheets
- [ ] Never auto-sends
- [ ] Never includes private notes, financials or tokens

## 17. Authentication, accounts and teams
- [ ] Email and password signup
- [ ] Email verification
- [ ] Mobile OTP login
- [ ] Google Sign-In
- [ ] Password reset
- [ ] MFA
- [ ] Secure sessions
- [ ] Logout from all devices
- [ ] Account deletion
- [ ] Data export
- [ ] Cognito (or equivalent)
- [ ] Role-based access control (11 roles)
- [ ] No paid user tiers
- [ ] Company profile with all fields (GSTIN, PAN, Udyam, NSIC, turnover, experience, etc.)
- [ ] Encrypted sensitive data
- [ ] Multiple company profiles
- [ ] Team invitations
- [ ] Role management
- [ ] Task assignment
- [ ] Private notes
- [ ] Comments
- [ ] Activity history
- [ ] Company data isolation

## 18. Bid management, calendar and notifications
- [ ] Kanban view
- [ ] Table view
- [ ] 13 default stages
- [ ] Custom stages
- [ ] Drag and drop
- [ ] Notes
- [ ] Assignments
- [ ] Priorities
- [ ] Internal deadlines
- [ ] Attachments
- [ ] Checklists
- [ ] Activity log
- [ ] Bulk actions
- [ ] AI bid assistant (checklist, missing docs, clarification questions, cover letter, declarations, schedule, pre-bid questions)
- [ ] Human review required; never auto-submits; never fabricates credentials
- [ ] Calendar of deadlines, pre-bid, openings and internal dates
- [ ] Reminders at 7d, 3d, 48h, 24h, 6h and 1h
- [ ] Reminders reschedule when deadlines change
- [ ] Channels: in-app, email, push, SMS, WhatsApp Business (with consent)
- [ ] 13 alert types (new match, high value, EMD-exempt, district, deadline, extension, corrigendum, cancel, award, docs, AI done, contractor award, saved search)
- [ ] Instant, daily and weekly digests
- [ ] Quiet hours
- [ ] Preferences
- [ ] Duplicate prevention

## 19. Analytics and map
- [ ] Active, new and closing-today counts
- [ ] Disclosed versus estimated value (kept separate)
- [ ] District, department and category breakdowns
- [ ] Budget distribution
- [ ] Monthly trends
- [ ] Cancellation rate
- [ ] Award trends and concentration
- [ ] Recent and largest awards
- [ ] Multi-district and multi-department contractors
- [ ] Newly observed contractors
- [ ] Historical research (similar tenders, budgets, EMD, winners, frequency, patterns)
- [ ] Recurring procurement predictions labelled as predictions
- [ ] Coverage and methodology disclosed
- [ ] Interactive map of all 23 districts
- [ ] Map shows tenders, values, awards, departments, contractors and recent awards
- [ ] Click district opens filtered results
- [ ] Hover and touch interactions
- [ ] Licensed boundary data
- [ ] Dashboard: greeting, global and AI search, KPIs, matches, awards, deadlines, saved updates, map, trends, recently viewed
- [ ] Configurable widgets
- [ ] Source freshness shown
- [ ] All metrics from real data

## 20. Web UI and UX
- [ ] Distinct logo and app icon
- [ ] Light and dark themes (plus system)
- [ ] Inter font
- [ ] Tabular numerals
- [ ] WCAG 2.2 AA
- [ ] Reduced-motion support
- [ ] About 20 reusable components (buttons through error states)
- [ ] Collapsible sidebar
- [ ] Sticky header
- [ ] Global search
- [ ] AI access
- [ ] Notifications
- [ ] Profile menu
- [ ] Right-side drawers
- [ ] Navigation: Overview, Explore Tenders, AI Matches, Contractor Intelligence, Tender Results, Market Intelligence, TenderGuru AI
- [ ] Workspace nav: Saved Tenders, Saved Contractors, Bid Pipeline, Calendar, Alerts
- [ ] Account nav: Company Profile, Team, Settings, Help
- [ ] No pricing or billing in navigation
- [ ] Discovery page: filter sidebar, results, preview drawer
- [ ] Filter presets
- [ ] Active filter chips
- [ ] Sorting
- [ ] Bulk selection
- [ ] Tender card shows 14 data points
- [ ] Card actions: View, WhatsApp, Share, Bookmark, Download, AI Summary
- [ ] Card extras: Compare, Add to Pipeline, Official Source
- [ ] Tender detail page: header, financial overview, sticky actions
- [ ] 12 tabs: Overview, AI Summary, Eligibility, Payment, Risk, Documents, BOQ, Corrigenda, Ask AI, Similar, Winners, Awards
- [ ] Contractor UI: cards, table, drawer, comparison, call/email/website/save/share
- [ ] No fake logos or badges
- [ ] Command palette (Ctrl+K / Cmd+K)
- [ ] Recently viewed
- [ ] Keyboard navigation
- [ ] Skeletons, empty states, error states and retry
- [ ] Lazy loading
- [ ] Code splitting
- [ ] Virtualized lists
- [ ] Debounced search
- [ ] Request cancellation

## 21. Mobile apps
- [ ] Not a WebView wrapper
- [ ] Bottom tabs: Home, Tenders, Contractors, AI, Profile
- [ ] Mobile dashboard
- [ ] Native login
- [ ] Tender search
- [ ] Filter bottom sheets
- [ ] Tender cards with one-tap WhatsApp
- [ ] Native share sheets
- [ ] Contractor search and profiles
- [ ] TenderGuru AI
- [ ] Document preview and download
- [ ] Saved tenders and contractors
- [ ] Pipeline
- [ ] Calendar
- [ ] Push notifications
- [ ] Deep links
- [ ] Secure storage
- [ ] Offline cache
- [ ] Stale-data indicators
- [ ] One-handed layout
- [ ] Build configs and publishing guide

## 22. Super Admin portal
- [ ] Dashboard with the 16 metrics
- [ ] Tender: search, correction, financial verification, AI review, merge, unmerge, reprocess, source refresh, categories, district mapping, history
- [ ] Contractor: management, identity queue, duplicates, awards, contact verification, corrections, coverage
- [ ] Source: add, verify, enable, polling, rate limits, sync, logs, failed jobs, verification tasks, sessions, historical extraction
- [ ] User: search, status, roles, companies, suspend, restore, usage controls, security activity
- [ ] No billing or subscription admin
- [ ] Claude key management: primary and fallback keys
- [ ] Claude key management: secure replace and live verify before activation
- [ ] Claude key management: model selection and test
- [ ] Claude key management: AI feature controls
- [ ] Claude key management: daily token, daily spend and monthly spend limits
- [ ] Claude key management: per-user and per-feature limits
- [ ] Claude key management: kill switch
- [ ] Secrets Manager and KMS
- [ ] Masked keys
- [ ] No plaintext logs
- [ ] MFA and re-authentication
- [ ] Zero-downtime rotation
- [ ] Version-based cache invalidation (no shared dirty flag)
- [ ] Concurrent rotation protection
- [ ] Controlled fallback
- [ ] Audit logs
- [ ] AI usage tracking (input, output, cached tokens, per model, user and feature)
- [ ] Cost tracking (per request, daily, monthly)
- [ ] Atomic spend reservations
- [ ] Reconciliation
- [ ] Document hash caching and summary reuse
- [ ] Concurrency limits
- [ ] Async AI processing
- [ ] Deterministic extraction before AI

## 23. Backend, database and API
- [ ] FastAPI, SQLAlchemy, Alembic and async Postgres
- [ ] About 35 modules (modular monolith)
- [ ] Independent workers (discovery, ingestion, documents, awards, contractors, AI, notifications, share artifacts)
- [ ] SQS queues with DLQs
- [ ] EventBridge schedules
- [ ] PostgreSQL 16 is the system of record
- [ ] Table groups: identity, registry, tender, awards and contractors, documents and AI, workflows, sharing, admin
- [ ] Primary keys, foreign keys, unique and check constraints
- [ ] Indexes
- [ ] Decimal money
- [ ] Timezone-aware timestamps
- [ ] Tenant isolation
- [ ] Auditable corrections
- [ ] Safe migrations with rollback
- [ ] Transactional outbox
- [ ] About 55 endpoint groups under /api/v1
- [ ] Auth and authorization on all endpoints
- [ ] Validation
- [ ] Response schemas
- [ ] Pagination
- [ ] Rate limits
- [ ] Standard errors
- [ ] Correlation IDs
- [ ] OpenAPI docs
- [ ] Typed API clients
- [ ] Live tender pipeline (23 steps)
- [ ] Historical award pipeline (16 steps)
- [ ] Sharing pipeline (10 steps)
- [ ] All jobs idempotent

## 24. Security and privacy
- [ ] JWT signature, issuer, audience and expiry checks
- [ ] MFA for privileged users
- [ ] Privilege escalation prevention
- [ ] Protection against SQL injection, XSS, CSRF, SSRF, IDOR, brute force, credential stuffing and malicious uploads
- [ ] Prompt injection protection
- [ ] Dependency scanning
- [ ] Worker network restrictions
- [ ] Private IP and metadata endpoint blocking
- [ ] Redirect validation
- [ ] Sandboxed document parsing
- [ ] Contractor privacy controls and anti-abuse limits
- [ ] Data retention policy
- [ ] Share-link field allowlists
- [ ] Least-privilege IAM
- [ ] KMS encryption
- [ ] TLS
- [ ] CloudTrail
- [ ] WAF
- [ ] No credentials in logs or code
- [ ] Standard error codes
- [ ] No stack traces exposed

## 25. AWS infrastructure and operations
- [ ] Region ap-south-1
- [ ] VPC with public, private and database subnets across multiple AZs
- [ ] Security groups and VPC endpoints
- [ ] ECS Fargate and ECR
- [ ] ALB
- [ ] CloudFront
- [ ] WAF
- [ ] RDS
- [ ] OpenSearch
- [ ] ElastiCache
- [ ] S3
- [ ] SQS and DLQs
- [ ] EventBridge
- [ ] Cognito
- [ ] SES and SNS
- [ ] Route 53 and ACM
- [ ] Secrets Manager and KMS
- [ ] DB, search and cache never public
- [ ] Terraform for dev, staging and prod
- [ ] Configurable sizing
- [ ] No hardcoded secrets or account IDs
- [ ] Terraform validated
- [ ] No paid infra provisioned without authorization
- [ ] CloudWatch dashboards and alarms
- [ ] Structured logs and tracing
- [ ] Backups and point-in-time recovery
- [ ] S3 versioning and lifecycle
- [ ] Disaster recovery with RTO and RPO
- [ ] Restore tested
- [ ] Performance: search p95 under 300 ms, cached detail under 500 ms, 99.9% availability target (measured)
- [ ] Horizontal scaling of all workers
- [ ] Graceful degradation

## 26. CI/CD
- [ ] Backend lint, type check and unit tests
- [ ] API integration tests
- [ ] Frontend lint, type check and component tests
- [ ] Production build
- [ ] Mobile validation
- [ ] Docker builds
- [ ] Dependency, secret and container scans
- [ ] Terraform validate
- [ ] Staging deploy
- [ ] DB migrations
- [ ] Smoke tests
- [ ] Production deploy with manual approval
- [ ] Rollback
- [ ] AWS OIDC auth

## 27. Testing (must actually be executed)
- [ ] Unit, integration, API contract and migration tests
- [ ] Component, E2E, mobile and visual regression tests
- [ ] Auth, authorization and tenant isolation tests
- [ ] Connector, dedup, budget, award, contractor and contact tests
- [ ] AI, document, notification and sharing tests
- [ ] Key rotation concurrency tests
- [ ] Load, security and backup restore tests
- [ ] Fixture tests clearly separated from live-source tests
- [ ] Financial tests (official over estimate, ₹20,000 and ₹1,00,000 cases, zero, negative, missing, explicit %, capped, exempt, formatting, decimals, labels)
- [ ] Ingestion tests (duplicates, changed HTML, missing fields, timeouts, rate limits, CAPTCHA, recovery, session expiry, document failures, worker crash, retries, duplicate delivery, corrigendum, deadline change, cancellation, archives, multi-district, mapping)
- [ ] Award tests (extraction, L1 vs confirmed, multiple contractors and awards, JVs, dedup, cancellation, amendments, filters, contacts, statistics)
- [ ] AI tests (structured output, invalid JSON, missing citations, wrong numbers, timeouts, rate limits, key failure, fallback, spend limits, concurrency, injection, unknown info, NL search, tool authorization, citation accuracy)
- [ ] Sharing tests (all buttons, WhatsApp encoding, estimated labels, public URLs, expired and cancelled, PDF, image, QR, bulk, Open Graph, privacy, tokens)
- [ ] UI QA at 360, 390, 768, 1024, 1440 and 1920 px
- [ ] Every button works
- [ ] No overflow, clipping or console errors
- [ ] Dark mode, loading, empty and error states verified
- [ ] Accessibility verified

## 28. Repository and deliverables
- [ ] Monorepo "tenderguru" with the specified structure
- [ ] README
- [ ] .env.example
- [ ] Dockerfiles and docker-compose
- [ ] Lockfiles and pinned dependencies
- [ ] Seed data (districts, departments, categories, sources)
- [ ] Config validation
- [ ] Fixtures clearly labelled and excluded from production
- [ ] IMPLEMENTATION_STATUS.md
- [ ] REQUIREMENTS_TRACEABILITY.md
- [ ] TEST_RESULTS.md
- [ ] SOURCE_COVERAGE.md
- [ ] KNOWN_ISSUES.md
- [ ] DEPLOYMENT.md
- [ ] Local dev environment runnable
- [ ] Security assessment
- [ ] UI/UX inspection report
- [ ] Env variable docs
- [ ] AWS deployment steps
- [ ] Admin manual
- [ ] Historical coverage report
- [ ] Backup and recovery guide
- [ ] Rollback guide
- [ ] AWS cost estimate
- [ ] Production acceptance checklist
- [ ] Limitations and external dependencies documented
- [ ] Downloadable repo archive

## 29. Production acceptance gates
- [ ] All mandatory features implemented
- [ ] No open critical or high security defects
- [ ] Tests executed and critical E2E flows passing
- [ ] Web build, mobile builds and migrations validated
- [ ] Terraform validated
- [ ] Live connectors tested on authorized sources
- [ ] Historical award extraction validated
- [ ] Contractor identity resolution tested
- [ ] Contact provenance verified
- [ ] Claude integration tested with a real key
- [ ] Auth and tenant isolation verified
- [ ] Document security and sharing verified
- [ ] Public links verified
- [ ] Backup restore tested
- [ ] Monitoring and alerts live
- [ ] Deploy and rollback validated
- [ ] Source coverage limits documented
- [ ] UI/UX inspection completed
- [ ] No subscription or billing code anywhere
- [ ] No claims of zero bugs, 100% coverage or complete winner identification
