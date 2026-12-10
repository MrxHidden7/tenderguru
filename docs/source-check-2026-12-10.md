# Source check, 2026-12-10

Every URL in *TenderGuru_West_Bengal_Tender_Sources.docx* was checked live with the collector's own HTTPS client and robots.txt rules, trusting the same root certificates as the Linux server. 286 distinct URLs; 25 directory rows name authorities without a website (municipalities, "UD&MA directory" and similar) and need directory mapping instead.

"Working" means the collector can read the page. Only the 21 district connectors publish tenders directly; for other working sources the hourly collector saves tender documents for metadata extraction. Timeouts were measured from the development network and may differ on the server.

| Result | URLs |
|---|---|
| Working | 149 |
| Working after this fix | 37 |
| Not reachable | 44 |
| Site refuses its robots.txt | 19 |
| Site forbids automated reading | 10 |
| Server error | 5 |
| Redirects to an insecure or other address | 4 |
| Behind a CAPTCHA | 1 |
| Needs an authorised data feed | 3 |
| Domain hijacked - switched off | 2 |
| Page too large to read | 1 |
| Newspaper - licensed access only | 11 |

**186 of 286 URLs work** for the collector after this change.

## Fixed in this change

- HTTPS client: allows servers without secure renegotiation (the WB state sites on WB-SDC, including pwd, prd, udma, finance, wbpolice) and fetches a missing intermediate certificate from the address in the site certificate, as browsers do. Certificates are still fully verified.
- 26 moved or www-only addresses corrected in `data/source_corrections.json` (for example morth.nic.in to morth.gov.in, bsf.gov.in to bsf.mha.gov.in, banks moved to .bank.in).
- hrbc.in and wbbpe.org now redirect to a proxy site and a gambling site. Both are switched off and never fetched.
- District connectors added for South 24 Parganas, Dakshin Dinajpur and Kalimpong (21 of 23 districts now). Dakshin Dinajpur failed because one PDF was attached to two notices; Kalimpong's "no notice" page no longer counts as a failure. hooghly.nic.in is the same site as the existing Hooghly connector.

## Still not working

- **WB e-Tender portals** (tenders.wb.gov.in, wbtenders.gov.in): the Active Tenders list appears only after a CAPTCHA, and listing pages return "session expired" to automated requests. TenderGuru does not bypass CAPTCHAs. An authorised data feed from NIC or the Finance Department is needed. CPPP (eprocure.gov.in) also shows a CAPTCHA.
- **Kolkata district**: kolkata.gov.in has no DNS record; the district's current site is unknown.
- **Purba Bardhaman**: purbabardhaman.nic.in and purbabardhaman.gov.in did not answer from the check network. The hourly collector keeps trying it from the server.
- **Site policy**: sites whose robots.txt forbids automated reading or refuses access (HTTP 403/500) are respected. They need permission or a manual queue.
- **Broken sites**: expired or mismatched certificates, dead domains and server errors are faults on the publisher's side; they are listed below with the exact reason.

## Every URL

| Group | Authority | URL | Result | Detail |
|---|---|---|---|---|
| Primary procurement portals | New WB e-Tender portal | https://tenders.wb.gov.in/nicgep/app | Needs an authorised data feed | The Active Tenders list shows results only after a CAPTCHA is solved, and plain page requests return a session-expired page. An authorised data feed from NIC or |
| Primary procurement portals | Legacy WB e-Procurement | https://wbtenders.gov.in | Needs an authorised data feed | Public listing pages return a session-expired page to automated requests. An authorised data feed is needed. |
| Primary procurement portals | State tender directory | https://wb.gov.in/government-tender.aspx | Working | tender page found: https://wb.gov.in/government-tender.aspx |
| Primary procurement portals | GeM bids | https://bidplus.gem.gov.in/all-bids | Not reachable | network:RemoteDisconnected('Remote end closed connection without response') |
| Primary procurement portals | Central e-Procurement | https://eprocure.gov.in/eprocure/app | Behind a CAPTCHA | Blocked by CAPTCHA or human verification. An authorized source feed is required. |
| Primary procurement portals | Central e-Publishing | https://eprocure.gov.in/epublish/app | Server error | HTTP 500 from source |
| Primary procurement portals | Railways IREPS | https://ireps.gov.in | Site forbids automated reading | Source robots.txt excludes this path |
| Primary procurement portals | PMGSY procurement | https://pmgsytenders.gov.in | Working | page loads; no tender link on it |
| Primary procurement portals | Coal India procurement | https://coalindiatenders.nic.in | Working | page loads; no tender link on it |
| Primary procurement portals | Indian Oil procurement | https://iocletenders.nic.in | Working | page loads; no tender link on it |
| Primary procurement portals | MSTC auctions | https://mstcecommerce.com | Working | page loads; no tender link on it |
| Primary procurement portals | Government e-Auction | https://eauction.gov.in | Working | page loads; no tender link on it |
| Districts | Alipurduar | https://alipurduar.gov.in | Working | district connector: 5 notices on the first page |
| Districts | Bankura | https://bankura.gov.in | Working | district connector: 10 notices on the first page |
| Districts | Birbhum | https://birbhum.gov.in | Working | district connector: 10 notices on the first page |
| Districts | Cooch Behar | https://coochbehar.gov.in | Working | district connector: 10 notices on the first page |
| Districts | Dakshin Dinajpur | https://ddinajpur.nic.in | Working | district connector: 9 notices on the first page |
| Districts | Darjeeling | https://darjeeling.gov.in | Working | district connector: 12 notices on the first page |
| Districts | Hooghly | https://hooghly.nic.in | Working | district connector: 6 notices on the first page |
| Districts | Howrah | https://howrah.gov.in | Working | district connector: 7 notices on the first page |
| Districts | Jalpaiguri | https://jalpaiguri.gov.in | Working | district connector: 2 notices on the first page |
| Districts | Jhargram | https://jhargram.gov.in | Working | district connector: 9 notices on the first page |
| Districts | Kalimpong | https://kalimpong.gov.in | Working | district connector: the site lists no notices today |
| Districts | Kolkata | https://kolkata.gov.in | Not reachable | the domain no longer resolves |
| Districts | Malda | https://malda.gov.in | Working | district connector: 12 notices on the first page |
| Districts | Murshidabad | https://murshidabad.gov.in | Working | district connector: 10 notices on the first page |
| Districts | Nadia | https://nadia.gov.in | Working | district connector: 11 notices on the first page |
| Districts | North 24 Parganas | https://north24parganas.gov.in | Working | district connector: 4 notices on the first page |
| Districts | Paschim Bardhaman | https://paschimbardhaman.gov.in | Working | district connector: 2 notices on the first page |
| Districts | Paschim Medinipur | https://paschimmedinipur.gov.in | Working | district connector: 13 notices on the first page |
| Districts | Purba Bardhaman | https://purbabardhaman.nic.in | Not reachable | no response within 12 seconds |
| Districts | Purba Medinipur | https://purbamedinipur.gov.in | Working | district connector: 6 notices on the first page |
| Districts | Purulia | https://purulia.gov.in | Working | district connector: 9 notices on the first page |
| Districts | South 24 Parganas | https://s24pgs.gov.in | Working | district connector: 5 notices on the first page |
| Districts | Uttar Dinajpur | https://uttardinajpur.gov.in | Working | district connector: 6 notices on the first page |
| State departments | Public Works | https://pwd.wb.gov.in | Working after this fix | fixed: server lacks secure renegotiation; page loads; no tender link on it |
| State departments | Public Health Engineering | https://wbphed.gov.in | Working after this fix | fixed: site omits its intermediate certificate; tender page found: https://wbphed.gov.in/en/tenders |
| State departments | Irrigation and Waterways | https://wbiwd.gov.in | Not reachable | no response within 12 seconds |
| State departments | Panchayat and Rural Development | https://prd.wb.gov.in | Working after this fix | fixed: server lacks secure renegotiation; tender page found: https://prd.wb.gov.in/tenders/list |
| State departments | Urban Development and Municipal Affairs | https://udma.wb.gov.in | Working after this fix | fixed: server lacks secure renegotiation; tender page found: https://udma.wb.gov.in/tender |
| State departments | Health and Family Welfare | https://wbhealth.gov.in | Working after this fix | fixed: certificate:Hostname mismatch, certificate is not valid for 'wbhealth.gov.in'.; address corrected to https://www.wbhealth.gov.in (only the www host serve |
| State departments | Agriculture | https://matirkatha.net | Not reachable | no response within 12 seconds |
| State departments | Agricultural Marketing | https://wbagrimarketing.gov.in | Not reachable | the domain no longer resolves |
| State departments | Animal Resources Development | https://ard.wb.gov.in | Working after this fix | fixed: server lacks secure renegotiation; page loads; no tender link on it |
| State departments | Forest | https://westbengalforest.gov.in | Not reachable | no response within 12 seconds |
| State departments | Finance | https://finance.wb.gov.in | Working after this fix | fixed: server lacks secure renegotiation; 1 tender documents linked |
| State departments | Food and Supplies | https://food.wb.gov.in | Working | page loads; no tender link on it |
| State departments | Housing | https://wbhousing.gov.in | Not reachable | no response within 12 seconds |
| State departments | Transport | https://transport.wb.gov.in | Site forbids automated reading | Source robots.txt excludes this path |
| State departments | Tourism | https://wbtourism.gov.in | Working after this fix | fixed: server lacks secure renegotiation; tender page found: https://wbtourism.gov.in/home/tender |
| State departments | School Education | https://banglarshiksha.gov.in | Not reachable | no response within 12 seconds |
| State departments | Higher Education | https://wbhed.gov.in | Not reachable | no response within 12 seconds |
| State departments | Technical Education and Skill Development | https://sctvesd.wb.gov.in | Working after this fix | fixed: server lacks secure renegotiation; page loads; no tender link on it |
| State departments | Labour | https://wblabour.gov.in | Not reachable | no response within 12 seconds |
| State departments | Land and Land Reforms | https://banglarbhumi.gov.in | Working after this fix | fixed: server lacks secure renegotiation; page loads; no tender link on it |
| State departments | Home and Hill Affairs | https://home.wb.gov.in | Working after this fix | fixed: server lacks secure renegotiation; tender page found: https://home.wb.gov.in/tender |
| State departments | Disaster Management and Civil Defence | https://wbdmd.gov.in | Not reachable | no response within 12 seconds |
| Local government directories | Local Government Directory | https://lgdirectory.gov.in | Working | page loads; no tender link on it |
| Local government directories | Panchayat department | https://prd.wb.gov.in | Working after this fix | fixed: server lacks secure renegotiation; tender page found: https://prd.wb.gov.in/tenders/list |
| Local government directories | Panchayat tender listing (candidate) | https://prd.wb.gov.in/tenders/list | Working after this fix | fixed: server lacks secure renegotiation; tender page found: https://prd.wb.gov.in/tenders/list |
| Local government directories | eGramSwaraj (works records) | https://egramswaraj.gov.in | Working | page loads; no tender link on it |
| Local government directories | MGNREGA (works records) | https://nrega.nic.in | Working | page loads; no tender link on it |
| Local government directories | PMGSY (scheme records) | https://pmgsy.nic.in | Not reachable | no response within 12 seconds |
| Local government directories | Rural road works records | https://omms.nic.in | Not reachable | the domain no longer resolves |
| Municipal and urban bodies | Kolkata Municipal Corporation | https://kmcgov.in | Not reachable | the server closes the connection |
| Municipal and urban bodies | Howrah Municipal Corporation | https://myhmc.in | Site refuses its robots.txt | HTTP 403 from source |
| Municipal and urban bodies | Bidhannagar Municipal Corporation | https://bmcwbgov.in | Working | tender page found: https://bmcwbgov.in/index.php/important-links/tender |
| Municipal and urban bodies | Asansol Municipal Corporation | https://asansolmunicipalcorporation.org | Working | page loads; no tender link on it |
| Municipal and urban bodies | Durgapur Municipal Corporation | https://durgapurmunicipalcorporation.org | Working | tender page found: https://durgapurmunicipalcorporation.org/tender.php |
| Municipal and urban bodies | Siliguri Municipal Corporation | https://siligurismc.in | Working | tender page found: https://www.siligurismc.in/tender.php |
| Municipal and urban bodies | UD&MA tender listing (candidate) | https://udma.wb.gov.in/public/tender | Server error | HTTP 404 from source |
| Municipal and urban bodies | KMDA | https://kmda.wb.gov.in | Working after this fix | fixed: server lacks secure renegotiation; tender page found: https://kmda.wb.gov.in/main/active_tenders |
| Municipal and urban bodies | HIDCO | https://wbhidcoltd.com | Working | tender page found: https://www.wbhidcoltd.com/tender |
| Municipal and urban bodies | NKDA | https://nkdamar.org | Working | tender page found: https://nkdamar.org/tender/new |
| Municipal and urban bodies | ADDA | https://addaonline.in | Working | tender page found: https://addaonline.in/tenders/about-etendering/ |
| Municipal and urban bodies | Haldia Development Authority | https://hda.gov.in | Working | tender page found: https://hda.gov.in/tender |
| Municipal and urban bodies | SJDA | https://sjda.org | Working | tender page found: https://sjda.org/Tender/0 |
| Municipal and urban bodies | Digha Sankarpur Development Authority | https://dsda.org.in | Working | tender page found: https://dsda.org.in/current-tenders |
| Municipal and urban bodies | Hooghly River Bridge Commissioners | https://hrbc.in | Domain hijacked - switched off | The domain now redirects to an unrelated proxy site. Never crawl or link it; find the Commissioners' current site through the parent department. |
| Power, industry and corporations | WBSEDCL | https://wbsedcl.in | Site refuses its robots.txt | HTTP 403 from source |
| Power, industry and corporations | WBSETCL | https://wbsetcl.in | Working | tender page found: https://wbsetcl.in/tender.php |
| Power, industry and corporations | WBPDCL | https://wbpdcl.co.in | Working | page loads; no tender link on it |
| Power, industry and corporations | Durgapur Projects Limited | https://dpl.net.in | Working | tender page found: https://dpl.net.in/tender-details/eyJpdiI6IjZka01Ba1htWE4ycmdUT0huTzZzVmc9PSIsInZhbHVlIjoiaVhhQ2dtaXpTVjEySEd6TDFoQkFzQT09IiwibWFjIjoiZDFkNGE |
| Power, industry and corporations | WBREDA | https://wbreda.org | Working | tender page found: https://www.wbreda.org/category/tenders-archive/ |
| Power, industry and corporations | WBERC | https://wberc.gov.in | Site refuses its robots.txt | HTTP 403 from source |
| Power, industry and corporations | State Load Despatch Centre | https://wbsldc.in | Working | page loads; no tender link on it |
| Power, industry and corporations | Damodar Valley Corporation | https://dvc.gov.in | Site forbids automated reading | Source robots.txt excludes this path |
| Power, industry and corporations | NTPC | https://ntpc.co.in | Site refuses its robots.txt | HTTP 403 from source |
| Power, industry and corporations | Power Grid | https://powergrid.in | Redirects to an insecure or other address | Redirect or page link leaves the registered source host |
| Power, industry and corporations | WB Industrial Development Corporation | https://wbidc.com | Working | tender page found: https://wbidc.com/home/tenders-and-notices |
| Power, industry and corporations | WB Industrial Infrastructure Development Corporation | https://wbiidc.org | Working | page loads; no tender link on it |
| Power, industry and corporations | WB Small Industries Development Corporation | https://wbsidcl.in | Working | tender page found: https://www.wbsidcl.in/others/downloads/tenders/engineering-tenders |
| Power, industry and corporations | WB Mineral Development and Trading Corporation | https://wbmdtc.com | Not reachable | the domain no longer resolves |
| Power, industry and corporations | WEBEL | https://webel.in | Working after this fix | fixed: server lacks secure renegotiation; tender page found: https://webel.in/tenders |
| Power, industry and corporations | WB Forest Development Corporation | https://wbfdc.com | Working | tender page found: https://wbfdc.com/tender.php |
| Power, industry and corporations | WB State Marketing Board | https://wbsamb.com | Working | page loads; no tender link on it |
| Power, industry and corporations | WB State Fisheries Development Corporation | https://wbsfdc.com | Not reachable | site certificate is invalid: Hostname mismatch, certificate is not valid for 'wbsfdc.com'. |
| Power, industry and corporations | WB State Cooperative Bank | https://wbstcb.com | Working | address corrected to https://wbstcb.bank.in (wbstcb.com redirects to wbstcb.bank.in); tender page found: https://wbstcb.bank.in/tenders |
| Power, industry and corporations | WB Khadi and Village Industries Board | https://wbkvib.org.in | Working | tender page found: https://wbkvib.org.in/khadi/index.php/homepage/notices-tenders.html |
| Power, industry and corporations | WB Financial Corporation | https://wbfconline.com | Not reachable | the domain no longer resolves |
| Power, industry and corporations | WB Tourism Development Corporation | https://wbtdcl.com | Redirects to an insecure or other address | Redirect or page link leaves the registered source host |
| Power, industry and corporations | WB Transport Corporation | https://wbtc.co.in | Not reachable | no response within 12 seconds |
| Power, industry and corporations | North Bengal State Transport Corporation | https://nbstc.in | Working | tender page found: https://nbstc.in/tender.php |
| Power, industry and corporations | South Bengal State Transport Corporation | https://sbstc.co.in | Not reachable | no response within 12 seconds |
| Other state bodies and health | WB Medical Services Corporation | https://wbmsc.gov.in | Working | tender page found: https://wbmsc.gov.in/tender.php |
| Other state bodies and health | WB Pollution Control Board | https://wbpcb.gov.in | Working after this fix | fixed: wrong or moved address; address corrected to https://www.wbpcb.gov.in (the bare domain has no DNS record; the www host answers); page loads; no tender li |
| Other state bodies and health | WB Biodiversity Board | https://wbbb.gov.in | Not reachable | the domain no longer resolves |
| Other state bodies and health | WB Minority Development and Finance Corporation | https://wbmdfc.org | Site refuses its robots.txt | HTTP 403 from source |
| Other state bodies and health | WB State Beverages Corporation | https://bevco.wb.gov.in | Working after this fix | fixed: server lacks secure renegotiation; page loads; no tender link on it |
| Other state bodies and health | National Health Mission | https://nhm.gov.in | Not reachable | no response within 12 seconds |
| Other state bodies and health | Swasthya Saathi | https://swasthyasathi.gov.in | Working | page loads; no tender link on it |
| Other state bodies and health | ESIC | https://esic.gov.in | Working | tender page found: https://esic.gov.in/tenders |
| Other state bodies and health | AIIMS Kalyani | https://aiimskalyani.edu.in | Working | page loads; no tender link on it |
| Other state bodies and health | Chittaranjan National Cancer Institute | https://cnci.ac.in | Not reachable | the server closes the connection |
| Universities | Calcutta University | https://caluniv.ac.in | Server error | HTTP 307 from source |
| Universities | Jadavpur University | https://jadavpuruniversity.in | Working after this fix | fixed: site omits its intermediate certificate; page loads; no tender link on it |
| Universities | Burdwan University | https://buruniv.ac.in | Site refuses its robots.txt | HTTP 403 from source |
| Universities | North Bengal University | https://nbu.ac.in | Not reachable | no response within 12 seconds |
| Universities | Kalyani University | https://klyuniv.ac.in | Working | tender page found: https://klyuniv.ac.in/tender/ |
| Universities | Vidyasagar University | https://vidyasagar.ac.in | Working | page loads; no tender link on it |
| Universities | Rabindra Bharati University | https://rbu.ac.in | Working | tender page found: https://rbu.ac.in/home/tender |
| Universities | West Bengal State University | https://wbsu.ac.in | Site refuses its robots.txt | HTTP 500 from source |
| Universities | Bankura University | https://bankurauniv.ac.in | Working | 5 tender documents linked |
| Universities | Cooch Behar Panchanan Barma University | https://cbpbu.ac.in | Working | tender page found: https://cbpbu.ac.in/tender-notice.php |
| Universities | Sidho-Kanho-Birsha University | https://skbu.ac.in | Site forbids automated reading | Source robots.txt excludes this path |
| Universities | University of Gour Banga | https://ugb.ac.in | Working | tender page found: https://ugb.ac.in/tender.php |
| Universities | Kazi Nazrul University | https://knu.ac.in | Working after this fix | fixed: certificate:Hostname mismatch, certificate is not valid for 'knu.ac.in'.; address corrected to https://www.knu.ac.in (the certificate covers only the www |
| Universities | Presidency University | https://presiuniv.ac.in | Working | page loads; no tender link on it |
| Universities | Aliah University | https://aliah.ac.in | Working | tender page found: https://aliah.ac.in/tender.php |
| Universities | Diamond Harbour Women’s University | https://dhwu.ac.in | Working | tender page found: https://dhwu.ac.in/tender.php |
| Universities | Sanskrit College and University | https://sanskritcollegeanduniversity.ac.in | Working | tender page found: https://sanskritcollegeanduniversity.ac.in/tender.php |
| Universities | Netaji Subhas Open University | https://wbnsou.ac.in | Working | page loads; no tender link on it |
| Universities | MAKAUT | https://makautwb.ac.in | Working | page loads; no tender link on it |
| Universities | WB University of Health Sciences | https://wbuhs.ac.in | Working | 1 tender documents linked |
| Universities | Bidhan Chandra Krishi Viswavidyalaya | https://bckv.edu.in | Working | tender page found: https://bckv.edu.in/index.php/en/tenders-en |
| Universities | Uttar Banga Krishi Viswavidyalaya | https://ubkv.ac.in | Working | tender page found: https://www.ubkv.ac.in/tender/ |
| Universities | WB National University of Juridical Sciences | https://nujs.edu | Working | tender page found: https://www.nujs.edu/home/tenders/ |
| Universities | Raiganj University | https://raiganjuniversity.ac.in | Working | page loads; no tender link on it |
| Education, security and judiciary | WB Board of Secondary Education | https://wbbse.wb.gov.in | Working after this fix | fixed: server lacks secure renegotiation; page loads; no tender link on it |
| Education, security and judiciary | WB Council of Higher Secondary Education | https://wbchse.wb.gov.in | Working after this fix | fixed: server lacks secure renegotiation; page loads; no tender link on it |
| Education, security and judiciary | WB Board of Primary Education | https://wbbpe.org | Domain hijacked - switched off | The domain now redirects to an unrelated gambling site. Never crawl or link it; find the Board's current site through the School Education department. |
| Education, security and judiciary | WB Board of Madrasah Education | https://wbbme.org | Working | tender page found: https://wbbme.org/tender |
| Education, security and judiciary | WB Technical and Vocational Council | https://sctvesd.wb.gov.in | Working after this fix | fixed: server lacks secure renegotiation; page loads; no tender link on it |
| Education, security and judiciary | WB College Service Commission | https://wbcsconline.in | Working | 17 tender documents linked |
| Education, security and judiciary | WB School Service Commission | https://westbengalssc.com | Working | page loads; no tender link on it |
| Education, security and judiciary | WB Joint Entrance Examinations Board | https://wbjeeb.nic.in | Working | page loads; no tender link on it |
| Education, security and judiciary | West Bengal Police | https://wbpolice.gov.in | Working after this fix | fixed: server lacks secure renegotiation; page loads; no tender link on it |
| Education, security and judiciary | Kolkata Police | https://kolkatapolice.gov.in | Working after this fix | fixed: server lacks secure renegotiation; tender page found: https://kolkatapolice.gov.in/tenders/ |
| Education, security and judiciary | CID | https://cidwestbengal.gov.in | Not reachable | no response within 12 seconds |
| Education, security and judiciary | Calcutta High Court | https://calcuttahighcourt.gov.in | Site refuses its robots.txt | HTTP 403 from source |
| Education, security and judiciary | District courts | https://districts.ecourts.gov.in | Not reachable | the domain no longer resolves |
| Education, security and judiciary | WB Legislative Assembly | https://wbassembly.gov.in | Not reachable | no response within 12 seconds |
| Education, security and judiciary | WB Public Service Commission | https://psc.wb.gov.in | Site refuses its robots.txt | Blocked by CAPTCHA or human verification. An authorized source feed is required. |
| Education, security and judiciary | Chief Electoral Officer | https://ceowestbengal.nic.in | Not reachable | site certificate is invalid: certificate has expired |
| Central infrastructure and defence | Eastern Railway | https://er.indianrailways.gov.in | Working | tender page found: https://er.indianrailways.gov.in/offerings/tenders |
| Central infrastructure and defence | South Eastern Railway | https://ser.indianrailways.gov.in | Working | tender page found: https://ser.indianrailways.gov.in/offerings/tenders |
| Central infrastructure and defence | Northeast Frontier Railway | https://nfr.indianrailways.gov.in | Working | tender page found: https://nfr.indianrailways.gov.in/offerings/tenders |
| Central infrastructure and defence | Metro Railway Kolkata | https://mtp.indianrailways.gov.in | Working | tender page found: https://mtp.indianrailways.gov.in/offerings/tenders-related |
| Central infrastructure and defence | Chittaranjan Locomotive Works | https://clw.indianrailways.gov.in | Working | tender page found: https://clw.indianrailways.gov.in/offerings/tenders |
| Central infrastructure and defence | Kolkata Metro Rail Corporation | https://kmrc.in | Working | tender page found: https://kmrc.in/tenders.php?content_type=active |
| Central infrastructure and defence | RVNL | https://rvnl.org | Working | page loads; no tender link on it |
| Central infrastructure and defence | IRCON | https://ircon.org | Working | tender page found: https://ircon.org/tender/tender-notice |
| Central infrastructure and defence | RITES | https://rites.com | Working after this fix | fixed: site omits its intermediate certificate; tender page found: https://rites.com/tender |
| Central infrastructure and defence | RailTel | https://railtel.in | Not reachable | the server rejects modern secure connections |
| Central infrastructure and defence | IRCTC | https://irctc.com | Site forbids automated reading | Source robots.txt excludes this path |
| Central infrastructure and defence | NHAI | https://nhai.gov.in | Working | page loads; no tender link on it |
| Central infrastructure and defence | NHIDCL | https://nhidcl.com | Working after this fix | fixed: site omits its intermediate certificate; tender page found: https://nhidcl.com/tender |
| Central infrastructure and defence | MoRTH | https://morth.nic.in | Working | address corrected to https://morth.gov.in (morth.nic.in redirects to morth.gov.in); page loads; no tender link on it |
| Central infrastructure and defence | Airports Authority of India | https://aai.aero | Site forbids automated reading | Source robots.txt excludes this path |
| Central infrastructure and defence | SMP Kolkata / Haldia Dock | https://smportkolkata.shipping.gov.in | Redirects to an insecure or other address | Redirect or page link leaves the registered source host |
| Central infrastructure and defence | Inland Waterways Authority | https://iwai.nic.in | Not reachable | no response within 12 seconds |
| Central infrastructure and defence | CPWD | https://cpwd.gov.in | Working | tender page found: https://cpwd.gov.in/cpwde_tender.aspx |
| Central infrastructure and defence | Military Engineer Services | https://mes.gov.in | Working | tender page found: https://mes.gov.in/tenders |
| Central infrastructure and defence | Border Roads Organisation | https://bro.gov.in | Site refuses its robots.txt | HTTP 403 from source |
| Central infrastructure and defence | DRDO | https://drdo.gov.in | Redirects to an insecure or other address | Redirect or page link leaves the registered source host |
| Central infrastructure and defence | BSF / CRPF / CISF / SSB | https://bsf.gov.in | Site forbids automated reading | address corrected to https://bsf.mha.gov.in (bsf.gov.in redirects to bsf.mha.gov.in); Source robots.txt excludes this path |
| Central infrastructure and defence | BSF / CRPF / CISF / SSB | https://crpf.gov.in | Working | address corrected to https://crpf.mha.gov.in (crpf.gov.in redirects to crpf.mha.gov.in); tender page found: https://crpf.mha.gov.in/hi/Tenders |
| Central infrastructure and defence | BSF / CRPF / CISF / SSB | https://cisf.gov.in | Working | address corrected to https://cisf.mha.gov.in (cisf.gov.in redirects to cisf.mha.gov.in); tender page found: https://cisf.mha.gov.in/cisf_dbim_hindi/tender.php |
| Central infrastructure and defence | BSF / CRPF / CISF / SSB | https://ssb.gov.in | Site forbids automated reading | address corrected to https://ssb.mha.gov.in (ssb.gov.in redirects to ssb.mha.gov.in); Source robots.txt excludes this path |
| Central infrastructure and defence | Indian Coast Guard | https://indiancoastguard.gov.in | Site refuses its robots.txt | HTTP 403 from source |
| Central infrastructure and defence | GRSE | https://grse.in | Working | tender page found: https://grse.in/tender/ |
| Central infrastructure and defence | AWEIL | https://aweil.in | Working | tender page found: https://aweil.in/tender |
| Central infrastructure and defence | Defence Estates | https://dgde.gov.in | Working | page loads; no tender link on it |
| Central PSUs and financial institutions | Coal India / Eastern Coalfields | https://coalindia.in | Working after this fix | fixed: wrong or moved address; address corrected to https://www.coalindia.in (the bare domain has no DNS record; the www host answers); tender page found: https |
| Central PSUs and financial institutions | Coal India / Eastern Coalfields | https://easterncoal.nic.in | Not reachable | no response within 12 seconds |
| Central PSUs and financial institutions | SAIL (Durgapur, IISCO, Alloy Steels) | https://sail.co.in | Working after this fix | fixed: site omits its intermediate certificate; page loads; no tender link on it |
| Central PSUs and financial institutions | Indian Oil / BPCL / HPCL | https://iocl.com | Server error | HTTP 307 from source |
| Central PSUs and financial institutions | Indian Oil / BPCL / HPCL | https://bharatpetroleum.in | Working | tender page found: https://www.bharatpetroleum.in/tenders/tenders.aspx |
| Central PSUs and financial institutions | Indian Oil / BPCL / HPCL | https://hindustanpetroleum.com | Working | page loads; no tender link on it |
| Central PSUs and financial institutions | ONGC / GAIL | https://ongcindia.com | Working | page loads; no tender link on it |
| Central PSUs and financial institutions | ONGC / GAIL | https://gailonline.com | Working | page loads; no tender link on it |
| Central PSUs and financial institutions | BHEL / BSNL | https://bhel.com | Working | page loads; no tender link on it |
| Central PSUs and financial institutions | BHEL / BSNL | https://bsnl.co.in | Not reachable | no response within 12 seconds |
| Central PSUs and financial institutions | Balmer Lawrie | https://balmerlawrie.com | Working | tender page found: https://www.balmerlawrie.com/tenders/active-tenders |
| Central PSUs and financial institutions | Bridge and Roof | https://bridgeroof.co.in | Working | tender page found: https://bridgeroof.co.in/tenders |
| Central PSUs and financial institutions | Andrew Yule / Braithwaite | https://andrewyule.com | Working | tender page found: https://andrewyule.com/tender_display.php?type=T3Blbg== |
| Central PSUs and financial institutions | Andrew Yule / Braithwaite | https://braithwaiteindia.com | Working | page loads; no tender link on it |
| Central PSUs and financial institutions | Hindustan Copper | https://hindustancopper.com | Working | tender page found: https://hindustancopper.com/HindiPage/TenderList |
| Central PSUs and financial institutions | NPCC / NBCC / EPI / WAPCOS | https://npcc.gov.in | Not reachable | no response within 12 seconds |
| Central PSUs and financial institutions | NPCC / NBCC / EPI / WAPCOS | https://nbccindia.in | Site forbids automated reading | Source robots.txt excludes this path |
| Central PSUs and financial institutions | NPCC / NBCC / EPI / WAPCOS | https://epi.gov.in | Working after this fix | fixed: site omits its intermediate certificate; tender page found: https://epi.gov.in/tender |
| Central PSUs and financial institutions | NPCC / NBCC / EPI / WAPCOS | https://wapcos.co.in | Working | tender page found: https://www.wapcos.co.in/hindi/currenttender/ |
| Central PSUs and financial institutions | FCI / CWC | https://fci.gov.in | Working | page loads; no tender link on it |
| Central PSUs and financial institutions | FCI / CWC | https://cewacor.nic.in | Working | page loads; no tender link on it |
| Central PSUs and financial institutions | National Jute Board / JCI / Tea Board | https://jute.com | Working | page loads; no tender link on it |
| Central PSUs and financial institutions | National Jute Board / JCI / Tea Board | https://jutecorp.in | Working | tender page found: https://jutecorp.in/hi/active-tenders |
| Central PSUs and financial institutions | National Jute Board / JCI / Tea Board | https://teaboard.gov.in | Working | page loads; no tender link on it |
| Central PSUs and financial institutions | SPMCIL / India Government Mint | https://spmcil.com | Working | tender page found: https://www.spmcil.com/tenders/ |
| Central PSUs and financial institutions | NSIC / India Post | https://nsic.co.in | Site refuses its robots.txt | HTTP 500 from source |
| Central PSUs and financial institutions | NSIC / India Post | https://indiapost.gov.in | Working | tender page found: https://www.indiapost.gov.in/tenders |
| Central PSUs and financial institutions | EPFO / Income Tax / CBIC | https://epfindia.gov.in | Working after this fix | fixed: wrong or moved address; address corrected to https://www.epfo.gov.in (www.epfindia.gov.in redirects to www.epfo.gov.in); tender page found: https://www.e |
| Central PSUs and financial institutions | EPFO / Income Tax / CBIC | https://incometaxindia.gov.in | Site refuses its robots.txt | HTTP 403 from source |
| Central PSUs and financial institutions | EPFO / Income Tax / CBIC | https://cbic.gov.in | Working after this fix | fixed: site omits its intermediate certificate; page loads; no tender link on it |
| Central PSUs and financial institutions | SBI / UCO / PNB | https://sbi.co.in | Site refuses its robots.txt | Redirect or page link leaves the registered source host |
| Central PSUs and financial institutions | SBI / UCO / PNB | https://ucobank.com | Working | address corrected to https://uco.bank.in (ucobank.com redirects to uco.bank.in); tender page found: https://uco.bank.in/tenders/notices |
| Central PSUs and financial institutions | SBI / UCO / PNB | https://pnbindia.in | Not reachable | site certificate is invalid: certificate has expired |
| Central PSUs and financial institutions | Bank of Baroda / Bank of India | https://bankofbaroda.in | Working | address corrected to https://bankofbaroda.bank.in (bankofbaroda.in redirects to bankofbaroda.bank.in); tender page found: https://bankofbaroda.bank.in/tenders |
| Central PSUs and financial institutions | Bank of Baroda / Bank of India | https://bankofindia.co.in | Site refuses its robots.txt | Blocked by CAPTCHA or human verification. An authorized source feed is required. |
| Central PSUs and financial institutions | Canara / Union Bank / Indian Bank | https://canarabank.com | Working | address corrected to https://www.canarabank.bank.in (canarabank.com redirects to www.canarabank.bank.in); tender page found: https://www.canarabank.bank.in/web/ |
| Central PSUs and financial institutions | Canara / Union Bank / Indian Bank | https://unionbankofindia.co.in | Not reachable | site certificate is invalid: Hostname mismatch, certificate is not valid for 'unionbankofindia.co.in'. |
| Central PSUs and financial institutions | Canara / Union Bank / Indian Bank | https://indianbank.in | Working | address corrected to https://indianbank.bank.in (indianbank.in redirects to indianbank.bank.in); tender page found: https://indianbank.bank.in/en/tender |
| Central PSUs and financial institutions | Central Bank / IOB | https://centralbankofindia.co.in | Not reachable | the domain no longer resolves |
| Central PSUs and financial institutions | Central Bank / IOB | https://iob.in | Server error | HTTP 404 from source |
| Central PSUs and financial institutions | Bank of Maharashtra / Punjab & Sind | https://bankofmaharashtra.in | Not reachable | no response within 12 seconds |
| Central PSUs and financial institutions | Bank of Maharashtra / Punjab & Sind | https://punjabandsindbank.co.in | Not reachable | the domain no longer resolves |
| Central PSUs and financial institutions | RBI / NABARD / SIDBI | https://rbi.org.in | Site refuses its robots.txt | HTTP 418 from source |
| Central PSUs and financial institutions | RBI / NABARD / SIDBI | https://nabard.org | Working after this fix | fixed: site omits its intermediate certificate; address corrected to https://www.nabard.org (only the www host serves the site); tender page found: https://www. |
| Central PSUs and financial institutions | RBI / NABARD / SIDBI | https://sidbi.in | Working | tender page found: https://www.sidbi.in/en/tenders |
| Central PSUs and financial institutions | LIC / National Insurance | https://licindia.in | Working | tender page found: https://licindia.in/web/guest/tender-award |
| Central PSUs and financial institutions | LIC / National Insurance | https://nationalinsurance.nic.co.in | Working | tender page found: https://nationalinsurance.nic.co.in/tenders |
| Central PSUs and financial institutions | New India / Oriental / United India | https://newindia.co.in | Page too large to read | Response exceeds the listing size limit |
| Central PSUs and financial institutions | New India / Oriental / United India | https://orientalinsurance.org.in | Working | tender page found: https://orientalinsurance.org.in/tenders |
| Central PSUs and financial institutions | New India / Oriental / United India | https://uiic.co.in | Working | tender page found: https://uiic.co.in/web/tenders-rfp |
| Research and institutions | IIT Kharagpur | https://iitkgp.ac.in | Not reachable | the server closes the connection |
| Research and institutions | IIM Calcutta | https://iimcal.ac.in | Working | tender page found: https://www.iimcal.ac.in/tenders |
| Research and institutions | NIT Durgapur | https://nitdgp.ac.in | Working | tender page found: https://nitdgp.ac.in/p/tenders |
| Research and institutions | IIEST Shibpur | https://iiests.ac.in | Working after this fix | fixed: wrong or moved address; address corrected to https://www.iiests.ac.in (the bare domain has no DNS record; the www host answers); page loads; no tender li |
| Research and institutions | IISER Kolkata | https://iiserkol.ac.in | Working | page loads; no tender link on it |
| Research and institutions | Indian Statistical Institute | https://isical.ac.in | Working after this fix | fixed: wrong or moved address; address corrected to https://www.isical.ac.in (the bare domain has no DNS record; the www host answers); tender page found: https |
| Research and institutions | Visva-Bharati | https://visvabharati.ac.in | Working | page loads; no tender link on it |
| Research and institutions | Saha Institute | https://saha.ac.in | Working | address corrected to https://www.saha.ac.in/web/ (saha.ac.in redirects through plain http to www.saha.ac.in/web/; the secure address is used directly); tender p |
| Research and institutions | Bose Institute | https://jcbose.ac.in | Working | page loads; no tender link on it |
| Research and institutions | IACS | https://iacs.res.in | Working | tender page found: https://iacs.res.in/Tenders |
| Research and institutions | CSIR CGCRI / CMERI | https://cgcri.res.in | Working after this fix | fixed: wrong or moved address; address corrected to https://www.cgcri.res.in (the bare domain has no DNS record; the www host answers); tender page found: https |
| Research and institutions | CSIR CGCRI / CMERI | https://cmeri.res.in | Working | tender page found: https://cmeri.res.in/active-tender |
| Research and institutions | ICAR CIFRI | https://cifri.res.in | Working | tender page found: https://cifri.res.in/tender.html |
| Research and institutions | NIBMG | https://nibmg.ac.in | Working after this fix | fixed: wrong or moved address; address corrected to https://www.nibmg.ac.in (the bare domain has no DNS record; the www host answers); tender page found: https: |
| Research and institutions | National Institute of Homoeopathy | https://nih.nic.in | Not reachable | the domain no longer resolves |
| Research and institutions | NILD | https://nild.nic.in | Working | tender page found: https://nild.nic.in/tender/ |
| Research and institutions | NIFT Kolkata | https://nift.ac.in | Working | tender page found: https://nift.ac.in/tenders |
| Research and institutions | Geological Survey of India | https://gsi.gov.in | Working | page loads; no tender link on it |
| Research and institutions | Botanical / Zoological Survey | https://bsi.gov.in | Not reachable | no response within 12 seconds |
| Research and institutions | Botanical / Zoological Survey | https://zsi.gov.in | Working | tender page found: https://zsi.gov.in/officecorner/tenders |
| Research and institutions | Survey of India | https://surveyofindia.gov.in | Site refuses its robots.txt | HTTP 500 from source |
| Research and institutions | Indian Museum | https://indianmuseumkolkata.org | Working | tender page found: https://indianmuseumkolkata.org/tender/ |
| Research and institutions | Victoria Memorial Hall | https://victoriamemorial-cal.org | Working | tender page found: https://victoriamemorial-cal.org/tender/ |
| Research and institutions | National Council of Science Museums | https://ncsm.gov.in | Working | tender page found: https://ncsm.gov.in/hi/notice/tenders |
| Research and institutions | KVS / NVS | https://kvsangathan.nic.in | Working | address corrected to https://kvs.gov.in (kvsangathan.nic.in redirects to kvs.gov.in); page loads; no tender link on it |
| Research and institutions | KVS / NVS | https://navodaya.gov.in | Working | page loads; no tender link on it |
| Research and institutions | National Library | https://nationallibrary.gov.in | Site refuses its robots.txt | Blocked by CAPTCHA or human verification. An authorized source feed is required. |
| Supporting references | wb.gov.in | https://wb.gov.in/government-departments.aspx | Working | tender page found: https://wb.gov.in/government-tender.aspx |
| Supporting references | igod.gov.in | https://igod.gov.in/sg/WB/categories | Working after this fix | fixed: site omits its intermediate certificate; page loads; no tender link on it |
| Supporting references | jaljeevanmission.gov.in | https://jaljeevanmission.gov.in | Working | page loads; no tender link on it |
| Supporting references | swachhbharatmission.ddws.gov.in | https://swachhbharatmission.ddws.gov.in | Working | page loads; no tender link on it |
| Supporting references | nrlm.gov.in | https://nrlm.gov.in | Not reachable | site certificate is invalid: Hostname mismatch, certificate is not valid for 'nrlm.gov.in'. |
| Supporting references | pmksy.gov.in | https://pmksy.gov.in | Working | page loads; no tender link on it |
| Supporting references | amrut.gov.in | https://amrut.gov.in | Not reachable | no response within 12 seconds |
| Supporting references | pmay-urban.gov.in | https://pmay-urban.gov.in | Working | tender page found: https://pmay-urban.gov.in/tenders |
| Supporting references | pmayg.nic.in | https://pmayg.nic.in | Not reachable | the domain no longer resolves |
| Supporting references | nmcg.nic.in | https://nmcg.nic.in | Working | tender page found: https://nmcg.nic.in/tenders.aspx |
| Supporting references | anandabazar.com | https://anandabazar.com | Newspaper - licensed access only | Newspaper: the directory allows licensed access only, so it is not crawled |
| Supporting references | bartamanpatrika.com | https://bartamanpatrika.com | Newspaper - licensed access only | Newspaper: the directory allows licensed access only, so it is not crawled |
| Supporting references | aajkaal.in | https://aajkaal.in | Newspaper - licensed access only | Newspaper: the directory allows licensed access only, so it is not crawled |
| Supporting references | sangbadpratidin.in | https://sangbadpratidin.in | Newspaper - licensed access only | Newspaper: the directory allows licensed access only, so it is not crawled |
| Supporting references | eisamay.com | https://eisamay.com | Newspaper - licensed access only | Newspaper: the directory allows licensed access only, so it is not crawled |
| Supporting references | uttarbangasambad.com | https://uttarbangasambad.com | Newspaper - licensed access only | Newspaper: the directory allows licensed access only, so it is not crawled |
| Supporting references | telegraphindia.com | https://telegraphindia.com | Newspaper - licensed access only | Newspaper: the directory allows licensed access only, so it is not crawled |
| Supporting references | thestatesman.com | https://thestatesman.com | Newspaper - licensed access only | Newspaper: the directory allows licensed access only, so it is not crawled |
| Supporting references | timesofindia.indiatimes.com | https://timesofindia.indiatimes.com | Newspaper - licensed access only | Newspaper: the directory allows licensed access only, so it is not crawled |
| Supporting references | business-standard.com | https://business-standard.com | Newspaper - licensed access only | Newspaper: the directory allows licensed access only, so it is not crawled |
| Supporting references | financialexpress.com | https://financialexpress.com | Newspaper - licensed access only | Newspaper: the directory allows licensed access only, so it is not crawled |
| Supporting references | mca.gov.in | https://mca.gov.in | Site refuses its robots.txt | HTTP 403 from source |
| Supporting references | gst.gov.in | https://gst.gov.in | Working | page loads; no tender link on it |
| Supporting references | udyamregistration.gov.in | https://udyamregistration.gov.in | Working | page loads; no tender link on it |
| Supporting references | wbtenders.gov.in | https://wbtenders.gov.in/nicgep/app?page=Web | Needs an authorised data feed | Public listing pages return a session-expired page to automated requests. An authorised data feed is needed. |
| Supporting references | finance.wb.gov.in | https://finance.wb.gov.in/writereaddata/291-F%28Y%29.pdf | Working after this fix | fixed: server lacks secure renegotiation; answers with application/pdf; needs a dedicated connector |
| Supporting references | finance.wb.gov.in | https://finance.wb.gov.in/writereaddata/772-F%28Y%29.pdf | Working after this fix | fixed: server lacks secure renegotiation; answers with application/pdf; needs a dedicated connector |
| Supporting references | data.gov.in | https://data.gov.in | Site forbids automated reading | Source robots.txt excludes this path |
