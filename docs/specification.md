# TENDERGURU
# FINAL MASTER DEVELOPMENT PROMPT
## Complete Functional Specification, PRD, TRD, UI/UX and Production Engineering Requirements

---

## PRODUCT IDENTITY

- Product Name: TenderGuru
- Tagline: Discover. Analyze. Bid Smarter.
- Product Type: Advanced AI-Powered Procurement Intelligence Platform
- Primary Market: West Bengal, India
- Coverage Objective: A2Z West Bengal Tenders
- Application Language: English
- Web Application: Required
- Android Application: Required
- iOS Application: Required
- Super Admin Portal: Required
- Hosting: Amazon Web Services
- Primary AWS Region: Mumbai — ap-south-1
- AI Provider: Anthropic Claude API
- Subscription System: Not Required
- Payment Gateway: Not Required
- Billing System: Not Required
- Bengali Intelligence: Not Required
- Development Delivery Roadmap: Not Required

---

# PART 1 — MASTER DEVELOPMENT INSTRUCTIONS

## 1.1 Your Role

Act as an experienced multidisciplinary product engineering organization consisting of:

- Chief Technology Officer
- Principal Software Architect
- Senior Full-Stack Engineers
- Senior Mobile Application Engineers
- AWS Solutions Architects
- Data Engineers
- Procurement Data Extraction Specialists
- Artificial Intelligence Engineers
- Database Architects
- Search Engine Engineers
- Senior Product Designers
- UI/UX Specialists
- Cybersecurity Engineers
- DevOps Engineers
- Quality Assurance Engineers
- Procurement Domain Specialists

Your responsibility is to design, develop, test and prepare TenderGuru for real-world production deployment on AWS.

Build a commercially usable, advanced, scalable and secure application.

## 1.2 Mandatory Development Instructions

- Build actual working applications.
- Do not deliver a static website.
- Do not deliver a mock-only dashboard.
- Do not deliver an incomplete prototype as the final product.
- Do not replace implementation with a development roadmap.
- Implement working frontend, backend, database, mobile applications and infrastructure.
- Implement comprehensive automated testing.
- Fix discovered defects and rerun tests.
- Make reasonable technical decisions independently.
- Maintain consistent architecture throughout the repository.
- Use real procurement records obtained through legitimate sources.
- Never fabricate tender records or contractor information.
- Never invent government API endpoints.
- Never represent demonstration data as production data.
- Never expose sensitive credentials.
- Do not leave mandatory features as placeholder buttons.
- Provide complete source code.
- Provide complete AWS deployment instructions.
- Clearly identify external credentials, permissions and infrastructure access required.
- Do not claim zero bugs or production readiness without validation.

The platform owner should be able to configure and deploy the application without having to write application code.

---

# PART 2 — PRODUCT REQUIREMENTS DOCUMENT

## 2.1 Product Vision

TenderGuru must become the most comprehensive and intelligent procurement research platform for West Bengal.

Users should no longer need to manually visit hundreds of government procurement websites to find tenders, download documents, understand eligibility, identify previous winners or research contractors.

TenderGuru must combine:

1. Live Tender Intelligence
2. Historical Tender Intelligence
3. Contractor Intelligence
4. Tender Award Intelligence
5. Claude AI Document Intelligence
6. Global Conversational AI
7. Procurement Market Intelligence
8. Smart Opportunity Recommendations
9. Bid Management
10. Document Management
11. Instant Tender Sharing
12. Automated Notifications

## 2.2 Primary Objective

COVER ALL WEST BENGAL TENDERS.

The platform must continuously discover and monitor every legitimately accessible procurement source relevant to West Bengal.

Do not restrict coverage to one government website.

Include tenders issued by state government, central government, municipalities, panchayats, public sector enterprises, educational institutions, healthcare institutions, utilities and other procurement organizations.

A tender is relevant if its project location, delivery destination, work execution location or procurement beneficiary is in West Bengal, regardless of where the issuing organization is headquartered.

Treat comprehensive coverage as a measurable objective rather than an unsupported marketing claim.

## 2.3 Target Users

- Government contractors
- Civil contractors
- Electrical contractors
- Road construction companies
- Infrastructure companies
- Manufacturers
- Government suppliers
- MSMEs
- Equipment dealers
- Material suppliers
- Pharmaceutical companies
- Medical equipment suppliers
- IT companies
- Security agencies
- Manpower agencies
- Housekeeping agencies
- Consultancy firms
- Subcontractors
- Business development professionals
- Procurement researchers
- Bid management teams

## 2.4 Problems to Solve

- Fragmented tender information
- Missed tender opportunities
- Complicated government websites
- Missing tender budgets
- Difficult tender documents
- Unclear eligibility
- Unclear payment terms
- Missed deadlines
- Duplicate tenders
- Difficulty finding previous winners
- Difficulty finding contractors
- Difficulty finding business contact details
- Poor mobile experience
- Complicated document downloads
- Difficult tender sharing
- Limited historical procurement intelligence
- Lack of personalized recommendations

---

# PART 3 — NO SUBSCRIPTION OR BILLING FUNCTIONALITY

TenderGuru must be completely subscription-free.

All registered users must receive access to all standard platform functionality.

Do not implement:

- Subscription plans
- Paid memberships
- Payment gateways
- Billing systems
- Pricing pages
- Recurring payments
- Trial periods
- Subscription expiry
- Premium memberships
- Upgrade buttons
- Feature paywalls
- Paid contractor contact access
- Paid document downloads
- Subscription-based AI limits
- Monetization functionality

Do not create subscription-related database tables, APIs, frontend components or administration modules.

Retain technical rate limits, abuse prevention, AI expenditure controls and infrastructure cost controls solely for operational stability.

Administrative functionality must remain restricted through role-based permissions.

---

# PART 4 — COMPLETE WEST BENGAL GOVERNMENT DEPARTMENT COVERAGE

## 4.1 Government Department Master Registry

Use the official West Bengal government department directory as the authoritative starting point.

https://wb.gov.in/government-departments-page.aspx

Initialize and verify the following 54 departmental entries:

1. Agricultural Marketing
2. Agriculture
3. Animal Resources Development
4. Backward Classes Welfare
5. Consumer Affairs
6. Co-operation
7. Correctional Administration
8. Disaster Management and Civil Defence
9. Environment
10. Finance
11. Fire and Emergency Services
12. Fisheries
13. Food and Supplies
14. Food Processing Industries and Horticulture
15. Forests
16. Health and Family Welfare
17. Higher Education
18. Home and Hill Affairs
19. Housing
20. Industry, Commerce and Enterprises
21. Information and Cultural Affairs
22. Information Technology and Electronics
23. Irrigation and Waterways
24. Judicial
25. Labour
26. Land and Land Reforms and Refugee Relief and Rehabilitation
27. Law
28. Mass Education Extension and Library Services
29. Micro, Small and Medium Enterprises and Textiles
30. Minority Affairs and Madrasah Education
31. Non-Conventional and Renewable Energy Sources
32. North Bengal Development
33. Panchayats and Rural Development
34. Parliamentary Affairs
35. Paschimanchal Unnayan Affairs
36. Personnel and Administrative Reforms
37. Planning and Statistics
38. Power
39. Programme Monitoring
40. Public Enterprises and Industrial Reconstruction
41. Public Health Engineering
42. Public Works
43. School Education
44. Science and Technology and Biotechnology
45. Self Help Group and Self Employment
46. Sundarban Affairs
47. Technical Education, Training and Skill Development
48. Tourism
49. Transport
50. Tribal Development
51. Urban Development and Municipal Affairs
52. Water Resources Investigation and Development
53. Women and Child Development and Social Welfare
54. Youth Services and Sports

Reconcile this initial registry against the latest official directory.

## 4.2 Department Hierarchy

Implement:

Government Type → Department → Directorate → Organization → Region → Circle → Division → Subdivision → Section → Procurement Authority

Discover and maintain all:

- Directorates
- Boards
- Corporations
- Commissions
- Autonomous institutions
- Government societies
- Regional offices
- District offices
- Engineering divisions
- Subdivisions
- Government undertakings
- Procurement authorities

Support historical department names, aliases, administrative restructuring, renamed departments and newly created departments.

Do not permanently hardcode the organizational hierarchy.

---

# PART 5 — COMPLETE PROCUREMENT SOURCE COVERAGE

## 5.1 Primary Procurement Portals

Mandatory source discovery and integration targets:

- West Bengal e-Procurement: https://wbtenders.gov.in
- New West Bengal e-Procurement: https://tenders.wb.gov.in
- Government e-Marketplace: https://gem.gov.in
- GeM public bids: https://bidplus.gem.gov.in
- Central Public Procurement Portal: https://eprocure.gov.in
- Indian Railways procurement: https://ireps.gov.in
- West Bengal PMGSY: https://pmgsytenderswb.gov.in
- CPWD: https://cpwd.gov.in
- NHAI: https://nhai.gov.in
- MSTC: https://www.mstcecommerce.com
- Government Open Data: https://data.gov.in
- West Bengal Government: https://wb.gov.in

Verify each URL and access method before implementing its connector.

Monitor both West Bengal e-procurement portals, including historical records and departmental migrations.

These URLs are discovery targets, not assumed API endpoints.

## 5.2 State Infrastructure and Development

Include:

- PWD
- PHE
- Irrigation and Waterways
- West Bengal Housing Board
- West Bengal Police Housing and Infrastructure Development Corporation
- West Bengal State Rural Development Agency
- WBIDC
- WBIIDC
- WEBEL
- WB HIDCO
- KMDA
- NKDA
- Haldia Development Authority
- Siliguri Jalpaiguri Development Authority
- Asansol Durgapur Development Authority
- Digha Sankarpur Development Authority
- Tarapith Rampurhat Development Authority
- Every other relevant development authority

## 5.3 Municipal Procurement

Cover every municipal corporation, municipality, notified area authority and urban local body.

Include:

- Kolkata Municipal Corporation
- Howrah Municipal Corporation
- Bidhannagar Municipal Corporation
- Chandernagore Municipal Corporation
- Siliguri Municipal Corporation
- Asansol Municipal Corporation
- Durgapur Municipal Corporation

Discover all remaining municipalities from official directories.

## 5.4 District and Rural Procurement

Cover:

- All district administration websites
- District Magistrate offices
- Zilla Parishads
- Panchayat Samitis
- Gram Panchayats
- BDO offices
- SDO offices
- District rural development agencies
- District engineering departments
- Gorkhaland Territorial Administration
- All other local procurement authorities

## 5.5 Electricity and Energy

Include:

- WBSEDCL
- WBSETCL
- WBPDCL
- Durgapur Projects Limited
- WBREDA
- DVC
- NTPC
- Power Grid Corporation
- CESC publicly available procurement
- Other power generation companies
- Electricity distribution companies
- Renewable energy agencies

## 5.6 Railways and Transportation

Include:

- Eastern Railway
- South Eastern Railway
- Northeast Frontier Railway projects in West Bengal
- Metro Railway Kolkata
- Chittaranjan Locomotive Works
- RVNL
- IRCON
- RITES
- DFCCIL
- WBTC
- SBSTC
- NBSTC
- Other transport authorities

## 5.7 Coal, Steel and Heavy Industry

Include:

- Coal India
- Eastern Coalfields
- SAIL
- Durgapur Steel Plant
- IISCO Steel Plant
- Hindustan Copper
- BHEL
- Braithwaite
- Andrew Yule
- Balmer Lawrie
- Garden Reach Shipbuilders and Engineers
- Other relevant public sector enterprises

## 5.8 Oil, Gas, Ports and Airports

Include:

- Indian Oil
- BPCL
- HPCL
- GAIL
- ONGC
- Syama Prasad Mookerjee Port
- Haldia Dock Complex
- Inland Waterways Authority of India
- Airports Authority of India
- Other relevant infrastructure operators

## 5.9 Healthcare and Medical Procurement

Include:

- West Bengal Medical Services Corporation
- Central Medical Stores
- Government hospitals
- District hospitals
- Subdivisional hospitals
- Government medical colleges
- AIIMS Kalyani
- ESIC hospitals
- Railway hospitals
- Government-funded healthcare institutions
- Medical research organizations

## 5.10 Education and Research

Include:

- IIT Kharagpur
- IIM Calcutta
- NIT Durgapur
- IISER Kolkata
- Indian Statistical Institute Kolkata
- Bose Institute
- CSIR institutions
- Jadavpur University
- University of Calcutta
- University of Burdwan
- University of North Bengal
- Kalyani University
- Visva-Bharati
- All other central and state universities
- Government colleges
- Government schools
- Technical education institutions
- Government-funded research laboratories

## 5.11 Agriculture and Food Procurement

Include:

- West Bengal Agro Industries Corporation
- West Bengal State Warehousing Corporation
- Food Corporation of India
- Agricultural marketing boards
- Regulated market committees
- BENFISH
- Dairy federations
- Cooperative institutions
- Fisheries development organizations
- Agricultural research institutions

## 5.12 Defence and Public Administration

Include legitimately accessible public procurement notices from:

- Military Engineer Services
- Defence establishments
- Public ordnance enterprises
- BSF
- CRPF
- CISF
- SSB
- West Bengal Police
- Kolkata Police
- Correctional institutions
- Fire and Emergency Services
- Courts
- Government secretariats

## 5.13 Other Procurement Sources

Include:

- India Post
- BSNL
- Government banks
- Public insurance companies
- Statutory commissions
- Government societies
- Government-funded organizations
- Public utilities
- Independent departmental tender websites
- Official procurement bulletins
- Official newspaper tender notices
- Public tender PDF repositories
- Public contract award repositories
- Official procurement datasets

Commercial tender aggregators may be integrated only through authorized APIs, licenses or data-sharing arrangements.

## 5.14 Dynamic Source Discovery Engine

Create a continuously maintained source registry.

Automatically discover additional sources from official government directories, organization websites, departmental procurement pages, archive pages, award publications and administrator-approved submissions.

Every source must store:

- Source ID
- Source name
- Official domain
- Parent organization
- Parent department
- Government type
- Geographic coverage
- Tender listing URL
- Archive URL
- Award result URL
- Document repository URL
- Access method
- Authorization requirements
- CAPTCHA requirements
- Polling interval
- Rate limits
- Connector status
- Last successful synchronization
- Historical coverage
- Source health
- Data completeness

Do not assume that a discovered source is integrated successfully.

---

# PART 6 — TENDER INGESTION AND DATA EXTRACTION

## 6.1 Supported Procurement Types

Support:

- NIT
- NIQ
- EOI
- RFP
- RFQ
- RFI
- Open tenders
- Publicly accessible limited tenders
- Public single tender notices
- E-auctions
- Reverse auctions
- Rate contracts
- Empanelment
- Annual maintenance contracts
- Supply contracts
- Service contracts
- Consultancy contracts
- EPC contracts
- Re-tenders
- Corrigenda
- Cancellation notices
- Financial bid results
- Award of Contract notices
- Work orders
- Letters of Acceptance
- Letters of Award

## 6.2 Source Connector Architecture

Implement independent adapters for:

- Official APIs
- Authorized data feeds
- RSS
- Public HTML pages
- JavaScript-rendered pages
- PDF notices
- Excel files
- CSV datasets
- Authorized browser sessions
- Manual verification workflows

Each connector must implement discovery, pagination, incremental synchronization, metadata extraction, document extraction, historical archive extraction, award extraction, rate limiting, error handling, retries, health checks and recovery checkpoints.

## 6.3 Tender Data Fields

Extract:

- Tender title
- Tender reference number
- Tender ID
- Source tender ID
- Original source URL
- Procurement source
- Government type
- Issuing organization
- Department
- Directorate
- Circle
- Division
- Subdivision
- Procurement authority
- Work description
- Work category
- Work subcategory
- Procurement type
- Project state
- Project districts
- Project blocks
- Municipality
- Project location
- PIN code
- Publication date
- Document download dates
- Bid submission start date
- Bid submission deadline
- Technical bid opening
- Financial bid opening
- Pre-bid meeting
- Official tender value
- Estimated tender value
- EMD amount
- EMD percentage
- Tender fee
- Processing fee
- EMD exemption
- MSME exemption
- Startup exemption
- Completion period
- Contract duration
- Bid validity
- Eligibility criteria
- Required documents
- Payment terms
- Security deposit
- Performance guarantee
- Tender status
- Corrigendum status
- Public procurement contact details
- Tender documents
- BOQ files
- Published award information
- Extraction timestamp
- Last verification timestamp

Preserve raw source data alongside normalized values.

## 6.4 West Bengal Relevance Detection

Identify relevance through:

- Explicit state fields
- District names
- Project locations
- Consignee locations
- Delivery destinations
- Work execution addresses
- PIN code mappings
- Department jurisdiction
- Tender documents
- AI-assisted geographic extraction

Support multi-district and statewide tenders.

## 6.5 Automatic Synchronization

Use configurable source-specific polling.

Suggested targets where permitted:

- Major procurement portals: every 15–30 minutes
- Corrigenda: every 15 minutes
- Smaller sources: configurable
- Historical archives: controlled background processing
- Award results: periodic synchronization

Implement:

- Conditional HTTP requests
- Content hashing
- Incremental synchronization
- Exponential backoff
- Retry limits
- Distributed locks
- Idempotency
- Dead-letter queues
- Recovery checkpoints
- Circuit breakers
- Duplicate job prevention

Never overload source websites.

## 6.6 CAPTCHA Detection and Authorized Verification

Create a dedicated backend verification module.

Detect:

- Image CAPTCHA
- Text CAPTCHA
- Interactive challenges
- Login requirements
- Expired sessions
- JavaScript verification
- Rate limiting
- Access-denied responses

When verification is required:

1. Pause the extraction job.
2. Preserve its checkpoint.
3. Create a verification task.
4. Notify an authorized operator.
5. Open an isolated authorized browser session.
6. Complete verification through permitted methods.
7. Securely retain the authorized session where permitted.
8. Resume extraction.
9. Record verification events.
10. Update source health.

Support automated CAPTCHA verification integrations only where explicitly authorized by the source.

Do not bypass access restrictions or website security controls.

Where automated access is unavailable, support official API requests, authorized data feeds and operator-assisted verification.

## 6.7 Source Coverage Monitoring

Track:

- Discovered sources
- Active connectors
- Healthy connectors
- Failed connectors
- Sources requiring verification
- Sources requiring authorization
- Unsupported sources
- Last successful synchronization
- Tenders collected per source
- Awards collected per source
- Historical coverage
- Metadata completeness
- Document download success
- Extraction errors

Maintain an auditable coverage inventory.

---

# PART 7 — NORMALIZATION, DEDUPLICATION AND VERSIONING

Deduplicate tenders using:

- Tender reference number
- Source tender ID
- Issuing authority
- Organization hierarchy
- Normalized title
- Project location
- Publication date
- Closing date
- EMD
- Document hash
- Description similarity

Use deterministic matching followed by controlled fuzzy matching.

Never merge unrelated tenders solely because their titles are similar.

Preserve all source records, source URLs, original documents and historical versions.

Track changes to:

- Deadlines
- Tender value
- EMD
- Tender fee
- Scope
- Eligibility
- Documents
- BOQ
- Payment conditions
- Completion period
- Cancellation
- Award status

Provide administrative merge and unmerge tools.

Show users old values, new values, effective dates and source evidence.

---

# PART 8 — AUTOMATIC BUDGET ESTIMATION

## 8.1 Official Budget Priority

Always display a verified official budget when available.

Label it:

Official Budget

## 8.2 EMD × 50 Formula

When the official tender value is unavailable and a suitable positive EMD amount is available, assume EMD equals 2% of tender value.

Estimated Budget = EMD Amount × 50

Examples:

- ₹2,000 EMD = ₹1,00,000 estimated budget
- ₹5,000 EMD = ₹2,50,000 estimated budget
- ₹10,000 EMD = ₹5,00,000 estimated budget
- ₹20,000 EMD = ₹10,00,000 estimated budget
- ₹50,000 EMD = ₹25,00,000 estimated budget
- ₹1,00,000 EMD = ₹50,00,000 estimated budget
- ₹2,00,000 EMD = ₹1,00,00,000 estimated budget
- ₹10,00,000 EMD = ₹5,00,00,000 estimated budget

Display:

Estimated Budget

Tooltip:

“Calculated using EMD × 50, assuming EMD equals 2% of project value. Actual tender value may differ.”

## 8.3 Explicit EMD Percentage

If the tender specifies a different EMD percentage, calculate:

Estimated Budget = EMD Amount ÷ (EMD Percentage ÷ 100)

Use the explicitly stated percentage instead of the default assumption.

## 8.4 Exceptions

Do not generate misleading estimates for:

- Zero EMD
- Negative EMD
- Missing EMD
- Fixed EMD unrelated to project value
- Capped EMD
- Ambiguous EMD
- Exempt tenders without a disclosed base EMD

## 8.5 Claude Document-Based Budget Extraction

Analyze NIT and related documents to identify officially disclosed estimated contract values, project costs and schedule values.

Require source document and page-level evidence.

When a verified official value is discovered, replace the displayed estimate with the official value while retaining estimation history.

If no reliable budget is available, display:

Budget Not Disclosed

## 8.6 Financial Data Rules

- Use decimal arithmetic.
- Store INR amounts accurately.
- Support Indian numbering formats.
- Support lakh and crore display.
- Preserve original values.
- Store estimation formulas.
- Distinguish official, estimated and awarded values.
- Never generate arbitrary financial figures.

---

# PART 9 — ADVANCED SMART SEARCH AND FILTERS

## 9.1 District Filters

Support all 23 West Bengal districts:

1. Alipurduar
2. Bankura
3. Birbhum
4. Cooch Behar
5. Dakshin Dinajpur
6. Darjeeling
7. Hooghly
8. Howrah
9. Jalpaiguri
10. Jhargram
11. Kalimpong
12. Kolkata
13. Malda
14. Murshidabad
15. Nadia
16. North 24 Parganas
17. Paschim Bardhaman
18. Paschim Medinipur
19. Purba Bardhaman
20. Purba Medinipur
21. Purulia
22. South 24 Parganas
23. Uttar Dinajpur

Support multi-district selection, statewide tenders, unknown districts, blocks, municipalities, PIN codes and project locations.

Maintain the district registry against official administrative changes.

## 9.2 Department Filters

- Government type
- Department
- Directorate
- Organization
- Circle
- Division
- Subdivision
- Procurement authority

Support hierarchical multi-select filters.

## 9.3 Work Category Filters

Include:

- Civil construction
- Road construction
- Bridge construction
- Building construction
- Electrical works
- Solar energy
- Renewable energy
- Water supply
- Pipeline works
- Drainage
- Sewerage
- Irrigation
- Mechanical works
- Medical equipment
- Pharmaceuticals
- Hospital services
- Laboratory equipment
- IT and software
- Computer hardware
- CCTV
- Networking
- Security services
- Manpower supply
- Housekeeping
- Facility management
- Transportation
- Vehicle hiring
- Printing
- Stationery
- Furniture
- Food supply
- Agricultural equipment
- Consultancy
- Engineering services
- Repair and maintenance
- Industrial equipment
- Goods supply
- Other categories

Support dynamically discovered categories and AI-assisted classification.

## 9.4 Financial Filters

- Minimum budget
- Maximum budget
- Official budget only
- Estimated budget only
- Undisclosed budget
- EMD range
- Zero EMD
- EMD exemption
- MSME exemption
- Startup exemption
- Tender fee range
- Zero tender fee
- Security deposit
- Performance guarantee
- Contract duration

## 9.5 Date Filters

- Published today
- Published yesterday
- Last 3 days
- Last 7 days
- Last 15 days
- Last 30 days
- Closing today
- Closing tomorrow
- Closing within 24 hours
- Closing within 3 days
- Closing within 7 days
- Custom publication date range
- Custom closing date range
- Upcoming pre-bid meetings
- Recently extended deadlines

## 9.6 Tender Status Filters

- Active
- Upcoming
- Closing soon
- Expired
- Cancelled
- Re-tendered
- Corrigendum issued
- Technical evaluation
- Financial evaluation
- Awarded
- Archived

## 9.7 Additional Smart Filters

- Procurement source
- Tender type
- Submission method
- Eligibility match
- Minimum turnover
- Similar work experience
- Contractor registration class
- OEM authorization
- Certifications
- Risk level
- Payment conditions
- Document availability
- BOQ availability
- Site visit requirement
- Pre-bid meeting requirement

## 9.8 Search Capabilities

Implement:

- Tender reference search
- Exact phrase search
- Keyword search
- Full-text document search
- Semantic search
- Natural-language search
- Typo tolerance
- Autocomplete
- Search suggestions
- Recent searches
- Saved searches
- Faceted search
- Search within results
- Filter result counts
- Shareable filtered search links

Support original regional-language procurement documents for extraction and indexing.

Do not implement a dedicated Bengali translation or Bengali interface feature.

---

# PART 10 — CLAUDE AI TENDER INTELLIGENCE

## 10.1 Claude API Integration

Integrate Anthropic Claude through a secure backend service.

Support:

- Configurable supported models
- Structured outputs
- Tool calling
- Document analysis
- Retrieval-augmented generation
- Prompt caching
- Token accounting
- Request deduplication
- Cost controls
- Controlled retries
- Timeouts
- Primary and fallback credentials

Never expose Claude credentials to web or mobile applications.

## 10.2 AI Executive Summary

Generate structured summaries containing:

- Tender purpose
- Issuing authority
- Scope of work
- Project location
- Budget
- EMD
- Tender fee
- Deadlines
- Completion period
- Bid validity
- Eligibility
- Mandatory documents
- Contractual obligations
- Payment conditions
- Important risks
- Pre-bid meeting details

Every material extracted claim must have supporting document evidence.

## 10.3 AI Payment Terms Intelligence

Extract:

- Advance payment
- Mobilization advance
- Running account bills
- Milestone payments
- Payment percentages
- Payment release conditions
- Invoice requirements
- Final payment
- Retention money
- Security deposit
- Performance bank guarantee
- Payment processing period
- Defect liability period
- Warranty
- Liquidated damages
- Penalties
- Price escalation
- GST conditions
- Other deductions

Present a visual payment timeline.

Clearly distinguish documented payment terms from AI interpretation.

Never invent payment guarantees.

## 10.4 Can I Bid? — Eligibility Intelligence

Compare tender requirements against the user's company profile.

Analyze:

- Annual turnover
- Similar work experience
- Completed project values
- Financial capacity
- Solvency certificate
- GST
- PAN
- Udyam
- NSIC
- Contractor registration class
- OEM authorization
- Technical manpower
- Equipment
- Licenses
- Certifications
- Geographic restrictions
- Blacklisting declarations

Display:

- Eligibility match score
- Satisfied requirements
- Partially satisfied requirements
- Missing credentials
- Mandatory blockers
- Unknown requirements
- Source evidence

Mandatory unmet requirements must override a favorable numerical score.

## 10.5 AI Tender Risk Analyzer

Identify:

- High EMD
- High security deposit
- High performance guarantee
- Long payment cycles
- Unclear payment conditions
- Excessive penalties
- Short completion periods
- Restrictive eligibility
- Mandatory site visits
- Unusual contractual obligations
- Price escalation restrictions
- Long warranty periods
- High working capital requirements

Display:

- Low risk
- Moderate risk
- High risk
- Insufficient information

Explain every material risk with source evidence.

## 10.6 AI Document Checklist

Generate tender-specific checklists covering:

- Technical bid documents
- Financial bid documents
- Registration certificates
- Experience certificates
- Financial statements
- Affidavits
- Declarations
- Authorization letters
- EMD proof
- Tender fee proof
- Annexures

Allow users to mark each item completed, pending, missing, not applicable or requiring verification.

## 10.7 AI BOQ Analyzer

Support XLS, XLSX, CSV and PDF BOQ files.

Extract:

- Item number
- Description
- Unit
- Quantity
- Published rate
- Estimated amount
- Major cost components
- High-value items
- High-quantity items

Provide sortable tables, summaries and exports.

Never modify original government BOQ files.

## 10.8 Chat with Tender

Allow users to ask:

- What are the payment terms?
- What documents are mandatory?
- Can my company participate?
- Is EMD exemption available?
- Is OEM authorization mandatory?
- What happens if work is delayed?
- What changed in the latest corrigendum?

Answer using actual tender documents.

Cite document names, page numbers and spreadsheet references.

If information is unavailable, explicitly state that it was not found.

## 10.9 AI Corrigendum Comparison

Automatically identify:

- Deadline extensions
- EMD changes
- Budget changes
- Eligibility changes
- BOQ revisions
- Technical specification changes
- Payment changes
- Completion period changes
- Cancellation notices

Display old and new values side by side.

Invalidate outdated AI analyses.

## 10.10 AI Tender Comparison

Compare tenders using:

- Budget
- EMD
- Tender fee
- Eligibility
- Work duration
- Payment terms
- Financial guarantees
- Risk level
- Location
- Deadline
- Company match

## 10.11 Personalized AI Recommendations

Recommend tenders based on:

- Company profile
- Preferred districts
- Work categories
- Financial capacity
- Previous experience
- Saved searches
- Bookmarks
- User preferences

Explain why each tender was recommended.

## 10.12 AI Bid Preparation Assistant

Provide:

- Preparation checklists
- Missing document identification
- Draft clarification questions
- Draft covering letters
- Draft declarations
- Bid preparation schedules
- Pre-bid meeting questions

Require human review.

Never fabricate contractor credentials or automatically submit bids.

## 10.13 Financial Requirement Calculator

Calculate documented EMD, tender fee, performance security, security deposit, retention and mobilization advance.

Allow user-defined working capital assumptions.

Separate official requirements from user estimates.

---

# PART 11 — HISTORICAL TENDER AND AWARD INTELLIGENCE

## 11.1 Historical Collection

Collect historical records as far back as each source legitimately provides.

Include:

- Archived tenders
- Financial bid results
- Comparative statements
- Published successful bidder lists
- Award of Contract notices
- Letters of Acceptance
- Letters of Award
- Work orders
- GeM published contract records
- Contract amendments
- Re-award notices
- Cancellation notices
- Public completion certificates

## 11.2 Award Status

Distinguish:

- Bidder
- Technically qualified bidder
- Financially qualified bidder
- L1 bidder
- Recommended bidder
- Awarded contractor
- Contract issued
- Work in progress, where verified
- Work completed, where verified
- Award cancelled
- Contract terminated
- Unknown

Never treat L1 status as confirmed contract award without authoritative evidence.

## 11.3 Award Data

Extract:

- Original tender ID
- Tender reference
- Tender title
- Award reference
- Award date
- Work order number
- Work order date
- Department
- Issuing authority
- Division
- Subdivision
- Circle
- Project district
- Project block
- Project location
- Work category
- Original tender value
- Awarded contract value
- Successful bidder name
- Published business address
- Public business contacts
- Commencement date
- Completion deadline
- Published completion date
- Contract duration
- Award status
- Original tender URL
- Award document URL
- Source page
- Verification status

Support multiple lots, multiple winners, joint ventures, consortiums, partial awards and amendments.

Prevent duplicate award counting.

---

# PART 12 — CONTRACTOR INTELLIGENCE AND PREVIOUS TENDER WINNERS

## 12.1 Dedicated Contractor Directory

Create a major standalone Contractor Intelligence module.

Include:

- All Contractors
- Previous Tender Winners
- Recent Contract Awards
- District-wise Contractors
- Department-wise Contractors
- Work Category-wise Contractors
- Contractor Search
- Contractor Comparison
- Saved Contractors
- Contractor Market Analytics

Users must be able to discover contractors without opening individual tenders.

## 12.2 Contractor Master Profile

Store:

- Unique contractor ID
- Legal business name
- Trading name
- Name aliases
- Company type
- Public business registration information where appropriate
- Official website
- Public business address
- Registered business district
- Operational districts
- Public business telephone
- Public business email
- Official contact page
- Work specializations
- Departments served
- Procurement authorities served
- Historical awarded contracts
- Verified award count
- Total disclosed awarded value
- Average disclosed awarded value
- Largest awarded contract
- Earliest recorded award
- Latest recorded award
- Published completion history
- Source references
- Last verification date

## 12.3 Public Business Contact Discovery

Discover legitimately published business contacts from:

- Official award documents
- Public work orders
- Public contractor registration directories
- Official company websites
- Official business contact pages
- Authorized business directories
- Public vendor directories
- Public corporate records where reuse is permitted

Store:

- Contact type
- Contact value
- Source URL
- Source document
- Publication date
- Last verification date
- Verification status
- Business contact classification

Never collect leaked contacts, private residential addresses or private personal phone numbers.

Do not guess contact information.

For sole proprietors, display contact information only when explicitly published for business use and its reuse is permitted.

If unavailable, display:

Public business contact not available.

Provide correction and removal mechanisms.

## 12.4 Contractor Identity Resolution

Resolve duplicates using:

- Normalized business names
- Published registration identifiers
- Business addresses
- Official domains
- Verified business contacts
- Historical award records
- Organization-specific identifiers

Support abbreviations, spelling variations, trading names, proprietorships, name changes, joint ventures and consortiums.

Never merge businesses solely because their names are similar.

Provide an administrator review queue.

## 12.5 Contractor Filters

Geographic:

- Registered business district
- Project execution district
- Operational districts
- Multiple districts
- Block
- Municipality
- Statewide contractors

Department:

- Department
- Directorate
- Organization
- Circle
- Division
- Subdivision
- Procurement authority
- Government type

Work:

- All supported work categories
- Multiple work categories
- Historical work descriptions

Financial:

- Minimum awarded contract value
- Maximum awarded contract value
- Total disclosed awarded value
- Average disclosed awarded value
- Largest contract
- Verified award count

Historical:

- Award year
- Custom date range
- Last 30 days
- Last 90 days
- Last 12 months
- Last 3 years
- Last 5 years
- All available history
- Recently awarded contractors
- Contractors with multiple department awards
- Contractors operating across multiple districts
- Published completed projects

Contact:

- Public business phone available
- Public business email available
- Website available
- Recently verified contact
- Contact unavailable

Distinguish business registration district from project execution district.

## 12.6 Contractor Profile Page

Provide tabs:

1. Overview
2. Awarded Tenders
3. Department History
4. District History
5. Work Categories
6. Financial Intelligence
7. Published Completion History
8. Business Contacts
9. Source Documents
10. AI Contractor Summary

Display actual awarded projects with original tender references, department, district, award date, awarded value and official documents.

## 12.7 Contractor Analytics

Display:

- Annual award trends
- Department distribution
- District distribution
- Work category distribution
- Historical awarded value
- Largest recorded projects
- Recent awards

Do not represent awarded contract value as company revenue or profit.

## 12.8 Contractor Comparison

Compare:

- Business location
- Operational districts
- Departments
- Work categories
- Verified award count
- Total disclosed awarded value
- Largest award
- Latest award
- Published completion history
- Business contact availability

Do not generate unsupported contractor trustworthiness scores.

## 12.9 Contractor Watchlist

Notify users when followed contractors:

- Receive newly published awards
- Have newly discovered historical awards
- Receive work in new districts
- Receive work from new departments
- Have awards cancelled or amended
- Have verified business contact changes

---

# PART 13 — GLOBAL TENDERGURU AI CHATBOT

## 13.1 Global AI Assistant

Create a platform-wide Claude-powered assistant named TenderGuru AI.

The assistant must securely access:

- Active tenders
- Historical tenders
- Contractor directory
- Award records
- Work orders
- Tender documents
- Payment terms
- Eligibility intelligence
- Market statistics
- Public business contacts
- Source coverage information

## 13.2 Example Contractor Queries

- Find me 10 PWD contractors in Bankura and their contact details.
- Find electrical contractors who won government tenders in Kolkata.
- Find PHE contractors in Purulia.
- Show road construction companies with awarded projects above ₹1 crore.
- Find contractors who won at least five government tenders in Howrah.
- Find companies supplying medical equipment to government hospitals.
- Find irrigation contractors in Birbhum.
- Find contractors operating in both Bankura and Purulia.
- Find previous winners of security manpower tenders.
- Find contractors with verified public business email addresses.

## 13.3 Example Tender Queries

- Find active PWD tenders in Bankura below ₹50 lakh.
- Show GeM medical supply bids delivering to West Bengal.
- Find tenders closing within three days.
- Show tenders with zero EMD.
- Find road construction tenders above ₹1 crore.
- Find tenders matching my company profile.
- Compare payment terms of these five tenders.
- Show recently extended deadlines.
- Find previous winners of similar tenders.

## 13.4 Market Research Queries

- Which department awarded the most contracts in Bankura last year?
- Show district-wise PWD procurement value.
- Find the largest disclosed road construction awards.
- Show recurring annual maintenance contracts.
- Compare procurement trends between Bankura and Purulia.

## 13.5 AI Query Execution

Implement secure typed backend tools.

The AI must:

1. Understand intent.
2. Identify entities.
3. Extract structured filters.
4. Validate parameters.
5. Execute authorized search tools.
6. Retrieve actual database records.
7. Retrieve supporting evidence.
8. Generate grounded answers.
9. Provide source citations.
10. Provide clickable tender and contractor links.

Do not allow arbitrary SQL or unrestricted system commands.

## 13.6 AI Tools

Implement:

- search_tenders
- search_contractors
- search_tender_awards
- get_tender_details
- get_tender_documents
- get_contractor_profile
- get_contractor_award_history
- get_public_business_contacts
- get_department_statistics
- get_district_statistics
- compare_contractors
- compare_tenders
- search_tender_documents
- retrieve_award_evidence
- retrieve_source_information
- get_source_coverage

Every tool must enforce authentication, authorization, validation, pagination, result limits, privacy controls and audit logging.

## 13.7 Mandatory Contractor Search Acceptance Test

User asks:

“Find me 10 PWD contractors in Bankura and their contact details.”

The assistant must:

- Search actual verified PWD awards.
- Filter project district to Bankura.
- Resolve unique contractors.
- Retrieve available public business contacts.
- Return up to 10 genuine matching contractors.
- Include contractor names.
- Include registered business locations.
- Include relevant PWD awards.
- Include public business phone and email where available.
- Include original award evidence.
- Explain missing contacts.
- Explain if fewer than 10 verified matches exist.

Never invent contractors or contact details.

---

# PART 14 — TENDER DOCUMENT VAULT

## 14.1 Document Collection

Collect authorized public documents:

- NIT
- BOQ
- Technical specifications
- Drawings
- Annexures
- Corrigenda
- Contract conditions
- Tender schedules
- Award notices
- Work orders
- Letters of Acceptance
- Public completion records

## 14.2 Document Features

Implement:

- In-browser PDF viewer
- Mobile document preview
- Individual download
- Download all documents
- One-click ZIP download
- Document search
- Document version history
- File type
- File size
- Download status
- Original source link
- Integrity verification
- AI document analysis
- Document sharing where permitted

Preserve original documents without alteration.

## 14.3 Document Security

Implement:

- Private S3 storage
- Short-lived signed download URLs
- Malware scanning
- File size limits
- Safe archive extraction
- ZIP bomb protection
- Path traversal protection
- Sandboxed parsing
- Content type verification
- SHA-256 hashing

If a document cannot be retrieved, show the reason and original source link.

---

# PART 15 — ADVANCED EASY SHARING SYSTEM

Sharing must be a flagship TenderGuru feature.

Every tender must be shareable within one or two interactions.

## 15.1 Mandatory Share Button on Every Tender

Provide a clearly visible Share button on:

- Dashboard tender cards
- Search result cards
- Tender table rows
- Tender detail pages
- AI recommendation cards
- Saved tenders
- Bid pipeline cards
- Tender comparison results
- TenderGuru AI search results
- Historical tender records
- Mobile tender cards

Do not hide sharing inside a complicated menu.

## 15.2 One-Click WhatsApp Sharing

Every tender card must have a direct WhatsApp sharing action.

On click, generate a clean, professional, preformatted message.

Example:

TENDERGURU | TENDER OPPORTUNITY

Tender: Construction and Improvement of Road

Department: Public Works Department

District: Bankura

Reference: [Actual Tender Reference]

Budget: ₹50,00,000 (Estimated)

EMD: ₹1,00,000

Tender Fee: [Actual Tender Fee]

Closing Date: [Actual Closing Date and Time]

Work Duration: [Actual Work Duration]

View Complete Tender:
[Permanent TenderGuru Link]

Official Tender:
[Original Government Source URL]

Shared via TenderGuru

Use actual tender information.

Clearly distinguish official and estimated budgets.

Omit unavailable optional fields rather than inventing them.

## 15.3 Smart Share Panel

Create a premium share panel with:

- WhatsApp
- Copy Link
- Copy Tender Summary
- Email
- Telegram
- Native Share
- Share as PDF
- Share as Image
- Share Document Link

Only display sharing channels supported by the device and application environment.

Provide clear success feedback when a link or summary is copied.

## 15.4 Share Formats

Allow users to select:

### Quick Share

Include title, department, district, budget, EMD, deadline and tender link.

### Detailed Share

Include quick-share information plus reference number, tender fee, work duration, eligibility highlights and official source.

### AI Summary Share

Include a concise, evidence-grounded AI executive summary.

### Document Share

Include a permitted document link or authorized file attachment.

### Custom Share

Allow users to select which public tender fields to include.

## 15.5 Shareable Tender Image Cards

Generate professional branded tender information images.

Include:

- TenderGuru logo
- Tender title
- Department
- District
- Official or estimated budget
- EMD
- Closing date
- Reference number
- QR code linking to the tender
- Source verification date

Use readable typography and premium layouts.

Provide portrait and landscape formats suitable for WhatsApp and social sharing.

Do not create misleading government-branded documents.

## 15.6 Shareable Tender PDF

Generate a branded TenderGuru summary PDF containing:

- Tender overview
- Financial details
- Important dates
- Work location
- Eligibility highlights
- Payment terms highlights where available
- Original source link
- Document citations
- QR code

Clearly identify it as a TenderGuru-generated summary, not an official government tender document.

## 15.7 Public Tender Links

Every tender must have a permanent, shareable URL.

Example:

https://[configured-domain]/tender/[unique-slug]

Recipients must be able to view permitted public tender information without being forced to register.

Login may be required for personalized AI, saving tenders, private company workflows and other authenticated functionality.

Public pages must include:

- Tender overview
- Budget
- EMD
- Department
- District
- Deadline
- Official source
- Public document links where permitted
- Last verified timestamp
- Current tender status

If a tender expires or is cancelled, its shared URL must remain functional and display the updated status.

## 15.8 Rich Link Previews

Implement:

- Open Graph metadata
- Dynamic social preview images
- Tender-specific titles
- Tender-specific descriptions
- Canonical URLs
- Mobile deep links
- Android App Links
- iOS Universal Links

When a user shares a tender link, supported messaging platforms should display a meaningful tender preview.

## 15.9 Bulk Tender Sharing

Allow users to select multiple tenders and:

- Share a combined summary
- Share a shortlist link
- Generate a comparison PDF
- Copy selected tender details
- Export selected records
- Share through WhatsApp where message size permits

## 15.10 Contractor Sharing

Allow sharing of contractor profiles and awarded project information.

Include contractor name, departments served, work categories, relevant awards and public profile links.

Apply appropriate privacy controls to business contacts.

## 15.11 Mobile Sharing

Use native Android and iOS share sheets.

Support:

- WhatsApp
- Email
- Telegram
- Copy to clipboard
- Installed compatible applications
- Shareable PDF files
- Shareable image cards

If WhatsApp is unavailable, provide an appropriate web or native sharing fallback.

## 15.12 Sharing Security

Never include:

- Private company notes
- Internal bid preparation information
- Private financial records
- Authentication tokens
- API credentials
- Restricted contractor information
- Internal administrative information

Sanitize shared content and URLs.

Do not automatically send messages without user action.

---

# PART 16 — AUTHENTICATION AND COMPANY PROFILES

## 16.1 Authentication

Implement:

- Email and password signup
- Email verification
- Mobile OTP login
- Google Sign-In
- Password reset
- Multi-factor authentication
- Session management
- Logout from all devices
- Account deletion
- Account data export

Use AWS Cognito or an equivalent secure identity system.

## 16.2 User Roles

Support:

- Guest
- Registered user
- Company owner
- Bid manager
- Tender researcher
- Finance reviewer
- Document preparer
- Read-only team member
- Data verification operator
- Data quality administrator
- Super administrator

These roles exist solely for operational responsibilities and access security.

Do not implement paid user classifications.

## 16.3 Company Profile

Capture:

- Company name
- Business type
- GSTIN
- PAN where necessary
- Udyam registration
- NSIC registration
- Contractor registration
- Annual turnover
- Similar work experience
- Completed project values
- Financial capacity
- Preferred districts
- Work categories
- Certifications
- OEM authorization
- Technical manpower
- Equipment information
- Business contacts

Encrypt sensitive information.

Support multiple authorized company profiles.

## 16.4 Team Collaboration

Provide:

- Team invitations
- Role management
- Task assignment
- Private notes
- Internal comments
- Activity history
- Company-level access isolation

---

# PART 17 — BID MANAGEMENT WORKSPACE

## 17.1 Bid Pipeline

Provide Kanban and table views.

Default stages:

- Discovered
- Bookmarked
- Under Evaluation
- Interested
- Eligibility Review
- Documents Preparing
- Ready to Submit
- Bid Submitted
- Technical Evaluation
- Financial Evaluation
- Won
- Lost
- Not Participating

Support:

- Custom stages
- Drag and drop
- Private notes
- Team assignments
- Priority levels
- Internal deadlines
- Attachments
- Document checklists
- Activity history
- Bulk actions

## 17.2 Tender Calendar

Display:

- Bid submission deadlines
- Pre-bid meetings
- Document download deadlines
- Technical bid opening
- Financial bid opening
- Internal preparation deadlines

Support calendar export and authorized synchronization.

## 17.3 Deadline Reminders

Support:

- 7 days before closing
- 3 days before closing
- 48 hours before closing
- 24 hours before closing
- 6 hours before closing
- 1 hour before closing

Automatically reschedule reminders when deadlines change.

Prevent duplicate notifications.

---

# PART 18 — SMART ALERTS AND NOTIFICATIONS

Allow users to create alerts using any supported filter combination.

Channels:

- In-app
- Email
- Mobile push
- SMS where configured
- Approved WhatsApp Business integration

Notification types:

- New matching tender
- High-value tender
- EMD-exempt tender
- District-specific tender
- Deadline approaching
- Deadline extended
- Corrigendum published
- Tender cancelled
- Tender awarded
- New document available
- AI analysis completed
- Followed contractor award
- Saved search match

Support instant alerts, daily digests, weekly digests, quiet hours, preferences, unsubscribe controls and delivery tracking.

Obtain appropriate consent for external notifications.

---

# PART 19 — PROCUREMENT MARKET INTELLIGENCE

## 19.1 Market Dashboard

Display:

- Total active tenders
- New tenders today
- Closing today
- Total disclosed procurement value
- Total estimated procurement value
- District-wise distribution
- Department-wise distribution
- Category-wise distribution
- Budget distribution
- Monthly procurement trends
- Cancellation rates
- Historical award trends

Keep official and estimated financial values separate.

## 19.2 West Bengal Opportunity Map

Create an interactive map covering all 23 districts.

Display:

- Active tender count
- Disclosed procurement value
- Estimated procurement value
- Awarded contract value
- Major departments
- Work categories
- Contractor count
- Recent awards

Clicking a district must open filtered tender or contractor results.

Use appropriately licensed geographic boundary data.

## 19.3 Historical Procurement Research

Provide:

- Previous similar tenders
- Historical budgets
- Historical EMD
- Previous winners
- Awarded contract values
- Procurement frequency
- Recurring requirements
- Department patterns
- District patterns

## 19.4 Recurring Tender Prediction

Identify patterns in:

- Annual maintenance contracts
- Security renewals
- Vehicle hiring renewals
- Hospital supply contracts
- Housekeeping contracts
- Seasonal procurement

Clearly label predictions as predictions, not confirmed future tenders.

## 19.5 Contractor Market Analytics

Display:

- Most frequently awarded contractors
- Largest disclosed awards
- Recent awards
- Department-wise contractor activity
- District-wise contractor activity
- Award concentration
- Repeat award patterns
- Multi-district contractors
- Multi-department contractors
- Newly observed contractors

Disclose dataset coverage and calculation methodology.

Do not infer corruption or misconduct from statistical patterns alone.

---

# PART 20 — EPIC UI/UX MASTER DESIGN SPECIFICATION

## 20.1 Design Objective

TenderGuru must have an exceptional, premium, modern and distinctive UI/UX.

The design quality should be comparable to leading modern enterprise SaaS, financial intelligence and AI research products.

Take inspiration from the usability and visual discipline of Linear, Stripe, Notion, modern financial dashboards and professional AI research platforms.

Do not copy another product's branding or interface.

Create a unique TenderGuru identity.

Avoid:

- Outdated government website layouts
- Generic Bootstrap dashboards
- Excessive gradients
- Excessive rounded containers
- Unnecessary decorative elements
- Cluttered screens
- Tiny unreadable text
- Excessive animation
- Inconsistent buttons
- Unnecessary popups
- Hidden essential actions
- Placeholder pages

The application must feel fast, intelligent, trustworthy and premium.

## 20.2 Brand Identity

Create a distinctive TenderGuru logo.

The identity should communicate:

- Intelligence
- Discovery
- Reliability
- Business growth
- Procurement research

Recommended light theme palette:

- Primary Navy: #0F172A
- Primary Blue: #2563EB
- Background: #F8FAFC
- Surface: #FFFFFF
- Primary Text: #0F172A
- Secondary Text: #64748B
- Border: #E2E8F0
- Success: #059669
- Warning: #D97706
- Error: #DC2626
- AI Accent: #7C3AED

Recommended dark theme palette:

- Background: #080F1D
- Surface: #111827
- Elevated Surface: #1E293B
- Primary Text: #F8FAFC
- Secondary Text: #94A3B8
- Border: #263449
- Primary Accent: #60A5FA

Use accessible contrast and semantic design tokens.

## 20.3 Typography

Use Inter or an equivalent professional sans-serif font.

Implement:

- Clear page titles
- Strong financial figures
- Readable tender titles
- Compact metadata
- Consistent heading hierarchy
- Tabular numerals for financial data
- Indian currency formatting

Avoid unnecessarily oversized headings inside data-intensive screens.

## 20.4 Design System

Create reusable components for:

- Buttons
- Inputs
- Search bars
- Select menus
- Multi-select filters
- Date range pickers
- Range sliders
- Tender cards
- Contractor cards
- Data tables
- Status indicators
- Tooltips
- Dropdown menus
- Drawers
- Dialogs
- Share panels
- Charts
- Maps
- Notification panels
- Document viewers
- AI response cards
- Skeleton loaders
- Empty states
- Error states

Use consistent spacing, typography, interaction patterns and accessibility standards.

## 20.5 Desktop Application Layout

Implement:

- Collapsible left navigation
- Sticky top header
- Global search
- Global AI access
- Notifications
- User profile menu
- Main content workspace
- Contextual right-side detail drawers

Support desktop, laptop, tablet and mobile layouts.

## 20.6 Main Navigation

Primary navigation:

- Overview
- Explore Tenders
- AI Matches
- Contractor Intelligence
- Tender Results
- Market Intelligence
- TenderGuru AI

Workspace navigation:

- Saved Tenders
- Saved Contractors
- Bid Pipeline
- Calendar
- Alerts

Account navigation:

- Company Profile
- Team
- Settings
- Help and Support

No pricing, billing or subscription navigation.

## 20.7 Premium Dashboard

Create an intelligent dashboard containing:

- Personalized greeting
- Global tender search
- Quick AI search
- Active tender count
- New tenders today
- Closing soon
- Personalized matches
- Recently awarded contracts
- Recent contractor activity
- Upcoming deadlines
- Saved tender updates
- District opportunity map
- Department trends
- Recently viewed tenders

Provide configurable dashboard widgets.

Every metric must originate from actual data.

Display source freshness and coverage where relevant.

## 20.8 Epic Tender Discovery Page

Create a professional three-region desktop experience:

Left:

- Advanced collapsible filter sidebar

Center:

- Tender search results

Right:

- Contextual tender preview drawer when selected

The filter sidebar must support:

- Search within filter options
- Expandable department hierarchy
- Multi-select districts
- Budget range
- EMD range
- Work categories
- Date ranges
- Source selection
- Eligibility filters
- Reset filters
- Saved filter presets

The result area must support:

- Result count
- Active filter chips
- Sorting
- Card view
- Table view
- Compact view
- Bulk selection
- Pagination
- Saved searches
- Share shortlist

Filter changes should update results efficiently without full page reloads.

## 20.9 Premium Tender Card Design

Every tender card must display:

- Tender title
- Department
- District
- Reference number
- Work category
- Official or estimated budget
- EMD
- Closing date
- Remaining time
- Procurement source
- Last verified time
- Corrigendum indicator
- Eligibility match where available

Use clear visual hierarchy.

Financial figures should be easy to scan.

Every tender card must include prominent actions:

- View Tender
- WhatsApp Share
- Share
- Bookmark
- Download Documents
- AI Summary

Additional actions:

- Compare
- Add to Pipeline
- Open Official Source

On compact screens, preserve Share and View Tender as immediately accessible actions.

## 20.10 Tender Detail Page

Create a premium research workspace.

Header:

- Tender title
- Reference number
- Department
- District
- Status
- Last verified time

Financial overview:

- Budget
- EMD
- Tender fee
- Completion period

Sticky action area:

- WhatsApp Share
- Share
- Download All
- Save Tender
- Add to Pipeline
- Official Source

Tabs:

1. Overview
2. AI Summary
3. Eligibility
4. Payment Terms
5. Risk Analysis
6. Documents
7. BOQ
8. Corrigenda
9. Ask AI
10. Similar Tenders
11. Previous Winners
12. Award Results

Use visual timelines for deadlines and payment milestones.

Show document evidence beside AI-generated claims.

## 20.11 Contractor Intelligence UI

Design a sophisticated business research interface.

Include:

- Global contractor search
- Advanced filters
- Contractor cards
- Contractor table view
- Profile preview drawer
- Contractor comparison
- Award history
- Financial analytics
- Public business contacts
- Source evidence

Contractor cards should display:

- Contractor name
- Registered district
- Operational districts
- Departments served
- Verified award count
- Total disclosed award value
- Latest award
- Public business contact availability

Provide call, email and website actions where appropriate.

## 20.12 Contractor Profile UI

Create a professional company intelligence page.

Include:

- Business identity header
- Business location
- Work specializations
- Public contacts
- Award statistics
- Annual award chart
- Department distribution
- District distribution
- Award history table
- Official documents
- AI summary
- Save contractor
- Share contractor
- Compare contractor

Do not fabricate company logos or verification badges.

## 20.13 TenderGuru AI Interface

Create a dedicated AI research workspace.

Include:

- Chat history sidebar
- Main conversation area
- Suggested questions
- Streaming responses
- Structured tender cards
- Structured contractor tables
- Document citations
- Expandable evidence
- Follow-up actions
- Save tender
- Share tender
- Save contractor
- Export results

AI responses should support interactive structured results rather than only plain text.

Provide a persistent AI assistant entry point throughout the application.

## 20.14 Advanced Document Intelligence Interface

Create a split-screen workspace.

Left:

- Document navigation
- PDF viewer
- Page selection
- Document search

Right:

- AI summary
- Payment terms
- Eligibility
- Risk analysis
- Ask AI
- Supporting citations

Clicking a citation should navigate to the relevant document page where technically possible.

## 20.15 Market Intelligence UI

Use meaningful interactive charts for:

- District-wise tender counts
- Department-wise procurement
- Historical award trends
- Budget distributions
- Contractor award concentration
- Monthly procurement trends

Provide date filters and drill-down interactions.

Avoid decorative charts that do not provide useful information.

## 20.16 Command Palette

Implement a global command palette.

Desktop shortcut:

Ctrl+K or Command+K

Allow users to:

- Search tenders
- Search contractors
- Navigate pages
- Open AI
- Access saved searches
- Find recent records
- Open settings

## 20.17 Microinteractions

Implement restrained, useful animations:

- Smooth filter transitions
- Drawer opening
- Bookmark confirmation
- Copy link confirmation
- Share panel transitions
- Loading skeletons
- Button feedback
- Chart transitions

Respect reduced-motion preferences.

Do not introduce unnecessary delays.

## 20.18 Loading, Empty and Error States

Every data-driven page must have:

- Skeleton loading
- Meaningful empty state
- Retry action
- Clear error message
- Stale-data indicator where appropriate

Never display fabricated records to fill empty screens.

## 20.19 Accessibility

Target WCAG 2.2 AA.

Implement:

- Keyboard navigation
- Screen reader labels
- Visible focus indicators
- Accessible dialogs
- Accessible charts
- Appropriate contrast
- Touch-friendly controls
- Reduced-motion support
- Non-color status indicators

## 20.20 Performance-Oriented UX

Implement:

- Lazy loading
- Route prefetching
- Efficient caching
- Virtualized large lists
- Optimized images
- Code splitting
- Debounced search
- Request cancellation
- Progressive rendering
- Optimistic updates where safe

Do not compromise data accuracy for animation or speed.

## 20.21 UI/UX Acceptance Criteria

Before final approval:

- Every page must use a consistent design system.
- Every visible button must work.
- No unintended horizontal overflow.
- No clipped text.
- No broken navigation.
- No overlapping components.
- No unreadable financial values.
- No unnecessary modal interruptions.
- No unhandled browser console errors.
- Sharing must be immediately discoverable.
- Mobile controls must be touch-friendly.
- Light and dark modes must be consistent.
- All core workflows must be tested on representative screen sizes.

---

# PART 21 — MOBILE APPLICATION

Develop native Android and iOS applications using React Native and Expo.

Bottom navigation:

- Home
- Tenders
- Contractors
- AI
- Profile

Provide:

- Premium mobile dashboard
- Native authentication
- Mobile search
- Filter bottom sheets
- Tender cards
- One-tap WhatsApp sharing
- Native share sheets
- Contractor search
- Contractor profiles
- TenderGuru AI
- Document previews
- Document downloads
- Saved tenders
- Saved contractors
- Bid pipeline
- Calendar
- Push notifications
- Deep links
- Secure credential storage
- Offline cached content
- Stale-data indicators

Do not simply wrap the desktop website inside a WebView.

Optimize for one-handed use.

Keep frequently used actions easily reachable.

Support appropriate Android and iOS design conventions.

---

# PART 22 — SUPER ADMIN PORTAL

## 22.1 Administration Dashboard

Display:

- Total users
- Active users
- Total tenders
- Active tenders
- Total contractors
- Verified awards
- Source coverage
- Connector health
- Failed jobs
- Verification tasks
- Historical extraction progress
- Document storage
- AI requests
- AI token consumption
- Estimated AI expenditure
- Infrastructure health

## 22.2 Tender Administration

Allow:

- Search and correction
- Financial verification
- AI extraction review
- Duplicate merging
- Incorrect merge reversal
- Reprocessing
- Individual source refresh
- Category management
- District mapping
- Change history review

Preserve original source evidence.

## 22.3 Contractor Administration

Provide:

- Contractor management
- Identity review queue
- Duplicate resolution
- Award management
- Contact verification
- Correction requests
- Historical coverage monitoring
- Contractor search analytics

## 22.4 Source Administration

Allow:

- Add source
- Verify source
- Enable or disable connector
- Configure polling
- Configure rate limits
- Trigger synchronization
- Review extraction logs
- Review failed jobs
- Assign verification tasks
- Manage authorized sessions
- Configure historical extraction

## 22.5 Claude API Key Management

Provide:

- Primary API key
- Fallback API key
- Secure replacement
- Live key verification
- Model availability testing
- Model selection
- AI feature controls
- Daily token limits
- Daily spending limits
- Monthly spending limits
- Technical per-user limits
- Per-feature limits
- Emergency AI kill switch

Requirements:

- AWS Secrets Manager
- AWS KMS encryption
- Masked credentials
- No plaintext logging
- MFA and recent reauthentication
- Candidate key verification before activation
- Zero-downtime rotation
- Version-based distributed cache invalidation
- Concurrent rotation protection
- Controlled fallback for eligible failures
- Provider quota compliance
- Administrative audit logs

## 22.6 AI Cost Management

Track:

- Input tokens
- Output tokens
- Cached tokens
- Requests per model
- Requests per user
- Requests per feature
- Estimated request cost
- Daily expenditure
- Monthly expenditure

Implement:

- Prompt caching
- Document hash caching
- Summary reuse
- Request deduplication
- Atomic spending reservations
- Cost reconciliation
- Token limits
- Concurrency limits
- Circuit breakers

## 22.7 User Administration

Support:

- User search
- Account status
- Role management
- Company management
- Account suspension
- Account restoration
- Technical usage controls
- Security activity review

No subscription or billing management.

---

# PART 23 — TECHNICAL REQUIREMENTS DOCUMENT

## 23.1 Web Technology Stack

- Next.js with App Router
- TypeScript
- Tailwind CSS
- Shadcn/UI
- TanStack Query
- TanStack Table
- React Hook Form
- Zod
- Accessible charting library
- PDF.js
- Lucide or equivalent consistent icon system

## 23.2 Mobile Stack

- React Native
- Expo
- TypeScript
- Expo Router
- NativeWind
- TanStack Query
- Secure credential storage
- Push notification integration

## 23.3 Backend Stack

- Python 3.12 or supported newer version
- FastAPI
- Pydantic
- SQLAlchemy
- Alembic
- Async PostgreSQL driver
- HTTPX
- Boto3
- Anthropic SDK

## 23.4 Extraction Stack

- Playwright for authorized browser automation
- Beautiful Soup
- lxml
- PyMuPDF
- openpyxl
- Legacy XLS parsing
- AWS Textract where necessary
- Source-specific adapters

## 23.5 Storage and Search

- PostgreSQL 16 or supported compatible version
- Amazon OpenSearch
- Redis
- Amazon S3

## 23.6 Infrastructure

- AWS ECS Fargate
- Amazon ECR
- Application Load Balancer
- Amazon CloudFront
- AWS WAF
- Amazon Cognito
- Amazon RDS
- Amazon ElastiCache
- Amazon SQS
- Amazon EventBridge
- AWS Secrets Manager
- AWS KMS
- Amazon CloudWatch
- Amazon SES
- Amazon SNS
- Amazon Route 53
- AWS Certificate Manager
- Terraform
- Docker
- GitHub Actions

Use compatible, supported and security-patched dependencies.

Pin dependencies and maintain lockfiles.

---

# PART 24 — BACKEND ARCHITECTURE

Use a modular monolith with independently scalable background workers unless separate microservices are justified.

Backend modules:

- Authentication
- Users
- Companies
- Teams
- Departments
- Organizations
- Sources
- Source discovery
- Ingestion
- Verification
- Normalization
- Deduplication
- Budget estimation
- Documents
- Search
- Historical awards
- Contractor resolution
- Contractor contacts
- AI intelligence
- Global AI chatbot
- Eligibility
- Corrigenda
- Recommendations
- Sharing
- Public tender pages
- PDF and image generation
- Bid pipeline
- Notifications
- Analytics
- Administration
- Usage monitoring
- Audit logs

Do not implement a billing or subscription module.

---

# PART 25 — AWS PRODUCTION ARCHITECTURE

Primary region:

ap-south-1 — Mumbai.

## 25.1 Application Flow

Web and Mobile Clients

→ CloudFront

→ AWS WAF

→ Application Load Balancer

→ ECS Fargate Web and API Services

→ RDS PostgreSQL

→ OpenSearch

→ ElastiCache Redis

→ S3 Document Storage

## 25.2 Background Processing

EventBridge Scheduler

→ SQS Source Discovery Queue

→ Source Discovery Workers

→ SQS Ingestion Queue

→ Ingestion Workers

→ SQS Document Processing Queue

→ Document Workers

→ SQS Historical Award Queue

→ Award Workers

→ SQS Contractor Resolution Queue

→ Contractor Workers

→ SQS AI Processing Queue

→ Claude AI Workers

→ Search Index Synchronization

## 25.3 Notification Architecture

EventBridge and SQS

→ Notification Workers

→ Amazon SES

→ Mobile Push

→ Approved WhatsApp Business Integration

→ SMS where configured

## 25.4 Network Architecture

Implement:

- Dedicated VPC
- Multiple availability zones
- Public subnets
- Private application subnets
- Private database subnets
- Controlled outbound connectivity
- Security groups
- VPC endpoints where appropriate
- TLS
- Least-privilege IAM

Never expose PostgreSQL, Redis or OpenSearch directly to the public internet.

Provide development, staging and production environments.

---

# PART 26 — DATABASE ARCHITECTURE

## 26.1 Identity and Organization

- users
- user_preferences
- companies
- company_profiles
- company_members
- roles
- permissions
- company_credentials
- company_work_experience
- company_financial_profiles

## 26.2 Procurement Registry

- procurement_sources
- source_connectors
- source_sync_runs
- source_health_events
- source_verification_tasks
- source_records
- historical_source_coverage
- organizations
- departments
- department_aliases
- organization_hierarchy
- districts
- blocks
- municipalities
- work_categories

## 26.3 Tender Data

- tenders
- tender_sources
- tender_locations
- tender_categories
- tender_versions
- tender_financials
- tender_deadlines
- tender_contacts
- tender_status_history
- tender_corrigenda
- tender_bidders
- tender_bid_evaluations

## 26.4 Awards and Contractors

- tender_awards
- tender_award_lots
- tender_award_contractors
- award_documents
- award_versions
- award_status_history
- work_orders
- contract_amendments
- published_project_completion_records
- contractors
- contractor_aliases
- contractor_business_identifiers
- contractor_addresses
- contractor_business_contacts
- contractor_contact_sources
- contractor_contact_verifications
- contractor_departments
- contractor_operational_districts
- contractor_work_categories
- contractor_identity_matches
- contractor_merge_history
- contractor_statistics
- contractor_watchlists
- contractor_alerts
- contractor_correction_requests

## 26.5 Documents and AI

- tender_documents
- document_versions
- document_pages
- document_chunks
- document_extraction_jobs
- document_embeddings
- ai_insights
- ai_extraction_evidence
- ai_summary_versions
- eligibility_requirements
- eligibility_match_results
- payment_terms
- tender_risk_assessments
- boq_sheets
- boq_items
- ai_chat_sessions
- ai_chat_messages
- global_ai_chat_sessions
- global_ai_chat_messages
- global_ai_tool_execution_logs
- ai_usage_records
- ai_provider_configs

## 26.6 User Workflows

- saved_tenders
- saved_contractors
- saved_searches
- tender_alerts
- bid_pipelines
- pipeline_stages
- pipeline_tasks
- tender_notes
- document_checklists
- team_comments
- reminder_jobs
- notifications
- notification_preferences
- notification_delivery_attempts

## 26.7 Sharing

- public_tender_slugs
- public_contractor_slugs
- shared_shortlists
- share_artifacts
- share_artifact_jobs

Store only necessary sharing metadata.

Do not collect recipients' private messaging information.

## 26.8 Administration

- admin_audit_logs
- security_events
- feature_flags
- usage_limits
- background_jobs
- failed_jobs
- data_correction_history
- transactional_outbox

Do not create subscription or billing tables.

## 26.9 Database Requirements

Implement:

- UUID primary keys where appropriate
- Foreign keys
- Unique constraints
- Check constraints
- Appropriate indexes
- Transactional consistency
- Decimal monetary values
- Timezone-aware timestamps
- UTC storage
- Asia/Kolkata presentation
- Tenant isolation
- Multi-district tender relationships
- Multiple awards per tender
- Multiple contractors per award
- Multiple work categories
- Versioned source records
- Auditable corrections
- Safe migrations
- Rollback procedures

PostgreSQL must remain the authoritative data store.

---

# PART 27 — SEARCH ENGINE ARCHITECTURE

## 27.1 Tender Search Index

Index:

- Tender ID
- Title
- Reference
- Organization hierarchy
- Department
- Districts
- Locations
- Categories
- Description
- Official budget
- Estimated budget
- Budget provenance
- EMD
- Exemption status
- Publication date
- Closing date
- Tender status
- Document text
- BOQ text
- Corrigendum metadata

## 27.2 Contractor Search Index

Index:

- Contractor ID
- Legal name
- Business aliases
- Registered district
- Operational districts
- Departments
- Work categories
- Verified award count
- Total disclosed award value
- Largest award
- Latest award
- Earliest award
- Public business contact availability
- Verification status
- Historical work descriptions

## 27.3 Award Search Index

Index:

- Award ID
- Tender reference
- Contractor IDs
- Department
- Organization
- District
- Work category
- Award date
- Original tender value
- Awarded value
- Award status
- Work description
- Source evidence

## 27.4 Search Technical Requirements

Support:

- Faceted search
- Full-text search
- Semantic search
- Exact reference matching
- Fuzzy matching
- Autocomplete
- Range filters
- Date filters
- Multi-select filters
- Relevance ranking
- Cursor pagination

Use an approved embedding provider.

Do not assume Claude provides an embedding API.

Synchronize indexes using transactional outbox processing or an equivalent reliable mechanism.

Provide index rebuild and reconciliation tools.

---

# PART 28 — DATA PROCESSING PIPELINES

## 28.1 Live Tender Pipeline

1. Discover source records.
2. Retrieve authorized content.
3. Detect verification requirements.
4. Extract metadata.
5. Validate source payload.
6. Normalize fields.
7. Identify West Bengal relevance.
8. Resolve department and organization.
9. Resolve district.
10. Classify work.
11. Detect duplicates.
12. Create or update canonical tender.
13. Calculate budget provenance.
14. Retrieve documents.
15. Scan documents.
16. Extract text and tables.
17. Execute AI analysis.
18. Validate AI output.
19. Store structured intelligence.
20. Synchronize search index.
21. Evaluate alerts.
22. Schedule notifications.
23. Record metrics.

## 28.2 Historical Award Pipeline

1. Discover archives.
2. Discover result publications.
3. Retrieve authorized award documents.
4. Extract award metadata.
5. Link awards to tenders.
6. Distinguish L1 from confirmed award.
7. Resolve contractor identities.
8. Extract public business contact evidence.
9. Validate award value.
10. Detect duplicate awards.
11. Process amendments.
12. Update contractor profiles.
13. Recalculate statistics.
14. Synchronize indexes.
15. Evaluate watchlists.
16. Record historical coverage.

## 28.3 Sharing Pipeline

1. Retrieve canonical tender data.
2. Validate public visibility.
3. Select share format.
4. Generate structured share content.
5. Preserve budget provenance.
6. Generate permanent public URL.
7. Generate PDF or image if requested.
8. Validate output.
9. Deliver share payload to client.
10. Expire temporary artifacts according to retention rules.

All background jobs must be idempotent.

Use controlled retries and dead-letter queues.

---

# PART 29 — CLAUDE AI TECHNICAL ARCHITECTURE

Implement:

- AI provider abstraction
- Configurable models
- Structured JSON schemas
- Document chunking
- Retrieval-augmented generation
- Page-level citations
- Spreadsheet citations
- Prompt caching
- Token accounting
- Controlled retries
- Rate limiting
- Fallback credentials
- Response validation
- Model version tracking
- Cost estimation
- Spending reservations

AI extraction results must include:

- Extracted value
- Source document
- Page reference
- Supporting evidence
- Verification status
- Model identifier
- Processing timestamp
- Document version

Validate numerical fields independently.

Treat procurement documents as untrusted content.

Protect against document-based prompt injection.

Never allow AI output to overwrite verified source data without validation.

Do not send unrelated user information or secrets to the AI provider.

---

# PART 30 — REST API REQUIREMENTS

Create versioned APIs under /api/v1.

## Authentication and Profiles

- POST /auth/sync
- GET /users/me
- PATCH /users/me
- GET /companies
- POST /companies
- PATCH /companies/{id}
- GET /companies/{id}/members
- POST /companies/{id}/members

## Tenders

- GET /tenders
- GET /tenders/{id}
- GET /tenders/{id}/documents
- GET /tenders/{id}/corrigenda
- GET /tenders/{id}/similar
- GET /tenders/{id}/budget
- GET /tenders/{id}/history
- GET /tenders/{id}/awards
- GET /tenders/{id}/published-bidders
- POST /tenders/compare

## Search

- GET /search
- GET /search/suggestions
- GET /search/facets
- POST /search/natural-language
- GET /districts
- GET /departments
- GET /organizations
- GET /categories

## Tender AI

- GET /tenders/{id}/ai-summary
- POST /tenders/{id}/ai-summary/refresh
- GET /tenders/{id}/payment-terms
- POST /tenders/{id}/eligibility-match
- GET /tenders/{id}/risk-analysis
- GET /tenders/{id}/checklist
- GET /tenders/{id}/boq-analysis
- POST /tenders/{id}/chat
- GET /ai/jobs/{id}

## Contractors

- GET /contractors
- GET /contractors/facets
- GET /contractors/{id}
- GET /contractors/{id}/awards
- GET /contractors/{id}/contacts
- GET /contractors/{id}/statistics
- GET /contractors/{id}/departments
- GET /contractors/{id}/districts
- GET /contractors/{id}/documents
- POST /contractors/compare
- POST /contractors/{id}/follow
- DELETE /contractors/{id}/follow
- POST /contractors/{id}/correction-request

## Historical Awards

- GET /awards
- GET /awards/{id}
- GET /awards/statistics

## Global AI

- POST /ai/chat
- GET /ai/chat/sessions
- GET /ai/chat/sessions/{id}
- DELETE /ai/chat/sessions/{id}
- POST /ai/contractor-search
- POST /ai/award-search

## Documents

- GET /documents/{id}/preview
- GET /documents/{id}/download
- POST /tenders/{id}/download-zip
- GET /document-jobs/{id}

## Sharing

- GET /tenders/{id}/share
- POST /tenders/{id}/share/pdf
- POST /tenders/{id}/share/image
- POST /share/shortlist
- GET /share/jobs/{id}
- GET /public/t/{slug}
- GET /public/c/{slug}
- GET /public/shortlist/{slug}

## Workspace

- GET /pipeline
- POST /pipeline
- PATCH /pipeline/{id}
- DELETE /pipeline/{id}
- GET /saved-tenders
- POST /saved-tenders
- DELETE /saved-tenders/{id}
- GET /saved-contractors
- POST /saved-contractors
- DELETE /saved-contractors/{id}
- GET /saved-searches
- POST /saved-searches
- PATCH /saved-searches/{id}
- DELETE /saved-searches/{id}
- GET /notifications
- PATCH /notifications/{id}
- GET /calendar

## Administration

- GET /admin/dashboard
- GET /admin/sources
- POST /admin/sources
- PATCH /admin/sources/{id}
- POST /admin/sources/{id}/sync
- GET /admin/jobs
- POST /admin/jobs/{id}/retry
- GET /admin/verification-queue
- POST /admin/verification-queue/{id}/complete
- GET /admin/contractors
- PATCH /admin/contractors/{id}
- POST /admin/contractors/merge
- POST /admin/contractors/{id}/verify-contact
- GET /admin/awards
- POST /admin/awards/{id}/reprocess
- GET /admin/historical-coverage
- GET /admin/contractor-corrections
- GET /admin/ai-config
- POST /admin/ai-config/verify
- PUT /admin/ai-config/key
- PATCH /admin/ai-config/controls
- GET /admin/ai-usage
- GET /admin/audit-logs
- GET /admin/users
- PATCH /admin/users/{id}

All APIs must implement appropriate authentication, authorization, input validation, response schemas, pagination, rate limiting, error handling and OpenAPI documentation.

Add additional endpoints necessary for complete implementation.

---

# PART 31 — SECURITY AND PRIVACY

## Authentication Security

- JWT signature validation
- Issuer and audience validation
- Token expiration
- Secure session handling
- MFA for privileged users
- Privilege escalation prevention
- Secure account recovery

## Application Security

Protect against:

- SQL injection
- XSS
- CSRF
- SSRF
- Broken access control
- Insecure direct object references
- Brute-force attacks
- Credential stuffing
- Malicious uploads
- Prompt injection
- Dependency vulnerabilities

## Ingestion Security

- Restrict worker network access.
- Validate source URLs.
- Block private network addresses.
- Block cloud metadata endpoints.
- Validate redirects.
- Apply document size limits.
- Sandbox document parsing.
- Isolate verification browser sessions.
- Encrypt authorized session credentials.

## Contractor Contact Privacy

- Public business contacts only
- Contact provenance
- Access controls
- Anti-abuse limits
- Correction mechanisms
- Removal mechanisms
- Data retention policies
- Applicable privacy law compliance

## Sharing Security

- Public-field allowlists
- Safe URL generation
- No authentication tokens in share links
- No private company information
- Secure temporary artifact storage
- Rate limits
- Protection against unauthorized access

## AWS Security

- Least-privilege IAM
- KMS encryption
- Private S3 buckets
- Private database subnets
- TLS
- Secrets Manager
- CloudTrail
- CloudWatch alarms
- AWS WAF
- Controlled administrative access

---

# PART 32 — NON-FUNCTIONAL REQUIREMENTS

## Performance

Target under defined representative workloads:

- Search API p95 below 300 milliseconds.
- Cached tender detail response below 500 milliseconds.
- Fast contractor search.
- Efficient frontend rendering.
- Asynchronous AI processing.
- Background document processing.
- Responsive sharing actions.

Measure actual performance.

## Availability

Target 99.9% monthly availability for core application services.

Measure external procurement source and Claude availability separately.

## Scalability

Support horizontal scaling of:

- Web services
- API services
- Ingestion workers
- Historical extraction workers
- Document workers
- Contractor workers
- AI workers
- Notification workers
- Share artifact workers

## Reliability

Implement:

- Controlled retries
- Idempotency
- Dead-letter queues
- Distributed locking
- Recovery checkpoints
- Graceful degradation
- Transaction safety
- Automated backups
- Disaster recovery

## Data Quality

Maintain:

- Source identity
- Original URL
- Extraction timestamp
- Verification timestamp
- Field provenance
- Version history
- Historical coverage

---

# PART 33 — ERROR HANDLING

Handle:

- Invalid input
- Unauthorized access
- Forbidden access
- Missing tender
- Missing contractor
- Missing award
- Missing document
- Expired tender
- Source unavailable
- CAPTCHA verification required
- Network timeout
- Invalid source response
- Document extraction failure
- AI provider failure
- AI rate limit
- Database failure
- Search failure
- Notification failure
- Sharing failure
- PDF generation failure
- Image generation failure

Use standardized error codes and correlation IDs.

Never expose stack traces, credentials or internal infrastructure details.

If Claude is unavailable, core tender search, contractor search, sharing and document access must continue operating.

If a source is unavailable, previously collected records must remain accessible with freshness indicators.

---

# PART 34 — MONITORING AND OBSERVABILITY

Implement:

- Structured logs
- Distributed tracing
- Correlation IDs
- API latency monitoring
- Error rate monitoring
- Database monitoring
- Search monitoring
- Queue monitoring
- Worker health monitoring
- Source availability monitoring
- Historical coverage monitoring
- Contractor data quality monitoring
- AI expenditure monitoring
- Notification monitoring
- Sharing error monitoring
- Security event monitoring

Provide CloudWatch dashboards and actionable alarms.

Never log sensitive credentials or unnecessary personal information.

---

# PART 35 — BACKUP AND DISASTER RECOVERY

Implement:

- Automated RDS backups
- Point-in-time recovery
- S3 versioning
- Document lifecycle policies
- Search snapshots or rebuild capability
- Infrastructure configuration backups
- Database restoration procedures
- Disaster recovery documentation

Define measurable recovery time and recovery point objectives.

Test restoration before production approval.

---

# PART 36 — INFRASTRUCTURE AS CODE

Create complete Terraform configurations for:

- VPC
- Public subnets
- Private subnets
- Routing
- Security groups
- ECS clusters
- ECS services
- ECS task definitions
- ECR repositories
- Application Load Balancer
- RDS PostgreSQL
- OpenSearch
- Redis
- S3
- SQS
- Dead-letter queues
- EventBridge schedules
- Cognito
- IAM
- KMS
- Secrets Manager
- CloudFront
- WAF
- Route 53
- ACM
- CloudWatch dashboards
- CloudWatch alarms
- Backup policies

Provide development, staging and production configurations.

Support configurable infrastructure sizing and AWS cost controls.

Do not hardcode AWS account IDs, passwords, domain names or API keys.

---

# PART 37 — CI/CD

Implement GitHub Actions workflows for:

- Backend linting
- Backend type checking
- Backend unit tests
- API integration tests
- Frontend linting
- Frontend type checking
- Frontend component tests
- Production frontend builds
- Mobile validation
- Docker image builds
- Dependency vulnerability scanning
- Secret scanning
- Container security scanning
- Terraform validation
- Staging deployment
- Database migrations
- Smoke tests
- Controlled production deployment
- Rollback

Use AWS OIDC-based deployment authentication where possible.

Require approval before production deployment.

---

# PART 38 — AUTOMATED TESTING

## 38.1 Mandatory Test Suites

Create and execute:

- Unit tests
- Integration tests
- API contract tests
- Database migration tests
- Frontend component tests
- Browser end-to-end tests
- Mobile application tests
- Authentication tests
- Authorization tests
- Tenant isolation tests
- Source connector tests
- Deduplication tests
- Budget calculation tests
- Historical award tests
- Contractor identity tests
- Contact provenance tests
- AI response validation tests
- Document parsing tests
- Notification tests
- Sharing tests
- Key rotation concurrency tests
- Load tests
- Security tests
- Backup restoration tests

## 38.2 Budget Tests

Verify:

- Official budget overrides estimates.
- ₹20,000 EMD produces ₹10,00,000 under the default assumption.
- Zero EMD produces no estimate.
- Negative values are rejected.
- Missing EMD produces no arbitrary value.
- Explicit percentages override the default assumption.
- Fixed and capped EMD are handled correctly.
- EMD exemptions are handled correctly.
- Indian currency formatting is accurate.
- Decimal precision is preserved.

## 38.3 Ingestion Tests

Verify:

- Duplicate records
- Cross-source duplicates
- Changed HTML
- Missing fields
- Network timeouts
- Rate limiting
- CAPTCHA detection
- Authorized verification recovery
- Session expiration
- Document failures
- Worker interruption
- Retry behavior
- Duplicate job delivery
- Corrigendum detection
- Deadline changes
- Tender cancellation

## 38.4 Contractor and Award Tests

Verify:

- Historical ingestion
- Award extraction
- L1 versus confirmed award
- Multiple contractors per tender
- Multiple awards per contractor
- Joint ventures
- Contractor deduplication
- Similar contractor names
- Award cancellation
- Contract amendments
- Award value calculations
- Registered district filtering
- Project district filtering
- Department filtering
- Work category filtering
- Contact verification
- Missing contacts
- Correction requests
- Duplicate award prevention
- Contractor statistics

## 38.5 AI Tests

Verify:

- Structured output
- Invalid JSON handling
- Missing citations
- Incorrect numerical extraction
- Document version changes
- Provider timeout
- Rate limiting
- Primary key failure
- Fallback behavior
- Spending limits
- Concurrent requests
- Prompt injection resistance
- Unknown information handling
- Natural-language tender search
- Natural-language contractor search
- Tool authorization
- Citation accuracy
- Hallucination prevention

## 38.6 Sharing Tests

Verify:

- Every tender card has a working Share button.
- Every tender card has accessible WhatsApp sharing.
- Share messages contain actual tender data.
- Estimated budgets are correctly labeled.
- Missing values are handled correctly.
- Public tender URLs work.
- Expired tender links remain accessible.
- Cancelled tender status updates correctly.
- WhatsApp message encoding works.
- Native Android sharing works.
- Native iOS sharing works.
- Copy link works.
- Copy summary works.
- Email sharing works.
- PDF generation works.
- Image card generation works.
- QR codes resolve correctly.
- Bulk sharing works.
- Open Graph metadata is correct.
- Private information is excluded.
- Authentication tokens are never shared.

## 38.7 UI/UX Tests

Verify:

- Every visible button works.
- Login and signup work.
- Password recovery works.
- Filters update results.
- Search works.
- Pagination works.
- Contractor profiles open.
- Award documents open.
- Sharing works.
- Document downloads work.
- Mobile navigation works.
- Dark mode works.
- Loading states work.
- Error states work.
- Empty states work.
- No unintended horizontal overflow.
- No broken links.
- No unhandled browser console errors.
- Accessibility requirements are satisfied.

Test representative screen widths including 360px, 390px, 768px, 1024px, 1440px and 1920px.

Capture screenshots of major workflows and visually inspect them.

Fix clipping, overlapping, inconsistent spacing, inaccessible controls and broken layouts.

Never claim a test passed unless it was actually executed.

---

# PART 39 — FUNCTIONAL REQUIREMENTS TRACEABILITY

Maintain a traceability matrix covering:

- FR-001: User authentication
- FR-002: Company profiles
- FR-003: Multi-source tender aggregation
- FR-004: Authorized source verification
- FR-005: Tender normalization
- FR-006: Cross-source deduplication
- FR-007: All district filters
- FR-008: Department hierarchy filters
- FR-009: Financial filters
- FR-010: Full-text and semantic search
- FR-011: EMD budget estimation
- FR-012: Claude tender summaries
- FR-013: Payment terms intelligence
- FR-014: Eligibility matching
- FR-015: Risk analysis
- FR-016: Document checklist
- FR-017: BOQ analysis
- FR-018: Chat with Tender
- FR-019: Corrigendum monitoring
- FR-020: Tender comparison
- FR-021: Personalized recommendations
- FR-022: Document preview and download
- FR-023: ZIP document bundles
- FR-024: WhatsApp sharing
- FR-025: Saved tenders
- FR-026: Bid pipeline
- FR-027: Tender calendar
- FR-028: Deadline reminders
- FR-029: Saved search alerts
- FR-030: Market intelligence
- FR-031: Historical tender intelligence
- FR-032: District opportunity map
- FR-033: Team collaboration
- FR-034: Super Admin
- FR-035: Claude API key management
- FR-036: AI cost management
- FR-037: Source health monitoring
- FR-038: Administrative audit logs
- FR-039: Android application
- FR-040: iOS application
- FR-041: Data export
- FR-042: Backup and recovery
- FR-043: Security monitoring
- FR-044: Dynamic department registry
- FR-045: Dynamic source discovery
- FR-046: Historical archive ingestion
- FR-047: Tender result extraction
- FR-048: Award extraction
- FR-049: Work order extraction
- FR-050: Contractor directory
- FR-051: Contractor identity resolution
- FR-052: Public business contact discovery
- FR-053: Contact provenance
- FR-054: Contractor district filtering
- FR-055: Contractor department filtering
- FR-056: Contractor work category filtering
- FR-057: Historical award filtering
- FR-058: Contractor financial analytics
- FR-059: Contractor profiles
- FR-060: Contractor comparison
- FR-061: Global Claude AI chatbot
- FR-062: Natural-language contractor search
- FR-063: Natural-language award search
- FR-064: Contractor watchlist
- FR-065: Contractor award notifications
- FR-066: Contractor market intelligence
- FR-067: Contractor correction workflow
- FR-068: Historical coverage monitoring
- FR-069: Financial requirement calculator
- FR-070: Recurring procurement intelligence
- FR-071: AI bid preparation assistant
- FR-072: Multi-company collaboration
- FR-073: AWS deployment
- FR-074: Universal tender sharing
- FR-075: Permanent public tender links
- FR-076: Rich social link previews
- FR-077: Shareable tender PDF
- FR-078: Shareable tender image cards
- FR-079: Bulk tender sharing
- FR-080: Native mobile sharing
- FR-081: Contractor profile sharing
- FR-082: Global command palette
- FR-083: Premium responsive design system
- FR-084: Light and dark themes
- FR-085: Accessibility
- FR-086: Interactive AI result components
- FR-087: Document citation navigation
- FR-088: Visual UI regression testing
- FR-089: Subscription-free access enforcement

For every requirement document:

- Implementation location
- Associated API
- Database dependencies
- UI component
- Test coverage
- Actual test result
- Remaining limitations

---

# PART 40 — REPOSITORY STRUCTURE

Create a clean monorepo:

tenderguru/

- apps/web
- apps/mobile
- apps/admin
- services/api
- services/source-discovery
- services/ingestion
- services/historical-awards
- services/contractor-intelligence
- services/document-processing
- services/ai-worker
- services/notifications
- services/share-artifacts
- packages/shared
- packages/ui
- database/migrations
- infrastructure/terraform
- infrastructure/docker
- tests/unit
- tests/integration
- tests/e2e
- tests/security
- tests/load
- tests/visual
- docs
- scripts
- .github/workflows

Include:

- README.md
- .env.example
- Dockerfiles
- docker-compose.yml
- Dependency lockfiles
- API documentation
- Database migrations
- District seed data
- Department registry
- Category seed data
- Source connector registry
- Configuration validation
- Local development instructions
- AWS deployment instructions

Clearly label development fixtures.

Exclude demonstration records from production datasets.

---

# PART 41 — PRODUCTION ACCEPTANCE CRITERIA

Do not describe TenderGuru as production-ready until:

- Mandatory functional requirements are implemented.
- Critical and high-severity security defects are resolved.
- Automated tests are executed.
- Critical workflows pass end-to-end tests.
- Frontend production builds succeed.
- Mobile builds are validated.
- PostgreSQL migrations are validated.
- AWS infrastructure configuration is validated.
- Live connectors are tested against authorized sources.
- Historical award extraction is validated.
- Contractor identity resolution is tested.
- Public business contact provenance is verified.
- Claude API integration is tested using valid credentials.
- Authentication and tenant isolation are verified.
- Document security is verified.
- Sharing functionality is verified.
- Public tender links are verified.
- Backup restoration is tested.
- Monitoring and alerting are configured.
- Deployment and rollback procedures are validated.
- Source coverage limitations are documented.
- External dependencies are documented.
- UI/UX visual inspection is completed.
- No subscription or billing functionality exists.

Do not claim zero bugs.

Do not claim 100% tender coverage without supporting evidence.

Do not claim every historical winner has been identified when source records are unavailable.

---

# PART 42 — PRODUCT SUCCESS METRICS

Track:

- Discovered procurement authorities
- Active connectors
- Verified source coverage
- Tender ingestion freshness
- Metadata completeness
- Duplicate detection accuracy
- Budget estimation accuracy where verifiable
- Historical award coverage
- Contractor identity resolution accuracy
- Public business contact verification
- Search response time
- Document download success
- AI extraction accuracy
- AI citation accuracy
- Notification delivery success
- Share generation success
- Public link availability
- User engagement
- Saved tender engagement
- Contractor search engagement
- System availability

Maintain an auditable source coverage inventory.

---

# PART 43 — FINAL DELIVERABLES

Deliver:

1. Complete TenderGuru web application source code.
2. Complete Android application source code.
3. Complete iOS application source code.
4. Complete Super Admin application.
5. Complete backend source code.
6. Dynamic source discovery engine.
7. Implemented and tested tender ingestion connectors.
8. Historical tender extraction engine.
9. Historical award extraction engine.
10. Contractor intelligence engine.
11. Public business contact discovery system.
12. Claude AI integration.
13. Global TenderGuru AI chatbot.
14. Complete easy-sharing system.
15. WhatsApp sharing.
16. Public tender links.
17. Shareable PDF generation.
18. Shareable image card generation.
19. Native mobile sharing.
20. Premium responsive design system.
21. PostgreSQL schema and migrations.
22. OpenSearch configurations.
23. AWS Terraform infrastructure.
24. Docker configurations.
25. GitHub Actions CI/CD workflows.
26. Automated test suites.
27. Actual test execution reports.
28. Security assessment.
29. UI/UX visual inspection report.
30. Environment variable documentation.
31. Step-by-step AWS deployment instructions.
32. Super Admin operating manual.
33. Source coverage inventory.
34. Historical data coverage report.
35. Backup and recovery instructions.
36. Rollback instructions.
37. Estimated AWS operating costs.
38. PRD-to-implementation traceability matrix.
39. Production acceptance checklist.
40. Documented limitations and unresolved dependencies.
41. Downloadable archive containing the complete repository.

---

# FINAL EXECUTION INSTRUCTION

Build TenderGuru as a complete, advanced, subscription-free and commercially usable procurement intelligence platform for West Bengal.

The platform must combine:

- A2Z West Bengal tender coverage
- All government departments
- All legitimately accessible procurement sources
- GeM procurement
- Historical tender archives
- Previous tender winners
- Contractor Intelligence
- Public business contact discovery
- Claude AI
- Global conversational procurement research
- Automatic EMD × 50 budget estimation
- Advanced smart filters
- Payment terms intelligence
- Eligibility intelligence
- BOQ analysis
- Tender document downloads
- Corrigendum monitoring
- One-click WhatsApp sharing
- Easy sharing on every tender
- Permanent public tender links
- Shareable tender images and PDFs
- Premium and distinctive UI/UX
- Native Android and iOS applications
- Complete Super Admin controls
- Secure AWS production infrastructure

Do not deliver a development roadmap instead of implementation.

Do not implement subscription or billing functionality.

Do not deliver placeholder pages or nonfunctional buttons.

Do not fabricate procurement data.

Do not fabricate successful integrations or test results.

Work through implementation, testing, validation and defect correction until all feasible requirements are satisfied.

Where external credentials, source permissions, infrastructure access or deployment validations are required, clearly document the outstanding dependency.

The ultimate objective is to make TenderGuru the most comprehensive, intelligent, user-friendly and trustworthy procurement research platform for West Bengal.

# END OF FINAL MASTER DEVELOPMENT PROMPT
