const el = id => document.getElementById(id);
let currentTab = 'browse';
let account = null;
let savedIds = new Set();
let savedContractorIds = new Set();
let formMode = 'login';
let loadVersion = 0;
let toastTimer;
const formatter = new Intl.NumberFormat('en-IN', {style:'currency', currency:'INR', maximumFractionDigits:2});
const dateFormat = new Intl.DateTimeFormat('en-IN', {day:'numeric',month:'short',year:'numeric',timeZone:'UTC'});
const dateText = date => dateFormat.format(new Date(date + 'T00:00:00Z'));
const activePage = {'/workspace':'workspace','/awards':'awards','/assistant':'assistant','/admin':'admin','/contractors':'contractors','/analytics':'analytics','/compare':'compare'}[window.location.pathname];
const contractorId = window.location.pathname.match(/^\/contractors\/([^/]+)$/)?.[1];
if (contractorId) document.body.classList.add('inner-page');
if (activePage) {
  document.body.classList.add('inner-page');
  document.title = {workspace:'My workspace', awards:'Previous winners', assistant:'Ask TenderGuru', admin:'Source management', contractors:'Contractors', analytics:'Analytics', compare:'Compare tenders'}[activePage] + ' · TenderGuru';
}
const detailId = window.location.pathname.match(/^\/tenders\/([^/]+)$/)?.[1];
if (detailId) document.body.classList.add('inner-page');

async function api(path, options) {
  const response = await fetch('/api' + path, options);
  const isJSON = response.headers.get('content-type')?.includes('application/json');
  const body = isJSON ? await response.json() : null;
  if (!response.ok || !isJSON) {
    const detail = body?.detail;
    if (typeof detail === 'string') throw new Error(detail);
    if (response.status === 403) throw new Error('Access denied. Check your sign-in or site address.');
    if (Array.isArray(detail)) throw new Error('Check the submitted fields and try again.');
    throw new Error('The server could not complete the request. Please try again.');
  }
  return body;
}
function node(tag, text, className) {
  const element = document.createElement(tag);
  if (text) element.textContent = text;
  if (className) element.className = className;
  return element;
}
function link(text, href, className) {
  const element = node('a', text, className);
  element.href = href;
  return element;
}
function button(text, action) {
  const element = node('button', text);
  element.type = 'button';
  element.addEventListener('click', action);
  return element;
}
function announce(text) {
  el('toast').textContent = text;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el('toast').textContent = ''; }, 4250);
}
function money(tender) {
  const budget = tender.budget;
  return budget.amount ? budget.label + ' · ' + formatter.format(budget.amount) : budget.label;
}
// Mirrors services/api/sharing.py (quick format). Unavailable fields are omitted.
function departmentText(tender) {
  const basis = tender.department_basis;
  if (!basis || basis.method === 'operator') return tender.department;
  if (String(basis.method).startsWith('ai-read')) return tender.department + ' (read from the official document, page ' + basis.page + ')';
  return tender.department + ' (inferred from \u201c' + basis.matched + '\u201d' + (basis.confidence === 'medium' ? ', medium confidence' : '') + ')';
}
function workTypeText(tender) {
  const basis = tender.category_basis;
  const names = tender.work_types.join(', ');
  if (!basis || basis.method === 'operator') return names;
  const first = basis.items[0];
  if (String(basis.method).startsWith('ai-read')) return names + ' (read from the official document, page ' + first.page + ')';
  return names + ' (inferred from \u201c' + first.matched + '\u201d' + (first.confidence === 'medium' ? ', medium confidence' : '') + ')';
}
function shareMessage(tender, url) {
  const budget = tender.budget;
  const amount = budget.amount ? formatter.format(budget.amount).replace(/\.00$/, '') +
    (budget.label === 'Estimated Budget' ? ' (Estimated from EMD; actual value may differ)' : ' (Official)') : '';
  const rows = [['Tender', tender.title], ['Department', tender.department === 'Unclassified' ? '' : departmentText(tender)], ['District', tender.district],
    ['Reference', tender.reference], ['Budget', amount], ['Closing Date', dateText(tender.closes)]];
  return ['TENDERGURU | TENDER OPPORTUNITY', ...rows.filter(([, value]) => value).map(([name, value]) => name + ': ' + value),
    'View Complete Tender:', url, 'Shared via TenderGuru'].join('\n');
}
// ---- visual language: icons, work-type artwork, dates, money, readable titles ----
const SVGNS = 'http://www.w3.org/2000/svg';
const ICONS = {
  road: 'M8 3 4 21M16 3l4 18M12 4v3M12 10v3M12 16v4',
  bridge: 'M2 18h20M4 18v-5M20 18v-5M2 13c3-6 17-6 20 0M8 18v-6M12 18v-7M16 18v-6',
  building: 'M4 21V8l8-5 8 5v13M2 21h20M9 21v-5h6v5M8 11h.01M12 11h.01M16 11h.01',
  water: 'M12 3s-6 7-6 11a6 6 0 0 0 12 0c0-4-6-11-6-11zM9.5 14.5A2.5 2.5 0 0 0 12 17',
  power: 'M13 2 4 14h7l-1 8 9-12h-7z',
  health: 'M9 3h6v6h6v6h-6v6H9v-6H3V9h6z',
  tech: 'M3 4h18v12H3zM8 20h8M12 16v4',
  services: 'M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM22 21v-2a4 4 0 0 0-3-3.9M16 3.1a4 4 0 0 1 0 7.8',
  transport: 'M1 5h13v11H1zM14 9h4l4 4v3h-8M5.5 20a2 2 0 1 0 0-4 2 2 0 0 0 0 4zM17.5 20a2 2 0 1 0 0-4 2 2 0 0 0 0 4z',
  farm: 'M12 21V11M12 11C12 7 9 4 5 4c0 4 3 7 7 7zM12 14c0-3.5 3-6 7-6 0 3.5-3 6-7 6z',
  supplies: 'M3 7.5 12 3l9 4.5v9L12 21l-9-4.5zM3 7.5l9 4.5 9-4.5M12 12v9',
  repair: 'M15 3.5a5 5 0 0 0-5.3 6.6L3.5 16.3a1.8 1.8 0 0 0 0 2.5l1.7 1.7a1.8 1.8 0 0 0 2.5 0l6.2-6.2A5 5 0 0 0 20.5 9l-3 3-3-.5-.5-3 3-3a5 5 0 0 0-2-2z',
  education: 'M22 9 12 4 2 9l10 5 10-5zM6 11v5c0 1.7 2.7 3 6 3s6-1.3 6-3v-5M22 9v6',
  welfare: 'M12 20s-8-4.6-8-10.2A4.6 4.6 0 0 1 12 7a4.6 4.6 0 0 1 8 2.8C20 15.4 12 20 12 20z',
  gov: 'M3 21h18M5 21v-9M9.5 21v-9M14.5 21v-9M19 21v-9M2 10 12 3l10 7z',
  amend: 'M4 20h4L19 9l-4-4L4 16zM13.5 6.5l4 4',
  cancel: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM8.5 8.5l7 7M15.5 8.5l-7 7',
  award: 'M12 15a6 6 0 1 0 0-12 6 6 0 0 0 0 12zM8.5 13.5 7 22l5-3 5 3-1.5-8.5',
  other: 'M6 2h8l5 5v15H6zM14 2v5h5M9 12h7M9 16h5',
  whatsapp: 'M20.5 11.6a8.5 8.5 0 0 1-12.6 7.5L3.5 20.5l1.4-4.2a8.5 8.5 0 1 1 15.6-4.7zM9 8.4c-.4 2.9 3.6 6.9 6.6 6.6l1.2-1.5-2.1-1-.9.9c-1-.4-2.3-1.7-2.7-2.7l.9-.9-1-2.1z',
  bookmark: 'M6 3h12v18l-6-4.5L6 21z',
  compare: 'M4 7h13M14 4l3 3-3 3M20 17H7M10 14l-3 3 3 3',
  pdf: 'M6 2h8l5 5v15H6zM14 2v5h5M12 11v6M9 14.5l3 3 3-3',
  more: 'M5 12h.01M12 12h.01M19 12h.01',
  share: 'M4 13v6a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-6M16 7l-4-4-4 4M12 3v12',
  link: 'M10 14a4.5 4.5 0 0 0 6.4 0l3.2-3.2a4.5 4.5 0 0 0-6.4-6.4l-1 1M14 10a4.5 4.5 0 0 0-6.4 0l-3.2 3.2a4.5 4.5 0 0 0 6.4 6.4l1-1',
  copy: 'M9 9h11v11H9zM5 15H4V4h11v1',
  moon: 'M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z',
  sun: 'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4',
  menu: 'M4 6h16M4 12h16M4 18h16',
  close: 'M6 6l12 12M18 6 6 18',
  search: 'M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM20 20l-4-4',
  chat: 'M21 11.5a8.5 8.5 0 0 1-12.3 7.6L3 21l1.9-5.4A8.5 8.5 0 1 1 21 11.5zM8 11.5h.01M12 11.5h.01M16 11.5h.01',
  back: 'M15 18l-6-6 6-6',
  calendar: 'M4 5h16v16H4zM4 10h16M9 3v4M15 3v4',
  briefcase: 'M3 7h18v13H3zM8 7V4h8v3M3 13h18',
  ask: 'M12 21a9 9 0 1 0-9-9c0 1.6.4 3.1 1.1 4.4L3 21l4.6-1.1A9 9 0 0 0 12 21zM9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .8-1 1.5v.2M12 16.5h.01',
  external: 'M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5'
};
function icon(name, className = 'ic') {
  const svg = document.createElementNS(SVGNS, 'svg');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('aria-hidden', 'true');
  svg.setAttribute('focusable', 'false');
  svg.setAttribute('class', className);
  const path = document.createElementNS(SVGNS, 'path');
  path.setAttribute('d', ICONS[name] || ICONS.other);
  svg.append(path);
  return svg;
}
function iconButton(name, text, className = 'act') {
  const element = node('button', null, className);
  element.type = 'button';
  element.append(icon(name));
  if (text) element.append(node('span', text));
  return element;
}
function iconLink(name, text, href, className = 'button act') {
  const element = link('', href, className);
  element.append(icon(name), node('span', text));
  return element;
}
const CATEGORY_FAMILY = {};
for (const [family, slugs] of Object.entries({
  road: ['road-construction'], bridge: ['bridge-construction'], building: ['building-construction', 'civil-construction'],
  water: ['drainage', 'sewerage', 'pipeline-works', 'water-supply', 'irrigation'], power: ['solar-energy', 'renewable-energy', 'electrical-works', 'mechanical-works'],
  health: ['medical-equipment', 'pharmaceuticals', 'hospital-services', 'laboratory-equipment'], tech: ['cctv', 'networking', 'computer-hardware', 'it-and-software'],
  services: ['security-services', 'housekeeping', 'manpower-supply', 'facility-management', 'consultancy', 'engineering-services'],
  transport: ['vehicle-hiring', 'transportation'], farm: ['agricultural-equipment', 'food-supply'],
  supplies: ['printing', 'stationery', 'furniture', 'goods-supply', 'industrial-equipment'], repair: ['repair-and-maintenance']})) {
  for (const slug of slugs) CATEGORY_FAMILY[slug] = family;
}
const FAMILY_LABEL = {road: 'Roads', bridge: 'Bridges', building: 'Buildings', water: 'Water', power: 'Power', health: 'Health', tech: 'Tech',
  services: 'Services', transport: 'Transport', farm: 'Agri & food', supplies: 'Supplies', repair: 'Repairs'};
const DEPARTMENT_FAMILY = [[/public works/i, 'building'], [/public health engineering|irrigation|water resources/i, 'water'], [/^power$|renewable/i, 'power'],
  [/health/i, 'health'], [/information technology|science and technology/i, 'tech'], [/^transport$/i, 'transport'],
  [/agricultur|animal|fisheries|food|forests|horticulture/i, 'farm'], [/education|library/i, 'education'],
  [/women|backward|minority|tribal|labour|self help|youth/i, 'welfare'], [/./, 'gov']];
const DEPARTMENT_SHORT = {'Public Works': 'PWD', 'Public Health Engineering': 'PHE', 'Panchayats and Rural Development': 'Panchayat',
  'Urban Development and Municipal Affairs': 'Urban dev.', 'Health and Family Welfare': 'Health', 'Irrigation and Waterways': 'Irrigation',
  'Women and Child Development and Social Welfare': 'Women & child', 'School Education': 'Schools', 'Higher Education': 'Higher edu.',
  'Non-Conventional and Renewable Energy Sources': 'Renewables', 'Information Technology and Electronics': 'IT', 'Disaster Management and Civil Defence': 'Disaster',
  'Land and Land Reforms and Refugee Relief and Rehabilitation': 'Land', 'Technical Education, Training and Skill Development': 'Skills',
  'Water Resources Investigation and Development': 'Water res.', 'Food Processing Industries and Horticulture': 'Horticulture'};
const NOTICE = {'Tender notice': {label: 'Tender', tone: ''}, 'Corrigendum': {label: 'Corrigendum', tone: 'warn', family: 'amend'},
  'Cancellation notice': {label: 'Cancelled', tone: 'danger', family: 'cancel'}, 'Award notice': {label: 'Award', tone: 'violet', family: 'award'}};
const classified = department => department && department !== 'Unclassified';
function art(tender) {
  const notice = NOTICE[tender.notice_type];
  let family = notice?.family, label = notice?.label;
  if (!family) {
    family = CATEGORY_FAMILY[(tender.categories || [])[0]];
    label = FAMILY_LABEL[family];
  }
  if (!family && classified(tender.department)) {
    family = DEPARTMENT_FAMILY.find(([pattern]) => pattern.test(tender.department))[1];
    label = DEPARTMENT_SHORT[tender.department] || tender.department.split(/,| and /)[0];
  }
  const tile = node('div', null, 'art');
  tile.dataset.family = family || 'other';
  tile.setAttribute('aria-hidden', 'true');
  tile.append(icon(family || 'other'), node('span', label || 'Tender'));
  return tile;
}
const isoToday = () => { const now = new Date(); return new Date(now.getTime() - now.getTimezoneOffset() * 6e4).toISOString().slice(0, 10); };
const dayGap = (from, to) => Math.round((Date.parse(to + 'T00:00:00Z') - Date.parse(from + 'T00:00:00Z')) / 864e5);
const plural = (n, word) => n + ' ' + word + (n === 1 ? '' : 's');
function timing(tender) {
  const today = isoToday(), left = dayGap(today, tender.closes);
  if (tender.status === 'Upcoming') {
    const until = dayGap(today, tender.opens);
    return {k: 'Opens in', v: until <= 0 ? 'Today' : plural(until, 'day'), tone: 'info', p: 0};
  }
  if (left < 0) return {k: 'Status', v: 'Closed', tone: '', closed: true};
  const total = Math.max(1, dayGap(tender.opens, tender.closes));
  const p = Math.round(Math.min(total, Math.max(0, dayGap(tender.opens, today))) / total * 100);
  if (left === 0) return {k: 'Closes', v: 'Today', tone: 'danger', p: 100};
  return {k: 'Closes in', v: plural(left, 'day'), tone: left <= 3 ? 'danger' : left <= 7 ? 'warn' : 'ok', p};
}
function shortInr(value) {
  const n = Number(value), trim = x => x.toFixed(2).replace(/\.?0+$/, '');
  if (n >= 1e7) return '₹' + trim(n / 1e7) + ' Cr';
  if (n >= 1e5) return '₹' + trim(n / 1e5) + ' L';
  return '₹' + Math.round(n).toLocaleString('en-IN');
}
function valueInfo(tender) {
  const budget = tender.budget;
  if (!budget.amount) return {k: 'Value', v: 'Not stated', none: true, title: 'The listing does not state a value. Check the official PDF.'};
  return {k: 'Tender value', v: shortInr(budget.amount), sub: budget.label === 'Estimated Budget' ? 'Estimated from EMD' : 'Official',
    title: budget.emd_percentage ? 'Estimated from EMD at ' + budget.emd_percentage + '%. Actual value may differ.' : ''};
}
// Many district listings are typed in capitals. Show them in title case, keeping acronyms such as PWD or WBSEDCL.
const KEEP_UPPER = new Set(('PWD PHE PHED NHAI KMDA KMC HMC BMC CMOH ICDS PMAY PMGSY MGNREGS MGNREGA BDO SDO SDM ADM DM NIT NIQ NIB EOI RFP RFQ BOQ EMD GST ' +
  'CCTV LED RCC PCC HDPE UPVC PVC SITC AMC CAMC ICT UPS ICU OPD IPD PHC CHC BPHC SHG SC ST OBC HT LT BT CC MS GI DI ISI ISO LPG CNG AC DG IT NH SH ' +
  'MDR ODR WB ZP GP PS II III IV VI VII VIII IX XI XII WBSEDCL WBSETCL WBIDC HIDCO WBHIDCO NABARD AIIMS KMWSA MGNREGA MGNREGS WBSRDA ' +
  'WBSIDCL NIRDPR WBPHED SAIL BHEL ONGC COVID FSSAI VBGRAMG SASCI').split(' '));
// Words that district sites often shout inside otherwise normal titles. Unknown capitals are left alone, so acronyms survive.
const SHOUTED = new Set(('NOTICE NOTICES INVITING INVITED INVITES TENDER TENDERS QUOTATION QUOTATIONS OFFICE DISTRICT MAGISTRATE BLOCK DEVELOPMENT ' +
  'CORRIGENDUM CORRIGENDA SUPPLY WORKS CONSTRUCTION REPAIR REPAIRS HIRING VEHICLE VEHICLES ZILLA PARISHAD PANCHAYAT SAMITY SAMITI ' +
  'MUNICIPALITY CORPORATION HOSPITAL COLLEGE SCHOOL MEDICAL HEALTH BUILDING AGRICULTURE ADMINISTRATION ASSISTANT DIRECTOR EXECUTIVE ' +
  'ENGINEER OFFICER PUBLISH PUBLISHED AGAINST AUCTION EXPRESSION INTEREST SEALED CHARGES MONTHLY BASIS JUDGE CONSERVATION DIVISION ' +
  'CIRCLE QUALIFICATION GOVERNMENT DEPARTMENT').split(' '));
const districtWords = () => new Set([...(el('district')?.options || [])].map(option => option.value.toUpperCase()).filter(Boolean));
const SMALL_WORDS = new Set('a an and as at by for from in into is of on or per the to via with cum under upto'.split(' '));
// Some sources were decoded with the wrong character set, turning a dash into "â" plus control characters.
const tidy = text => String(text || '').replace(/â[\u0080-\u009f]{0,2}/g, '–').replace(/[\u0080-\u009f]/g, '');
function niceTitle(text) {
  const raw = tidy(text), letters = raw.replace(/[^A-Za-z]/g, '');
  if (letters.length < 12 || letters.replace(/[^A-Z]/g, '').length / letters.length < 0.6) {
    // Mostly normal case: soften only long shouted words such as NOTICE INVITING, never acronyms or codes.
    const places = districtWords();
    return raw.replace(/\b[A-Z]{5,}\b/g, (word, at, whole) => (SHOUTED.has(word) || places.has(word)) &&
      whole[at - 1] !== '/' && whole[at + word.length] !== '/' ? word[0] + word.slice(1).toLowerCase() : word);
  }
  let first = true;
  return raw.replace(/[A-Za-z][A-Za-z']*/g, (word, at, whole) => {
    const opening = first;
    first = false;
    const code = whole[at - 1] === '/' || whole[at + word.length] === '/';  // reference codes such as 05/BDO/KTR
    if (/[a-z]/.test(word) || code || KEEP_UPPER.has(word) || (word.length >= 4 && !/[AEIOU]/.test(word))) return word;
    const lower = word.toLowerCase();
    if (!opening && SMALL_WORDS.has(lower)) return lower;
    if (word.length <= 2 && !SMALL_WORDS.has(lower) && word !== 'NO' && word !== 'RE') return word;
    return lower[0].toUpperCase() + lower.slice(1);
  });
}
// Some listings repeat the title inside the reference; show only the reference part.
function cleanRef(tender) {
  let ref = tidy(tender.reference);
  const start = tidy(tender.title).toLowerCase().slice(0, 25);
  const at = start ? ref.toLowerCase().indexOf(start) : -1;
  if (at > 8) ref = ref.slice(0, at);
  return ref.replace(/[\s\-–—,:;.]+$/u, '').trim() || tidy(tender.reference);
}
function closeMenus() {
  for (const menu of document.querySelectorAll('.menu:not([hidden])')) {
    menu.hidden = true;
    menu.previousElementSibling?.setAttribute('aria-expanded', 'false');
  }
}
function moreMenu(items) {
  const wrap = node('div', null, 'more-wrap');
  const toggle = iconButton('more', '', '');
  toggle.setAttribute('aria-label', 'More actions');
  toggle.setAttribute('aria-expanded', 'false');
  const menu = node('div', null, 'menu');
  menu.hidden = true;
  menu.append(...items);
  toggle.addEventListener('click', event => {
    event.stopPropagation();
    const opening = menu.hidden;
    closeMenus();
    menu.hidden = !opening;
    toggle.setAttribute('aria-expanded', String(opening));
    if (opening) menu.querySelector('button, a')?.focus();
  });
  menu.addEventListener('click', () => closeMenus());
  wrap.append(toggle, menu);
  return wrap;
}
document.addEventListener('click', event => { if (!event.composedPath().some(item => item.classList?.contains('more-wrap'))) closeMenus(); });
function tenderActions(tender) {
  const url = window.location.origin + '/tenders/' + tender.id;
  const summary = shareMessage(tender, url);
  const copy = async (text, done) => {
    try { await navigator.clipboard.writeText(text); announce(done); }
    catch { announce('Copy was blocked. Open the tender and copy the URL from your address bar.'); }
  };
  const save = iconButton('bookmark', '');
  const paintSave = () => {
    const saved = savedIds.has(tender.id);
    save.setAttribute('aria-pressed', String(saved));
    save.replaceChildren(icon('bookmark'), node('span', saved ? 'Saved' : 'Save'));
  };
  paintSave();
  save.addEventListener('click', async () => {
    if (!account) { el('auth').showModal(); return; }
    save.disabled = true;
    try {
      const result = await api('/saved/' + tender.id, {method: savedIds.has(tender.id) ? 'DELETE' : 'PUT'});
      if (result.saved) savedIds.add(tender.id);
      else savedIds.delete(tender.id);
      paintSave();
      if (currentTab !== 'browse') await load();
      announce(result.saved ? 'Tender saved.' : 'Tender removed.');
    } catch(error) { announce(error.message); }
    finally { save.disabled = false; }
  });
  const compare = iconButton('compare', 'Compare');
  compare.setAttribute('aria-label', 'Compare: ' + tender.title);
  compare.setAttribute('aria-pressed', String(compareIds().includes(tender.id)));
  compare.addEventListener('click', () => {
    const list = compareIds();
    if (list.includes(tender.id)) setCompare(list.filter(id => id !== tender.id));
    else if (list.length >= 4) { announce('You can compare up to 4 tenders. Remove one first.'); return; }
    else setCompare([...list, tender.id]);
    compare.setAttribute('aria-pressed', String(compareIds().includes(tender.id)));
  });
  const portalOnly = tender.document_access === 'portal_only';
  const pdf = iconLink('pdf', portalOnly ? 'Portal' : 'PDF', tender.document);
  pdf.setAttribute('aria-label', portalOnly ? 'Open official portal' : 'Official PDF');
  const whatsapp = link('', 'https://wa.me/?text=' + encodeURIComponent(summary), 'wa');
  whatsapp.append(icon('whatsapp'));
  whatsapp.setAttribute('aria-label', 'Share on WhatsApp: ' + tender.title);
  for (const external of [whatsapp, pdf]) {
    external.target = '_blank';
    external.rel = 'noopener noreferrer';
  }
  const share = iconButton('share', 'Share');
  share.addEventListener('click', async () => {
    if (!navigator.share) { await copy(summary, 'Sharing is not available here, so the summary was copied.'); return; }
    try { await navigator.share({title: tender.title, text: summary, url}); }
    catch (error) { if (error.name !== 'AbortError') announce('Sharing failed. Use Copy link instead.'); }
  });
  const copyLink = iconButton('link', 'Copy link');
  copyLink.addEventListener('click', () => copy(url, 'Tender link copied.'));
  const copySummary = iconButton('copy', 'Copy summary');
  copySummary.addEventListener('click', () => copy(summary, 'Tender summary copied.'));
  return {save, compare, pdf, whatsapp, share, copyLink, copySummary};
}
const levelText = {high: 'High', moderate: 'Moderate', low: 'Low'};
const statusText = {meets: 'Meets', does_not_meet: 'Does not meet', not_confirmed: 'Not confirmed', unknown: 'Add your details', manual_check: 'Check manually'};
function cited(text, evidence) {
  const item = node('li');
  item.append(node('span', text));
  if (evidence) {
    const quote = node('blockquote', '“' + evidence.quote + '”', 'meta');
    quote.append(node('span', ' — page ' + evidence.page));
    item.append(quote);
  }
  return item;
}
function aiSection(title, items) {
  const box = node('div');
  box.append(node('h4', title));
  const list = node('ul');
  list.append(...(items.length ? items : [cited('Not found in the document.')]));
  box.append(list);
  return box;
}
function renderAnalysis(result) {
  const parts = [node('p', 'Extracted by ' + result.model + ' from ' + result.pages_analysed + ' of ' + result.pages_total + ' pages' + (result.cached ? ' (saved result)' : '') + '. ' + result.disclaimer, 'meta')];
  parts.push(aiSection('Key facts', result.facts.map(f => cited(f.key.replaceAll('_', ' ') + ': ' + f.value, f.evidence))));
  parts.push(aiSection('Payment terms', result.payment_terms.map(p => cited(p.kind.replaceAll('_', ' ') + ': ' + p.description, p.evidence))));
  parts.push(aiSection('Eligibility requirements', result.eligibility.map(e => cited((e.mandatory ? 'Mandatory · ' : 'Optional · ') + e.requirement, e.evidence))));
  parts.push(aiSection('Risks found in the document', result.risks.map(r => cited(levelText[r.level] + ' · ' + r.explanation, r.evidence))));
  if (result.not_found.length) parts.push(node('p', 'Not found in the document: ' + result.not_found.map(k => k.replaceAll('_', ' ')).join(', ') + '.', 'meta'));
  if (result.rejected_claims.length) parts.push(node('p', result.rejected_claims.length + ' AI statement(s) were discarded because their quoted evidence was not on the cited page.', 'meta'));
  return parts;
}
function renderEligibility(result) {
  const parts = [node('p', result.summary, 'badge'), node('p', result.disclaimer, 'meta')];
  if (result.match_percent !== null) parts.push(node('p', 'Match on assessable requirements: ' + result.match_percent + '%'));
  parts.push(aiSection('Requirement check', result.requirements.map(r => cited(statusText[r.status] + ' · ' + r.requirement + ' — ' + r.detail, r.evidence))));
  return parts;
}
const inr = value => value === null || value === undefined ? 'not printed' : '₹' + Number(value).toLocaleString('en-IN', {maximumFractionDigits: 2});
function renderBoq(result) {
  const s = result.summary;
  const parts = [node('p', result.disclaimer, 'meta')];
  if (!s.item_count) return [...parts, node('p', 'No schedule of items could be verified in this document.')];
  parts.push(node('p', s.item_count + ' items verified · ' + s.priced_items + ' with a price · ' + s.unpriced_items + ' without. Calculated total: ' + inr(s.computed_total) +
    (s.stated_total ? ' · Total as printed on rows: ' + inr(s.stated_total) : '') + (s.flagged_items ? ' · ' + s.flagged_items + ' row(s) where the printed amount differs from quantity × rate' : ''), 'badge'),
    node('p', s.note, 'meta'));
  parts.push(aiSection('Items', result.items.map(i => cited((i.item_no ? i.item_no + '. ' : '') + i.description + ' — ' + (i.quantity ?? '?') + ' ' + i.unit + ' × ' + inr(i.rate) +
    ' = ' + inr(i.computed_amount ?? i.stated_amount) + (i.flags.length ? ' · Check: ' + i.flags.join('; ') : ''), i.evidence))));
  return parts;
}
const changeText = {closing_date: 'Closing date', opening_date: 'Opening date', emd: 'EMD', estimated_cost: 'Estimated cost', eligibility: 'Eligibility', scope: 'Scope',
                    document: 'Document', venue: 'Venue', cancellation: 'Cancellation', other: 'Other'};
function renderCorrigendum(result) {
  const parts = [node('p', result.disclaimer, 'meta')];
  if (!result.changes.length) return [...parts, node('p', 'No change could be verified in this corrigendum. Open the official PDF.')];
  parts.push(aiSection('Changes announced', result.changes.map(c => cited(changeText[c.kind] + ' · ' + c.description +
    (c.was || c.now ? ' (' + (c.was || 'earlier value not stated') + ' → ' + (c.now || 'new value not stated') + ')' : ''), c.evidence))));
  return parts;
}
function corrigendaPanel(tender) {
  const panel = node('div');
  if (tender.notice_type === 'Corrigendum') return panel;
  api('/tenders/' + encodeURIComponent(tender.id) + '/corrigenda').then(found => {
    if (!found.length) return;
    const list = node('ul');
    for (const c of found) { const item = node('li'); item.append(link(c.title + ' (' + dateText(c.opens) + ')', '/tenders/' + c.id)); list.append(item); }
    panel.append(node('h3', 'Corrigenda for this tender'), list,
      node('p', 'Matched by district and reference or title. Open one to have its changes read from the official PDF.', 'meta'));
  }).catch(() => {});
  return panel;
}
function aiPanel(tender) {
  const panel = node('section', null, 'ai-panel');
  const out = node('div');
  out.setAttribute('aria-live', 'polite');
  const run = async (task, label) => {
    if (!account) { el('auth').showModal(); return; }
    out.replaceChildren(node('p', label));
    try { out.replaceChildren(...await task()); } catch (error) { out.replaceChildren(node('p', error.message)); }
  };
  const base = '/tenders/' + encodeURIComponent(tender.id);
  const post = {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'};
  panel.append(node('h3', 'AI document review'),
    node('p', 'Optional. Reads the official PDF and quotes the page for every statement. Always confirm against the source.', 'meta'));
  const actions = node('div', null, 'actions');
  if (tender.notice_type === 'Corrigendum') {
    actions.append(button('Read this corrigendum', () => run(async () => renderCorrigendum(await api(base + '/corrigendum-reading', post)), 'Reading the corrigendum…')));
  } else {
    actions.append(
      button('Analyse document', () => run(async () => renderAnalysis(await api(base + '/ai-analysis', post)), 'Reading the official document…')),
      button('Analyse BOQ', () => run(async () => renderBoq(await api(base + '/boq', post)), 'Reading the schedule of items…')),
      button('Can I bid?', () => run(async () => renderEligibility(await api(base + '/eligibility')), 'Checking against your company details…')),
      link('Edit my company details', '/workspace#credentials'));
  }
  panel.append(actions, out);
  api('/ai/status').then(status => { if (!status.available) { actions.hidden = true; panel.append(node('p', 'AI review is not switched on for this site.', 'meta')); } }).catch(() => {});
  api(base + '/risks').then(result => {
    if (!result.flags.length) return;
    out.before(aiSection('Risk flags', result.flags.map(f => cited(levelText[f.level] + ' · ' + f.explanation, f.evidence))));
  }).catch(() => {});
  return panel;
}
function statusPill(tender, when) {
  let text = tender.status, tone = 'neutral';
  if (tender.status === 'Open') {
    tone = when.tone === 'danger' ? 'danger' : 'ok';
    if (when.v === 'Today') text = 'Closes today';
    else if (when.tone === 'danger') text = 'Closing soon';
  } else if (tender.status === 'Upcoming') tone = '';
  else if (NOTICE[tender.status]) { tone = NOTICE[tender.status].tone; text = tender.status === 'Cancellation notice' ? 'Cancelled' : tender.status; }
  return node('span', text, ('pill status ' + tone).trim());
}
function stat(info, extra = '') {
  const box = node('div', null, ('stat ' + extra + (info.tone ? ' tone-' + info.tone : '')).trim());
  const value = node('dd', info.v, info.none ? 'none' : '');
  if (info.sub) value.append(node('small', info.sub));
  if (info.title) box.title = info.title;
  box.append(node('dt', info.k), value);
  return box;
}
function windowBar(when) {
  if (when.closed || when.p === undefined) return null;
  const bar = node('div', null, 'window' + (when.tone ? ' tone-' + when.tone : ''));
  bar.setAttribute('aria-hidden', 'true');
  const fill = node('span');
  fill.style.setProperty('--p', when.p + '%');
  bar.append(fill);
  return bar;
}
function departmentLine(tender) {
  if (!classified(tender.department)) return null;
  const line = node('p', tender.department, 'tc-dept');
  const basis = tender.department_basis;
  if (basis && basis.method !== 'operator') {
    line.append(' ', node('small', String(basis.method).startsWith('ai-read') ? '· read from PDF' : '· inferred'));
    line.title = departmentText(tender);
  }
  return line;
}
function tags(tender) {
  const row = node('div', null, 'tc-tags');
  for (const type of (tender.work_types || []).slice(0, 3)) row.append(node('span', type, 'tag'));
  return row.childElementCount ? row : null;
}
function tenderCard(tender) {
  const when = timing(tender);
  const article = node('article', null, 'card tender-card');
  const head = node('div', null, 'tc-head');
  const meta = node('div', null, 'tc-meta');
  meta.append(statusPill(tender, when), node('span', tender.district, 'where'));
  const title = node('h3', null, 'tc-title');
  const open = link(niceTitle(tender.title), '/tenders/' + tender.id);
  open.title = tender.title;
  title.append(open);
  head.append(meta, ...[departmentLine(tender)].filter(Boolean), title);
  const top = node('div', null, 'tc-top');
  top.append(art(tender), head);
  const actions = tenderActions(tender);
  const stats = node('dl', null, 'tc-stats');
  const value = valueInfo(tender), closes = {k: 'Closes', v: dateText(tender.closes)};
  const third = when.closed ? {k: 'Published', v: dateText(tender.opens)} : when;
  // Most district listings print no value; then the deadline leads and the value points to the PDF.
  if (value.none) stats.append(stat(closes, 'lead'), stat(third), stat({k: 'Value', v: 'In PDF', none: true, title: value.title}));
  else stats.append(stat(value, 'lead'), stat(closes), stat(third));
  const row = node('div', null, 'tc-actions');
  row.append(actions.save, actions.compare, actions.pdf, moreMenu([actions.share, actions.copyLink, actions.copySummary]));
  const ref = node('p', 'Ref ' + cleanRef(tender), 'tc-ref');
  ref.title = tender.reference;
  article.append(actions.whatsapp, top, ...[tags(tender)].filter(Boolean), ref, stats, ...[windowBar(when)].filter(Boolean), row);
  return article;
}
function section(heading, ...children) {
  const part = node('section', null, 'detail-section');
  part.append(node('h3', heading), ...children);
  return part;
}
function tenderDetail(tender) {
  const when = timing(tender);
  const article = node('article', null, 'card tender-card tender-detail');
  const head = node('div', null, 'tc-head');
  const meta = node('div', null, 'tc-meta');
  meta.append(statusPill(tender, when), node('span', tender.district + ' district', 'where'));
  const title = node('h2', niceTitle(tender.title));
  head.append(meta, ...[departmentLine(tender)].filter(Boolean));
  const top = node('div', null, 'tc-top');
  top.append(art(tender), head);
  const stats = node('dl', null, 'detail-stats');
  const value = valueInfo(tender);
  const closes = stat({k: 'Closes', v: dateText(tender.closes), sub: when.closed ? 'Closed' : when.k + ' ' + when.v.toLowerCase(), tone: when.tone}, 'lead');
  if (value.none) stats.append(closes, stat({k: 'Published', v: dateText(tender.opens)}), stat({k: 'District', v: tender.district}), stat(value));
  else stats.append(stat(value, 'lead'), closes, stat({k: 'Published', v: dateText(tender.opens)}), stat({k: 'District', v: tender.district}));
  const actions = tenderActions(tender);
  const whatsapp = actions.whatsapp;
  whatsapp.className = 'button act';
  whatsapp.append(node('span', 'WhatsApp'));
  const toolbar = node('div', null, 'detail-actions');
  toolbar.append(actions.save, actions.compare, whatsapp, actions.pdf, actions.share, actions.copyLink, actions.copySummary);
  actions.pdf.lastChild.textContent = tender.document_access === 'portal_only' ? 'Open official portal' : 'Official PDF';
  const next = node('div', null, 'detail-actions');
  const workspace = iconButton('briefcase', 'Open bid workspace', 'act main');
  workspace.addEventListener('click', () => window.location.assign('/workspace?tender=' + encodeURIComponent(tender.id)));
  next.append(workspace, iconLink('calendar', 'Add deadline to calendar', '/api/calendar/' + tender.id), iconLink('ask', 'Ask about this notice', '/assistant?tender=' + tender.id));
  const facts = node('dl', null, 'facts');
  const fact = (name, value) => { const row = node('div'); row.append(node('dt', name), node('dd', value)); facts.append(row); };
  fact('Reference', tender.reference);
  if (tender.scope_basis === 'west_bengal_purchasing_authority') fact('West Bengal evidence', 'The purchasing authority is in West Bengal. The execution district has not been verified.');
  if (tender.portal_tender_id) fact('Portal tender ID', tender.portal_tender_id);
  if (tender.document_access === 'portal_only') fact('Documents', 'Open the official portal and search by tender ID. Downloads may require verification; no PDF is stored yet.');
  fact('Department', classified(tender.department) ? departmentText(tender) : 'Not identified yet');
  fact('Work type', tender.work_types?.length ? workTypeText(tender) : 'Not identified yet');
  fact('Notice type', tender.notice_type || 'Tender notice');
  fact('Value basis', tender.budget.amount ? (tender.budget.estimated ? 'Estimated from EMD' + (tender.budget.emd_percentage ? ' at ' + tender.budget.emd_percentage + '%' : '') + '. Actual value may differ.' : 'Official value from the notice.') : (tender.budget.reason || 'Not stated in the listing.'));
  if (tender.title !== niceTitle(tender.title)) fact('Title as published', tender.title);
  article.append(top, title, ...[tags(tender)].filter(Boolean), stats, ...[windowBar(when)].filter(Boolean), toolbar, next);
  if (tender.work_summary) article.append(section('Work summary', node('p', tender.work_summary.text),
    node('p', 'AI-read from the document, page ' + tender.work_summary.page + '. Check the source.', 'meta')));
  article.append(section('Notice details', facts));
  if (tender.documents?.length > 1) {
    const attachments = node('ul');
    for (const [index, url] of tender.documents.entries()) {
      const item = node('li');
      item.append(link('Official attachment ' + (index + 1), url));
      attachments.append(item);
    }
    article.append(section('Official attachments', attachments));
  }
  article.append(aiPanel(tender), corrigendaPanel(tender), changesPanel(tender), similarPanel(tender));
  if (account) article.append(teamSharePanel(tender), link('Attach a document to this tender', '/workspace?tender=' + encodeURIComponent(tender.id) + '#vault'));
  const sources = node('div', null, 'links');
  sources.append(link(tender.source_id && tender.authority ? tender.authority + ' source listing' :
    tender.district + ' District source listing', tender.source));
  for (const url of [...new Set(tender.source_links || [])]) {
    if (url !== tender.source) sources.append(link('Additional official source', url));
  }
  api('/tenders/' + encodeURIComponent(tender.id) + '/stored-documents').then(documents => {
    for (const document of documents) sources.append(link('Download saved official document', '/api/stored-documents/' + document.id));
  }).catch(() => {});
  article.append(section('Source', sources, node('p', 'Snapshot checked ' + dateText(tender.checked) + '. Confirm submission times and changes in the official notice.', 'meta')));
  return article;
}
function record(tender, detail = false) {
  return detail ? tenderDetail(tender) : tenderCard(tender);
}
function backLink() {
  const back = link('', '/', 'back');
  back.append(icon('back'), node('span', 'Back to tender search'));
  return back;
}
async function load() {
  if (activePage) {
    el('explore').hidden = true;
    el(activePage + '-page').hidden = false;
    if (activePage === 'awards') await loadAwards();
    if (activePage === 'workspace') await loadWorkspace();
    if (activePage === 'admin') await loadAdmin();
    if (activePage === 'contractors') await loadContractors();
    if (activePage === 'analytics') await loadAnalytics();
    if (activePage === 'compare') await loadCompare();
    return;
  }
  if (contractorId) {
    el('explore').hidden = true;
    el('detail').hidden = false;
    await loadContractorDetail();
    return;
  }
  const version = ++loadVersion;
  if (detailId) {
    el('explore').hidden = true;
    el('detail').hidden = false;
    try {
      const tender = await api('/tenders/' + detailId);
      document.title = tender.reference + ' · TenderGuru';
      el('detail').replaceChildren(backLink(), record(tender, true));
    } catch(error) { el('detail').replaceChildren(backLink(), node('p', error.message, 'empty')); }
    return;
  }
  el('heading').textContent = {saved:'Saved tenders', browse:'Tender notices', deadlines:'Saved tenders closing within 7 days'}[currentTab];
  const params = currentTab === 'saved' ? new URLSearchParams({saved:'true'}) : new URLSearchParams(new FormData(el('filters')));
  for (const [key, value] of [...params]) if (!value) params.delete(key);
  if (currentTab === 'browse' && params.get('status') === 'Live corrigenda') el('heading').textContent = 'Live corrigenda';
  el('count').textContent = 'Loading…';
  syncQuick();
  if (!el('results').childElementCount) el('results').replaceChildren(...Array.from({length: 4}, () => node('div', null, 'skeleton')));
  el('results').setAttribute('aria-busy', 'true');
  try {
    const rows = await api(currentTab === 'deadlines' ? '/deadlines' : '/tenders?' + params);
    if (version !== loadVersion) return;
    el('results').removeAttribute('aria-busy');
    el('count').textContent = rows.length + (rows.length === 1 ? ' notice' : ' notices');
    el('export').hidden = !rows.length || currentTab === 'deadlines';
    el('export').href = '/api/tenders.csv?' + params;
    el('results').replaceChildren(...(rows.length ? rows.map(row => record(row)) :
      [node('p', {saved:'You have no saved tenders.', deadlines:'No saved tenders close within 7 days.', browse:'No notices match these filters.'}[currentTab], 'empty')]));
  } catch(error) {
    if (version !== loadVersion) return;
    el('results').removeAttribute('aria-busy');
    el('count').textContent = '';
    el('export').hidden = true;
    el('results').replaceChildren(node('p', error.message, 'empty'));
  }
}
async function refreshAccount() {
  const session = await api('/session');
  account = session.email;
  el('admin-link').hidden = !session.admin;
  el('account').textContent = account ? 'Sign out' : 'Sign in';
  savedIds = new Set(account ? (await api('/tenders?saved=true')).map(row => row.id) : []);
  savedContractorIds = new Set(account ? (await api('/saved-contractors')).map(row => row.id) : []);
  await refreshNotify();
}
async function refreshNotify() {
  el('notify-box').hidden = !account;
  if (!account) return;
  const prefs = await api('/notifications');
  el('notify').checked = prefs.email_deadlines;
  el('notify-verify').hidden = prefs.verified;
  el('notify-note').textContent = prefs.verified ? '' : 'Confirm your email address to receive these.';
}
el('notify').onchange = async () => {
  try { await api('/notifications', {method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({email_deadlines: el('notify').checked, days: 3})}); }
  catch(error) { announce(error.message); }
};
el('notify-verify').onclick = async () => {
  try {
    const reply = await api('/account/verify-email', {method:'POST'});
    announce(reply.sent ? 'Confirmation email sent. Check your inbox.' : 'Email sending is not set up yet. Ask the site operator for a confirmation link.');
  } catch(error) { announce(error.message); }
};function selection(tab) {
  currentTab = tab;
  el('filters').hidden = tab !== 'browse';
  for (const id of ['browse', 'saved', 'deadlines']) {
    const active = id === tab;
    el(id).classList.toggle('active', active);
    el(id).setAttribute('aria-pressed', String(active));
  }
  return load();
}
el('filters').addEventListener('submit', event => { event.preventDefault(); load(); });
el('browse').onclick = () => selection('browse');
el('saved').onclick = () => account ? selection('saved') : el('auth').showModal();
el('deadlines').onclick = () => account ? selection('deadlines') : el('auth').showModal();
el('account').onclick = async () => {
  if (!account) { el('auth').showModal(); return; }
  try { await api('/session', {method:'DELETE'}); await refreshAccount(); await selection('browse'); }
  catch(error) { announce(error.message); }
};
el('dismiss').onclick = () => el('auth').close();
el('auth-toggle').onclick = () => {
  formMode = formMode === 'login' ? 'signup' : 'login';
  const title = formMode === 'login' ? 'Sign in' : 'Create an account';
  el('auth-title').textContent = title;
  el('auth-submit').textContent = title;
  el('auth-toggle').textContent = formMode === 'login' ? 'Create an account' : 'Use existing account';
  el('password').autocomplete = formMode === 'login' ? 'current-password' : 'new-password';
  el('auth-error').textContent = '';
};
el('auth-form').addEventListener('submit', async event => {
  event.preventDefault();
  el('auth-submit').disabled = true;
  el('auth-error').textContent = '';
  try {
    const credentials = Object.fromEntries(new FormData(event.target));
    await api('/session/' + formMode, {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(credentials)});
    event.target.reset();
    el('auth').close();
    await refreshAccount();
    await load();
  } catch(error) { el('auth-error').textContent = error.message; }
  finally { el('auth-submit').disabled = false; }
});
el('auth-forgot').onclick = async () => {
  const email = el('auth-form').elements.email.value.trim();
  el('auth-error').textContent = '';
  if (!email) { el('auth-error').textContent = 'Enter your email above first.'; return; }
  try {
    const reply = await api('/account/password-reset', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({email})});
    el('auth-error').textContent = reply.message;
  } catch(error) { el('auth-error').textContent = error.message; }
};
el('reset-dismiss').onclick = () => el('reset').close();
const linkParams = new URLSearchParams(location.search);
const resetToken = linkParams.get('reset');
const verifyToken = linkParams.get('verify');
if (resetToken) el('reset').showModal();
el('reset-form').addEventListener('submit', async event => {
  event.preventDefault();
  el('reset-submit').disabled = true;
  el('reset-error').textContent = '';
  try {
    const password = new FormData(event.target).get('password');
    const reply = await api('/account/password-reset/confirm', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({token: resetToken, password})});
    event.target.reset();
    el('reset').close();
    history.replaceState(null, '', location.pathname);
    announce(reply.message);
    el('auth').showModal();
  } catch(error) { el('reset-error').textContent = error.message; }
  finally { el('reset-submit').disabled = false; }
});
if (verifyToken) {
  api('/account/verify-email/confirm', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({token: verifyToken})})
    .then(() => announce('Email confirmed. Thank you.'), error => announce(error.message))
    .finally(() => history.replaceState(null, '', location.pathname));
}const theme = document.documentElement.dataset;
theme.theme = localStorage.getItem('theme') || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
const paintTheme = () => el('theme').replaceChildren(icon(theme.theme === 'dark' ? 'sun' : 'moon'));
paintTheme();
el('theme').onclick = () => { theme.theme = theme.theme === 'dark' ? 'light' : 'dark'; localStorage.setItem('theme', theme.theme); paintTheme(); };

// ---- header menu, quick filters, hero numbers, floating assistant ----
ICONS.filter = 'M3 5h18l-7 8.5V19l-4 2v-7.5z';
const navLinks = el('nav-links'), menuToggle = el('menu-toggle');
function setMenu(open) {
  navLinks.classList.toggle('open', open);
  menuToggle.setAttribute('aria-expanded', String(open));
  menuToggle.replaceChildren(icon(open ? 'close' : 'menu'));
}
setMenu(false);
menuToggle.addEventListener('click', () => setMenu(!navLinks.classList.contains('open')));
document.addEventListener('keydown', event => {
  if (event.key !== 'Escape') return;
  const menu = document.querySelector('.menu:not([hidden])');
  if (menu) { closeMenus(); menu.previousElementSibling?.focus(); }
  if (navLinks.classList.contains('open')) { setMenu(false); menuToggle.focus(); }
});
// composedPath, not target.closest: the toggle swaps its icon on click, which detaches the clicked element.
document.addEventListener('click', event => {
  if (navLinks.classList.contains('open') && !event.composedPath().includes(document.querySelector('.site-head'))) setMenu(false);
});
const herePath = contractorId ? '/contractors' : detailId ? '/' : window.location.pathname;
for (const item of navLinks.querySelectorAll('a')) if (item.getAttribute('href') === herePath) item.setAttribute('aria-current', 'page');
document.querySelector('#filters .search').prepend(icon('search'));
el('fab').prepend(icon('chat'));
el('fab').hidden = activePage === 'assistant';
const quickChips = [...document.querySelectorAll('.chip-toggle[data-field]')];
const filterFields = ['district', 'department', 'category', 'status', 'budget_min', 'budget_max', 'budget_type', 'closes_from', 'closes_to',
  'published_within', 'closing_within', 'emd_min', 'emd_max', 'zero_emd'];
function syncQuick() {
  const form = el('filters').elements;
  for (const chip of quickChips) {
    const field = form[chip.dataset.field];
    chip.setAttribute('aria-pressed', String(field.type === 'checkbox' ? field.checked : field.value === chip.dataset.value));
  }
  const active = filterFields.filter(name => { const field = form[name]; return field && (field.type === 'checkbox' ? field.checked : field.value); }).length;
  const toggle = el('filter-toggle');
  toggle.replaceChildren(icon('filter'), node('span', 'Filters'), ...(active ? [node('span', String(active), 'count')] : []));
  toggle.setAttribute('aria-label', active ? 'Filters, ' + active + ' active' : 'Filters');
}
for (const chip of quickChips) chip.addEventListener('click', () => {
  const field = el('filters').elements[chip.dataset.field];
  const on = chip.getAttribute('aria-pressed') === 'true';
  if (field.type === 'checkbox') field.checked = !on;
  else field.value = on ? (chip.dataset.field === 'status' ? 'Active tenders' : '') : chip.dataset.value;
  load();
});
el('filters').addEventListener('change', event => { if (event.target.matches('select, input[type=checkbox]')) load(); });
el('filter-toggle').addEventListener('click', () => {
  const open = el('filter-panel').classList.toggle('open');
  el('filter-toggle').setAttribute('aria-expanded', String(open));
});
syncQuick();
if (!activePage && !detailId && !contractorId) api('/analytics').then(data => {
  const totals = data.totals, list = el('hero-stats');
  list.replaceChildren(...[[totals.open, 'indexed open tenders'], [totals.closing_in_7_days, 'close this week'], [totals.districts_with_open_tenders, 'districts']]
    .map(([count, label]) => { const item = node('li'); item.append(node('strong', String(count)), label); return item; }));
  list.hidden = false;
}).catch(() => {});

const currencyText = (amount, currency) => new Intl.NumberFormat('en-IN', {
  style: 'currency', currency, currencyDisplay: 'code'
}).format(amount);
function valueText(values) {
  const parts = Object.entries(values).map(([currency, value]) =>
    currencyText(value.total, currency) + ' across ' + value.count + (value.count === 1 ? ' award' : ' awards'));
  return parts.length ? 'Published award value: ' + parts.join('; ') : 'Award value not published';
}
async function shareContractor(id) {
  try {
    const result = await api('/contractors/' + id + '/share');
    if (navigator.share) {
      try { await navigator.share({text: result.text, url: result.url}); }
      catch (error) { if (error.name !== 'AbortError') throw error; }
      return;
    }
    await navigator.clipboard.writeText(result.text);
    announce('Contractor summary copied.');
  } catch (error) { announce(error.message || 'Sharing failed. Copy the page address instead.'); }
}
function saveContractorButton(id) {
  const save = button(savedContractorIds.has(id) ? 'Unsave' : 'Save', async () => {
    if (!account) { el('auth').showModal(); return; }
    save.disabled = true;
    const wasSaved = savedContractorIds.has(id);
    try {
      await api('/saved-contractors/' + id, {method: wasSaved ? 'DELETE' : 'PUT'});
      if (wasSaved) savedContractorIds.delete(id); else savedContractorIds.add(id);
      save.textContent = wasSaved ? 'Save' : 'Unsave';
      announce(wasSaved ? 'Contractor removed.' : 'Contractor saved.');
    } catch (error) { announce(error.message); }
    finally { save.disabled = false; }
  });
  return save;
}
function contractorCard(row) {
  const card = node('article', null, 'card');
  const title = node('h3');
  title.append(link(row.name, '/contractors/' + row.id));
  const actions = node('div', null, 'actions');
  actions.append(link('View profile', '/contractors/' + row.id, 'button'), button('Share', () => shareContractor(row.id)), saveContractorButton(row.id));
  card.append(node('span', row.award_count + (row.award_count === 1 ? ' published award' : ' published awards'), 'badge'), title,
    node('p', row.departments.join(', '), 'meta'), node('p', 'Project districts: ' + row.project_districts.join(', '), 'meta'),
    node('strong', valueText(row.values)),
    node('p', row.contact_available ? 'Public business contact available' : 'Public business contact not available.', 'meta'), actions);
  return card;
}
let contractorVersion = 0;
async function loadContractors() {
  const version = ++contractorVersion;
  el('contractor-count').textContent = 'Searching…';
  el('contractor-results').replaceChildren();
  try {
    const params = new URLSearchParams(new FormData(el('contractors-form')));
    for (const [key, value] of [...params]) if (!value) params.delete(key);
    const rows = await api('/contractors?' + params);
    if (version !== contractorVersion) return;
    el('contractor-count').textContent = rows.length + (rows.length === 1 ? ' contractor' : ' contractors');
    el('contractor-results').replaceChildren(...(rows.length ? rows.map(contractorCard) :
      [node('p', 'No contractors match these filters.', 'empty')]));
  } catch (error) {
    if (version === contractorVersion) el('contractor-count').textContent = error.message;
  }
}
function correctionForm(id) {
  const form = node('form', null, 'stack');
  const kind = node('select');
  kind.add(new Option('Correct this information', 'correction'));
  kind.add(new Option('Remove this information', 'removal'));
  const field = node('select');
  for (const [value, text] of [['business_email','Business email'],['website','Website'],['name','Contractor name'],['award','An award record'],['other','Something else']]) field.add(new Option(text, value));
  const message = node('textarea');
  message.required = true; message.minLength = 5; message.maxLength = 1000;
  const wrap = (text, input) => { const label = node('label', text); label.append(input); return label; };
  const submit = node('button', 'Send request'); submit.className = 'primary';
  form.append(wrap('Request type', kind), wrap('Concerning', field), wrap('Details', message), submit);
  form.onsubmit = async event => {
    event.preventDefault();
    submit.disabled = true;
    try {
      await postJSON('/contractors/' + id + '/corrections', {kind: kind.value, field: field.value, message: message.value});
      form.replaceWith(node('p', 'Request received. An operator will review it.', 'meta'));
    } catch (error) { announce(error.message); submit.disabled = false; }
  };
  return form;
}
async function loadContractorDetail() {
  const back = link('Back to contractors', '/contractors');
  try {
    const profile = await api('/contractors/' + contractorId);
    document.title = profile.name + ' · TenderGuru';
    const page = node('article', null, 'stack');
    page.append(node('h2', profile.name));
    if (profile.aliases.length) page.append(node('p', 'Also published as: ' + profile.aliases.join('; '), 'meta'));
    page.append(node('p', profile.award_count + (profile.award_count === 1 ? ' published award' : ' published awards') +
      (profile.earliest_award ? ' · ' + dateText(profile.earliest_award) + ' to ' + dateText(profile.latest_award) : ''), 'meta'),
      node('p', 'Departments: ' + profile.departments.join(', '), 'meta'),
      node('p', 'Project districts: ' + profile.project_districts.join(', ') + '. No registered business district is published in the sources.', 'meta'),
      node('p', 'Work categories: ' + profile.categories.join(', '), 'meta'));
    for (const [currency, value] of Object.entries(profile.values)) {
      page.append(node('p', currency + ': total ' + currencyText(value.total, currency) + ' · average ' + currencyText(value.average, currency) +
        ' · largest ' + currencyText(value.largest, currency) + ' (' + value.count + (value.count === 1 ? ' award' : ' awards') + ' with a published value)'));
    }
    if (profile.undisclosed_value_count) page.append(node('p', profile.undisclosed_value_count + ' award(s) have no published value.', 'meta'));
    page.append(node('p', profile.note, 'meta'), node('h3', 'Public business contacts'));
    if (profile.contacts.length) {
      const list = node('ul');
      for (const contact of profile.contacts) {
        const item = node('li');
        item.append(contact.type === 'email' ? link(contact.value, 'mailto:' + contact.value) : link(contact.value, contact.value),
          document.createTextNode(' · '), link('source', contact.source));
        list.append(item);
      }
      page.append(list);
    } else page.append(node('p', 'Public business contact not available.', 'meta'));
    page.append(node('h3', 'Published awards'));
    const awards = node('div', null, 'results');
    for (const award of profile.awards) {
      const card = node('article', null, 'card');
      card.append(node('h3', award.title), node('p', award.district + ' · ' + award.department + ' · ' + award.category, 'meta'),
        node('p', award.reference + (award.awarded ? ' · ' + dateText(award.awarded) : ''), 'meta'),
        node('strong', award.amount ? currencyText(award.amount, award.currency) : 'Award value not published'),
        link('Published award source', award.source));
      awards.append(card);
    }
    const actions = node('div', null, 'actions');
    const correction = node('div');
    actions.append(saveContractorButton(profile.id), button('Share', () => shareContractor(profile.id)),
      button('Request correction or removal', () => {
        if (!account) { el('auth').showModal(); return; }
        correction.replaceChildren(correctionForm(profile.id));
      }));
    page.append(awards, actions, correction);
    el('detail').replaceChildren(back, page);
  } catch (error) { el('detail').replaceChildren(back, node('p', error.message)); }
}
el('contractors-form').onsubmit = event => { event.preventDefault(); loadContractors(); };

function bidCard({tender, stage, priority, internal_deadline, note}, board) {
  const card = node('article', null, 'card');
  const stages = board.stages.filter(name => !name.startsWith('Legacy: '));
  if (stage && !stages.includes(stage)) stages.push(stage);
  const stageSelect = node('select');
  const placeholder = new Option('Select stage', '');
  placeholder.disabled = true;
  stageSelect.add(placeholder);
  for (const name of stages) stageSelect.add(new Option(name, name));
  stageSelect.value = stage;
  const prioritySelect = node('select');
  for (const name of board.priorities) prioritySelect.add(new Option(name, name));
  prioritySelect.value = priority;
  const deadline = node('input');
  deadline.type = 'date';
  deadline.value = internal_deadline || '';
  const noteBox = node('textarea');
  noteBox.maxLength = 2000;
  noteBox.value = note;
  const wrap = (text, input) => { const label = node('label', text); label.append(input); return label; };
  const save = button('Save bid details', async () => {
    save.disabled = true;
    try {
      const body = {priority: prioritySelect.value, note: noteBox.value};
      if (stageSelect.value) body.stage = stageSelect.value;
      if (deadline.value) body.internal_deadline = deadline.value; else body.clear_deadline = true;
      await api('/pipeline/' + tender.id, {method:'PUT', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)});
      announce('Bid details saved.');
      await loadCalendar();
    } catch (error) { announce(error.message); }
    finally { save.disabled = false; }
  });
  card.append(link(tender.title, '/tenders/' + tender.id), node('p', 'Stage, notes and deadlines are private to your account.', 'meta'),
    wrap('Stage', stageSelect), wrap('Priority', prioritySelect), wrap('Internal deadline', deadline), wrap('Private note', noteBox), save);
  return card;
}
async function loadSavedContractors() {
  const rows = await api('/saved-contractors');
  el('saved-contractors').replaceChildren(...(rows.length ? rows.map(contractorCard) :
    [node('p', 'Save a contractor from the Contractors page to see it here.', 'empty')]));
}
async function loadCalendar() {
  const data = await api('/calendar');
  const labels = {listing_closes:'Listing closes', listing_opens:'Listing opens', internal_deadline:'Internal deadline'};
  el('calendar-list').replaceChildren(...(data.events.length ? data.events.map(event => {
    const item = node('li', dateText(event.date) + ' · ' + labels[event.type] + ': ');
    item.append(link(event.title, '/tenders/' + event.tender_id));
    return item;
  }) : [node('li', 'Save a tender or add it to your pipeline to see its dates.')]));
  el('reminder-list').replaceChildren(...(data.reminders.length ? data.reminders.map(reminder =>
    node('li', dateText(reminder.remind_on) + ' · ' + reminder.days_before + (reminder.days_before === 1 ? ' day' : ' days') +
      ' before the listing closes: ' + reminder.title)) : [node('li', 'No upcoming reminders.')]));
}
el('stage-form').onsubmit = async event => {
  event.preventDefault();
  try {
    await postJSON('/pipeline/stages', Object.fromEntries(new FormData(event.target)));
    event.target.reset();
    announce('Stage added.');
    await loadWorkspace();
  } catch (error) { announce(error.message); }
};

const SVG = 'http://www.w3.org/2000/svg';
function svgNode(tag, attrs, text) {
  const element = document.createElementNS(SVG, tag);
  for (const [name, value] of Object.entries(attrs || {})) element.setAttribute(name, value);
  if (text !== undefined) element.textContent = text;
  return element;
}
const shortLabel = (text, limit) => text.length > limit ? text.slice(0, limit - 1) + '…' : text;
const dayLabel = iso => new Intl.DateTimeFormat('en-IN', {day:'numeric', month:'short', timeZone:'UTC'}).format(new Date(iso + 'T00:00:00Z'));
const wholeRupees = new Intl.NumberFormat('en-IN', {style:'currency', currency:'INR', maximumFractionDigits:0});

function barChart(items, label) {
  const row = 30, left = 190, width = 520, right = 40;
  const chart = svgNode('svg', {viewBox: `0 0 ${width} ${Math.max(row, items.length * row)}`, class: 'chart', role: 'img', 'aria-label': label});
  const top = Math.max(1, ...items.map(item => item.count));
  items.forEach((item, index) => {
    const y = index * row, size = Math.max(2, (width - left - right) * item.count / top);
    const text = svgNode('text', {x: left - 8, y: y + 19, class: 'axis end'}, shortLabel(item.name, 27));
    text.append(svgNode('title', {}, item.name));
    chart.append(text, svgNode('rect', {x: left, y: y + 5, width: size, height: 18, rx: 4, class: 'bar'}),
      svgNode('text', {x: left + size + 6, y: y + 19, class: 'value'}, String(item.count)));
  });
  return chart;
}
function columnChart(items, key, label) {
  const height = 190, base = 150, slot = 520 / items.length;
  const chart = svgNode('svg', {viewBox: `0 0 520 ${height}`, class: 'chart', role: 'img', 'aria-label': label});
  const top = Math.max(1, ...items.map(item => item.count));
  items.forEach((item, index) => {
    const size = item.count ? Math.max(3, 118 * item.count / top) : 0, x = index * slot + slot * 0.18, w = slot * 0.64;
    const column = svgNode('rect', {x, y: base - size, width: w, height: size, rx: 3, class: 'bar'});
    column.append(svgNode('title', {}, `${dayLabel(item[key])}: ${item.count}`));
    chart.append(column);
    if (item.count) chart.append(svgNode('text', {x: x + w / 2, y: base - size - 5, class: 'value mid'}, String(item.count)));
    if (items.length <= 8 || index % 2 === 0) chart.append(svgNode('text', {x: x + w / 2, y: base + 18, class: 'axis mid'}, dayLabel(item[key])));
  });
  chart.append(svgNode('line', {x1: 0, x2: 520, y1: base, y2: base, class: 'baseline'}));
  return chart;
}
function districtMap(districts) {
  const width = 520, height = 560, box = {west: 85.7, east: 90.1, north: 27.4, south: 21.8};
  const place = d => [(d.lon - box.west) / (box.east - box.west) * (width - 60) + 30, (box.north - d.lat) / (box.north - box.south) * (height - 60) + 30];
  const map = svgNode('svg', {viewBox: `0 0 ${width} ${height}`, class: 'chart map', role: 'img', 'aria-label': 'Open tenders by district headquarters. The table below gives the same numbers.'});
  for (let lon = 86; lon <= 90; lon++) map.append(svgNode('line', {x1: place({lon, lat: box.north})[0], x2: place({lon, lat: box.south})[0], y1: 20, y2: height - 20, class: 'grid'}));
  for (let lat = 22; lat <= 27; lat++) map.append(svgNode('line', {x1: 20, x2: width - 20, y1: place({lon: box.west, lat})[1], y2: place({lon: box.west, lat})[1], class: 'grid'}));
  const top = Math.max(1, ...districts.map(d => d.open));
  for (const d of [...districts].filter(d => d.lat !== null).sort((a, b) => b.open - a.open)) {
    const [x, y] = place(d), radius = d.open ? 7 + 24 * Math.sqrt(d.open / top) : 4;
    const dot = svgNode('circle', {cx: x, cy: y, r: radius, class: d.open ? 'bubble' : 'bubble none'});
    dot.append(svgNode('title', {}, `${d.name}: ${d.open} open, ${d.total} listed`));
    map.append(dot);
  }
  // name only the busiest few so labels never pile up around Kolkata; every district is in the table and the tooltips
  for (const d of districts.filter(d => d.lat !== null && d.open).slice(0, 8)) {
    const [x, y] = place(d), radius = 7 + 24 * Math.sqrt(d.open / top);
    map.append(svgNode('text', {x: x + radius + 5, y: y + 4, class: 'axis small'}, `${d.name} ${d.open}`));
  }
  return map;
}
function statTile(number, text) {
  const tile = node('div', null, 'tile');
  tile.append(node('strong', number), node('span', text));
  return tile;
}
function chartCard(title, content, note) {
  const card = node('section', null, 'chart-card');
  card.append(node('h3', title), content);
  if (note) card.append(node('p', note, 'source'));
  return card;
}
async function loadAnalytics() {
  const target = el('analytics-body');
  target.replaceChildren(node('p', 'Loading…', 'source'));
  let data;
  try { data = await api('/analytics'); }
  catch(error) { target.replaceChildren(node('p', error.message, 'source')); return; }
  const totals = data.totals, tiles = node('div', null, 'tiles');
  tiles.append(statTile(String(totals.open), 'open tenders'), statTile(String(totals.closing_in_7_days), 'close within 7 days'),
    statTile(String(totals.districts_with_open_tenders), 'districts with open tenders'),
    statTile(wholeRupees.format(Number(data.budget.official_value_total)), `official budgets on ${data.budget.official_value_count} open tenders`));
  const table = node('table', null, 'data-table');
  const head = node('tr');
  for (const text of ['District', 'Open', 'Listed']) head.append(node('th', text));
  table.append(head);
  for (const d of data.districts) {
    const line = node('tr'), cell = node('td');
    cell.append(link(d.name, '/?district=' + encodeURIComponent(d.name)));
    line.append(cell, node('td', String(d.open)), node('td', String(d.total)));
    table.append(line);
  }
  const grid = node('div', null, 'chart-grid');
  grid.append(
    chartCard('Open tenders by district', districtMap(data.districts), data.notes[2]),
    chartCard('District figures', table),
    chartCard('Closing in the next 14 days', columnChart(data.closing_by_day, 'date', 'Open tenders closing each day for the next 14 days')),
    chartCard('Notices published per week', columnChart(data.published_by_week, 'week_start', 'Notices published in each of the last 8 weeks, by week starting Monday'), 'Weeks start on Monday.'),
    chartCard('Open tenders by department', barChart(data.departments, 'Open tenders by department')),
    chartCard('Open tenders by work type', barChart(data.work_types, 'Open tenders by work type'),
      `${data.work_type_unclassified} open tenders have no work type yet: most notices do not describe the work in their text.`));
  target.replaceChildren(tiles, grid, node('p', data.notes.slice(0, 2).join(' ') + ' As of ' + dayLabel(data.as_of) + '.', 'source'));
}
async function start() {
  const [metadata, session, coverage] = await Promise.allSettled([api('/metadata'), refreshAccount(), api('/catalogue-status')]);
  if (coverage.status === 'fulfilled') {
    const data = coverage.value;
    el('coverage-note').textContent = `${data.indexed_active} indexed active notices (${data.statuses.Open || 0} open + ${data.statuses.Upcoming || 0} upcoming), from ${data.indexed_notices} stored notices. Statewide source coverage is incomplete.` +
      (data.runtime.scheduler.recent && data.runtime.worker.recent ? '' : ' Collection worker activity needs checking.');
  }
  if (metadata.status === 'fulfilled') {
    for (const [id, key] of [['district','districts'],['department','departments'],['category','categories'],['award-district','districts'],['award-department','departments'],['contractor-district','districts'],['contractor-department','departments']]) {
      for (const item of metadata.value[key]) el(id).add(new Option(item, item));
    }
  }
  const wantedDistrict = new URLSearchParams(location.search).get('district');
  if (wantedDistrict && !activePage) el('district').value = wantedDistrict;
  if (session.status === 'rejected') announce('Account status could not be loaded.');
  await load();
}

const postJSON = (path, body) => api(path, {
  method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)
});

function awardCard(award) {
  const card = node('article', null, 'card');
  const value = award.amount ? new Intl.NumberFormat('en-IN', {
    style: 'currency', currency: award.currency, currencyDisplay: 'code'
  }).format(award.amount) : 'Award value unavailable';
  const contact = node('div', null, 'actions');
  if (award.business_email) contact.append(link('Business email', 'mailto:' + award.business_email));
  if (award.website) contact.append(link('Business website', award.website));
  if (award.contact_source) contact.append(link('Contact source', award.contact_source));
  card.append(node('span', award.category, 'badge'), node('h3', award.contractor),
    node('p', award.title, 'meta'), node('p', award.district + ' · ' + award.department, 'meta'),
    node('p', award.reference + (award.awarded ? ' · ' + dateText(award.awarded) : ''), 'meta'),
    node('strong', value), link('Published award source', award.source),
    contact.childNodes.length ? contact : node('p', 'Public business contact unavailable', 'meta'));
  return card;
}

let awardVersion = 0;
async function loadAwards() {
  const version = ++awardVersion;
  el('award-count').textContent = 'Searching…';
  el('award-results').replaceChildren();
  try {
    const awards = await api('/awards?' + new URLSearchParams(new FormData(el('awards-form'))));
    if (version !== awardVersion) return;
    el('award-count').textContent = awards.length + (awards.length === 1 ? ' award' : ' awards');
    el('award-results').replaceChildren(...(awards.length ? awards.map(awardCard) :
      [node('p', 'No published awards match these filters.', 'empty')]));
  } catch(error) {
    if (version === awardVersion) el('award-count').textContent = error.message;
  }
}

async function loadAdmin(message = '') {
  const version = ++loadVersion;
  el('admin-tools').hidden = true;
  try {
    const result = await api('/admin/sources');
    if (version !== loadVersion) return;
    el('admin-tools').hidden = false;
    el('admin-status').textContent = [message, result.counts.tenders + ' tender notices',
      result.counts.awards + ' published awards'].filter(Boolean).join(' · ');
    el('source-registry').replaceChildren(...result.registry.map(source => {
      const item = node('li');
      item.append(source.url ? link(source.name, source.url) : node('span', source.name),
        document.createTextNode(' · ' + source.method));
      return item;
    }));
    el('source-runs').replaceChildren(...(result.syncs.length ? result.syncs.map(run =>
      node('li', run.district + ' · ' + new Date(run.checked_at).toLocaleString('en-IN') + ' · ' +
        (run.error || run.records + ' notices'))) : [node('li', 'No scheduled checks have run.')]));
    el('import-history').replaceChildren(...(result.imports.length ? result.imports.map(row =>
      node('li', new Date(row.imported_at).toLocaleString('en-IN') + ' · ' + row.kind + ' · ' + row.records)) :
      [node('li', 'No operator imports yet.')]));
    await loadAdminAI();
    await loadClassification();
    await loadWorkTypes();
    await loadAwardNotices();
    await loadAdminOps();
  } catch(error) {
    if (version === loadVersion) el('admin-status').textContent = error.message;
  }
}

const usd = value => '$' + Number(value).toFixed(2);
function keyForm(role, state) {
  const current = state.keys[role];
  const form = node('form', null, 'stack');
  form.append(node('h4', (role === 'primary' ? 'Primary key' : 'Fallback key')),
    node('p', current ? 'Active: version ' + current.version + ' · ' + current.masked + ' · added ' + new Date(current.added_at).toLocaleString('en-IN') : 'No key stored in the app.', 'meta'));
  if (role === 'primary') form.append(node('p', state.keys.environment_key_present ? 'An environment (AWS Secrets Manager) key is also set and is used after the stored primary key.' : 'No environment key is set.', 'meta'));
  if (!state.keys.can_store_keys) { form.append(node('p', 'Storing keys here is off: the operator must set TENDERGURU_MASTER_KEY. Use the environment or Secrets Manager instead.', 'meta')); return form; }
  const key = node('input'); key.type = 'password'; key.autocomplete = 'off'; key.maxLength = 400; key.placeholder = 'sk-ant-…';
  const password = node('input'); password.type = 'password'; password.autocomplete = 'current-password'; password.maxLength = 128;
  const keyLabel = node('label', 'New API key'); keyLabel.append(key);
  const passwordLabel = node('label', 'Your password (to confirm)'); passwordLabel.append(password);
  const save = node('button', current ? 'Verify and replace' : 'Verify and activate'); save.className = 'primary';
  form.append(keyLabel, passwordLabel, save);
  form.onsubmit = async event => {
    event.preventDefault(); save.disabled = true;
    try {
      await api('/admin/ai/keys/' + role, {method: 'PUT', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({key: key.value.trim(), password: password.value, expected_version: current ? current.version : 0})});
      key.value = ''; password.value = '';
      announce('Key verified with Anthropic and activated.');
      await loadAdminAI();
    } catch(error) { announce(error.message); save.disabled = false; }
  };
  if (current) {
    const revoke = button('Remove this key', async () => {
      if (!password.value) { announce('Enter your password to confirm.'); return; }
      try {
        await api('/admin/ai/keys/' + role + '/revoke', {method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({password: password.value, expected_version: current.version})});
        announce('Key removed.'); await loadAdminAI();
      } catch(error) { announce(error.message); }
    });
    form.append(revoke);
  }
  return form;
}
function fillAI(state) {
  const form = el('ai-limits-form').elements;
  form.enabled.checked = state.enabled;
  el('ai-model').replaceChildren(...state.models.map(id => { const option = node('option', id); option.value = id; return option; }));
  form.model.value = state.model;
  for (const name of ['daily_usd_limit', 'monthly_usd_limit', 'daily_token_limit', 'user_daily_calls']) form[name].value = state[name];
  form.auto_read.checked = state.auto_read;
  for (const name of ['tender_analysis', 'chat', 'document_reading']) {
    form['feature_' + name].checked = state.features[name];
    form['calls_' + name].value = state.feature_daily_calls[name];
  }
  el('ai-summary').textContent = (state.configured ? 'Claude is configured.' : 'No Claude key is configured: AI features are unavailable.') +
    ' Today ' + usd(state.spent_today_usd) + ' of ' + usd(state.daily_usd_limit) + ' · this month ' + usd(state.spent_month_usd) +
    ' of ' + usd(state.monthly_usd_limit) + ' · ' + state.calls_today + ' requests, ' + (state.input_tokens_today + state.output_tokens_today).toLocaleString('en-IN') + ' tokens today.';
  el('ai-keys').replaceChildren(keyForm('primary', state), keyForm('fallback', state));
  loadDocReading().catch(error => announce(error.message));
}
async function loadDocReading() {
  const d = await api('/admin/document-reading');
  const done = Object.entries(d.already_read).map(([status, n]) => n + ' ' + status.replaceAll('_', ' ')).join(', ');
  el('doc-reading-summary').textContent = d.tenders_to_read + ' open tenders have no work type or department yet and a readable official PDF. Worst case about ' + usd(d.worst_case_total_usd) +
    ' to read them all with ' + d.model + ' (typically much less; the daily and monthly limits still apply)' + (done ? '. So far: ' + done : '') + '.';
  el('doc-reading-run').disabled = !d.configured || !d.tenders_to_read;
}
el('doc-reading-run').onclick = async () => {
  const limit = Math.min(10, Math.max(1, Number(el('doc-reading-limit').value) || 1));
  el('doc-reading-run').disabled = true;
  el('doc-reading-summary').textContent = 'Reading ' + limit + ' documents; this can take a minute…';
  try {
    const r = await api('/admin/document-reading', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({limit})});
    announce('Read ' + r.read + ' documents: ' + r.work_types_set + ' work types and ' + r.departments_set + ' departments set' + (r.stopped ? '. Stopped: ' + r.stopped : '.'));
    await loadAdminAI(); await loadClassification(); await loadWorkTypes(); await loadAwardNotices();
  } catch(error) { announce(error.message); await loadDocReading().catch(() => {}); }
};
async function loadAdminAI() {
  const state = await api('/admin/ai');
  fillAI(state);
  const [usage, audit] = await Promise.all([api('/admin/ai/usage?group=' + el('ai-group').value), api('/admin/audit')]);
  el('ai-usage').replaceChildren(...(usage.rows.length ? usage.rows.map(row => node('li', row.label + ' · ' + row.requests + ' requests · ' +
    (row.input_tokens + row.output_tokens).toLocaleString('en-IN') + ' tokens (' + row.cached_tokens.toLocaleString('en-IN') + ' cached) · ' + usd(row.cost_usd))) : [node('li', 'No AI usage this month.')]));
  el('ai-audit').replaceChildren(...(audit.length ? audit.slice(0, 30).map(row => node('li', new Date(row.at).toLocaleString('en-IN') + ' · ' + row.actor + ' · ' + row.action.replaceAll('_', ' '))) : [node('li', 'No admin AI actions yet.')]));
}
el('ai-group').onchange = () => loadAdminAI().catch(error => announce(error.message));
el('ai-limits-form').onsubmit = async event => {
  event.preventDefault();
  const f = event.target.elements;
  const body = {enabled: f.enabled.checked, model: f.model.value, daily_usd_limit: f.daily_usd_limit.value.trim(), monthly_usd_limit: f.monthly_usd_limit.value.trim(),
    daily_token_limit: Number(f.daily_token_limit.value), user_daily_calls: Number(f.user_daily_calls.value),
    auto_read: f.auto_read.checked,
    features: {tender_analysis: f.feature_tender_analysis.checked, chat: f.feature_chat.checked, document_reading: f.feature_document_reading.checked},
    feature_daily_calls: {tender_analysis: Number(f.calls_tender_analysis.value), chat: Number(f.calls_chat.value), document_reading: Number(f.calls_document_reading.value)}};
  try { await api('/admin/ai', {method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)}); announce('AI settings saved.'); await loadAdminAI(); }
  catch(error) { announce(error.message); }
};
el('ai-test').onclick = async () => {
  el('ai-test-result').textContent = 'Sending one small test request to each key…';
  try {
    const result = await api('/admin/ai/test', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({model: el('ai-model').value})});
    el('ai-test-result').textContent = result.results.map(r => r.source + ': ' + (r.ok ? 'working (' + r.milliseconds + ' ms)' : 'failed - ' + r.error)).join(' · ');
    await loadAdminAI();
    await loadClassification();
    await loadWorkTypes();
  } catch(error) { el('ai-test-result').textContent = error.message; }
};
async function loadClassification() {
  const data = await api('/admin/classification');
  const c = data.summary;
  el('classification-summary').textContent = c.total + ' tenders: ' + c.source_or_operator + ' set by source or operator, ' +
    c.document_read + ' read from documents, ' + c.inferred_high + ' inferred (high confidence), ' + c.inferred_medium + ' inferred (medium), ' + c.unclassified + ' unclassified. Rules ' + data.rules_version + '.';
  el('classification-review').replaceChildren(...(data.review.length ? data.review.map(item => {
    const li = node('li');
    const select = node('select');
    select.setAttribute('aria-label', 'Department for ' + item.title);
    for (const name of ['Choose department…', ...data.departments]) { const option = node('option', name); option.value = name === 'Choose department…' ? '' : name; select.append(option); }
    const hint = item.candidates.length ? 'Conflicting evidence: ' + item.candidates.map(x => x.department + ' (“' + x.matched + '”)').join(' vs ') : '';
    const save = button('Save', async () => {
      if (!select.value) { announce('Choose a department first.'); return; }
      try { await api('/admin/tenders/' + encodeURIComponent(item.id) + '/department', {method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({department: select.value})});
        announce('Department saved.'); await loadClassification(); } catch(error) { announce(error.message); }
    });
    li.append(node('strong', item.district + ' · ' + item.title), node('p', item.description + (hint ? ' — ' + hint : ''), 'meta'), select, save);
    return li;
  }) : [node('li', 'Every tender has a department.')]));
}
el('classification-rerun').onclick = async () => {
  try { const r = await api('/admin/classification/rerun', {method: 'POST'}); announce('Rules re-run: ' + r.changed + ' tenders changed.'); await loadClassification(); }
  catch(error) { announce(error.message); }
};
function awardForm(item, data) {
  const form = node('form', null, 'stack');
  const field = (label, control) => { const l = node('label', label); l.append(control); form.append(l); return control; };
  const input = (name, type = 'text') => { const i = node('input'); i.name = name; i.type = type; return i; };
  const contractor = field('Contractor named in the notice', input('contractor'));
  const amount = field('Amount in rupees (leave empty if the notice does not state it)', input('amount'));
  amount.inputMode = 'decimal';
  const awarded = field('Date of the order (if stated)', input('awarded', 'date'));
  const department = field('Department', node('select'));
  for (const name of data.departments) { const option = node('option', name); option.value = name; department.append(option); }
  department.value = data.departments.includes(item.department) ? item.department : data.departments[0];
  const category = field('Work category', node('select'));
  category.required = true;
  const blank = node('option', 'Choose work category…'); blank.value = ''; category.append(blank);
  for (const row of data.categories) { const option = node('option', row.name); option.value = row.slug; category.append(option); }
  const current = data.categories.find(row => row.name === (item.award ? item.award.category : item.category));
  category.value = current ? current.slug : '';
  if (item.award) {
    contractor.value = item.award.contractor; amount.value = item.award.amount || ''; awarded.value = item.award.awarded || '';
    department.value = item.award.department;
  }
  contractor.required = true;
  const save = node('button', item.award ? 'Update award' : 'Record award'); save.className = 'primary';
  form.append(save);
  form.onsubmit = async event => {
    event.preventDefault();
    const body = {contractor: contractor.value.trim(), department: department.value, category: category.value,
      amount: amount.value.trim() || null, awarded: awarded.value || null};
    try { await api('/admin/award-notices/' + encodeURIComponent(item.id), {method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
      announce('Award recorded.'); await loadAwardNotices(); } catch(error) { announce(error.message); }
  };
  if (item.award) {
    const remove = button('Remove award', async () => {
      try { await api('/admin/award-notices/' + encodeURIComponent(item.id), {method: 'DELETE'}); announce('Award removed.'); await loadAwardNotices(); }
      catch(error) { announce(error.message); }
    });
    form.append(remove);
  }
  return form;
}
async function loadAwardNotices() {
  const data = await api('/admin/award-notices');
  el('award-notices-summary').textContent = data.notices.length ? data.notices.length + ' award notices found in district listings, ' + data.recorded +
    ' recorded as awards. Most are scanned images, so read the official PDF and enter what it says; the award then cites that PDF as its source.' :
    'No award notices have been found in the district listings yet. Few districts publish them on these pages; awards can also be imported from a file above.';
  el('award-notices-list').replaceChildren(...data.notices.map(item => {
    const li = node('li');
    const link = node('a', 'Official PDF'); link.href = item.document; link.target = '_blank'; link.rel = 'noopener noreferrer';
    li.append(node('strong', item.district + ' · ' + item.title), node('p', (item.award ? 'Recorded: ' + item.award.contractor : 'Not recorded yet') + ' · published ' + dateText(item.published), 'meta'), link, awardForm(item, data));
    return li;
  }));
}async function loadWorkTypes() {
  const data = await api('/admin/work-types?limit=25');
  const c = data.summary;
  el('work-types-summary').textContent = c.total + ' tenders: ' + c.operator + ' set by an operator, ' + c.document_read + ' read from documents, ' + c.inferred_high + ' inferred (high confidence), ' +
    c.inferred_medium + ' inferred (medium), ' + c.unclassified + ' with no work type (many notices do not say; the documents do). Rules ' + data.rules_version + '. Showing the first ' + data.review.length + '.';
  el('work-types-review').replaceChildren(...(data.review.length ? data.review.map(item => {
    const li = node('li');
    const select = node('select');
    select.setAttribute('aria-label', 'Work type for ' + item.title);
    for (const row of [{slug: '', name: 'Choose work type…'}, ...data.categories]) { const option = node('option', row.name); option.value = row.slug; select.append(option); }
    const save = button('Save', async () => {
      if (!select.value) { announce('Choose a work type first.'); return; }
      try { await api('/admin/tenders/' + encodeURIComponent(item.id) + '/work-type', {method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({category: select.value})});
        announce('Work type saved.'); await loadWorkTypes(); } catch(error) { announce(error.message); }
    });
    li.append(node('strong', item.district + ' · ' + item.title), node('p', item.description, 'meta'), select, save);
    return li;
  }) : [node('li', 'Every tender has a work type.')]));
}
el('awards-form').onsubmit = event => { event.preventDefault(); loadAwards(); };
const assistantTender = new URLSearchParams(location.search).get('tender');
const suggestions = ['Find 10 PWD contractors in Bankura and their contact details.', 'Which tenders close in the next 7 days?',
  'Which departments have the most tenders loaded?', 'Which procurement sources are not integrated yet?'];
let chatHistory = [];
try { chatHistory = JSON.parse(sessionStorage.getItem('tg_chat') || '[]'); } catch { chatHistory = []; }
function sourceDetails(sources) {
  const box = node('details', null, 'meta');
  box.append(node('summary', 'Evidence (' + sources.length + ' lookup' + (sources.length === 1 ? '' : 's') + ')'));
  const list = node('ul');
  for (const source of sources) {
    const item = node('li');
    const count = source.error ? 'could not run' : (source.total_matches ?? source.returned ?? 1) + ' result(s)';
    item.append(node('span', '[' + source.n + '] ' + source.tool.replaceAll('_', ' ') + ' · ' + count + ' · ' + JSON.stringify(source.arguments) + ' '));
    for (const href of source.links) item.append(link(href, href), document.createTextNode(' '));
    list.append(item);
  }
  box.append(list);
  return box;
}
function drawChat() {
  const rows = chatHistory.map(item => {
    const row = node('article', null, 'card');
    row.append(node('strong', item.role === 'user' ? 'You' : 'TenderGuru'), node('p', item.content));
    if (item.warnings?.length) row.append(node('p', 'Some details were removed because they were not in TenderGuru records.', 'meta'));
    if (item.sources?.length) row.append(sourceDetails(item.sources));
    return row;
  });
  el('chat-log').replaceChildren(...rows);
  el('chat-suggestions').hidden = chatHistory.length > 0;
}
el('chat-suggestions').replaceChildren(...suggestions.map(text => button(text, () => { el('assistant-form').elements.question.value = text; el('assistant-form').requestSubmit(); })));
el('chat-clear').onclick = () => { chatHistory = []; sessionStorage.removeItem('tg_chat'); drawChat(); };
if (assistantTender && /^(?:[a-z]+-)?\d{1,25}$/.test(assistantTender)) el('assistant-form').elements.question.value = 'Tell me about tender ' + assistantTender + '. ';
drawChat();
el('assistant-form').onsubmit = async event => {
  event.preventDefault();
  if (!account) { el('auth').showModal(); return; }
  const submit = event.target.querySelector('button.primary');
  const field = event.target.elements.question;
  const question = field.value.trim();
  submit.disabled = true;
  chatHistory.push({role: 'user', content: question});
  field.value = '';
  drawChat();
  el('chat-log').append(node('p', 'Looking this up…', 'meta'));
  try {
    const result = await postJSON('/chat', {messages: chatHistory.map(({role, content}) => ({role, content}))});
    chatHistory.push({role: 'assistant', content: result.answer, sources: result.sources, warnings: result.warnings});
  } catch(error) {
    chatHistory.pop();
    field.value = question;
    announce(error.message);
  } finally {
    sessionStorage.setItem('tg_chat', JSON.stringify(chatHistory.slice(-20)));
    drawChat();
    submit.disabled = false;
  }
};
for (const [id, kind] of [['bankura-form','bankura'],['award-import-form','awards']]) {
  el(id).onsubmit = async event => {
    event.preventDefault();
    const submit = event.submitter;
    submit.disabled = true;
    const fields = new FormData(event.target);
    try {
      const file = fields.get('capture');
      if (!file.size || file.size > 1_000_000) throw new Error('Choose a file between 1 byte and 1 MB.');
      const content = await file.text();
      const data = kind === 'bankura' ? {html: content, checked: fields.get('checked')} :
        {awards: JSON.parse(content)};
      const result = await postJSON('/admin/' + kind, data);
      event.target.reset();
      await loadAdmin(result.records + ' records processed.');
    } catch(error) { el('admin-status').textContent = error.message; }
    finally { submit.disabled = false; }
  };
}
async function loadWorkspace() {
  const version = ++loadVersion;
  el('workspace-content').hidden = true;
  if (!account) {
    el('workspace-status').textContent = 'Sign in to manage your company profile and bids.';
    return;
  }
  try {
    const data = await api('/workspace');
    const board = await api('/pipeline');
    const selected = new URLSearchParams(location.search).get('tender');
    const entries = Object.values(board.columns).flat();
    if (selected && !entries.some(item => item.tender.id === selected)) {
      entries.unshift({tender:await api('/tenders/' + encodeURIComponent(selected)), stage:'', priority:'Normal', internal_deadline:null, note:''});
    }
    if (version !== loadVersion) return;
    for (const key of ['name','district','trades']) el('company-form').elements[key].value = data.profile[key] || '';
    const cards = entries.map(entry => bidCard(entry, board));
    el('bid-list').replaceChildren(...(cards.length ? cards : [node('p','Open a tender and choose Open bid workspace to track it.')]));
    const credentials = await api('/company-credentials');
    const form = el('credentials-form').elements;
    form.turnover_inr.value = credentials.turnover_inr || '';
    form.similar_work_inr.value = credentials.similar_work_inr || '';
    form.registrations.value = credentials.registrations.join('\n');
    form.certifications.value = credentials.certifications.join('\n');
    await Promise.all([loadSavedContractors(), loadCalendar(), loadTeams(), loadVault()]);
    const wantedTender = new URLSearchParams(location.search).get('tender');
    if (wantedTender) el('vault-form').elements.tender_id.value = wantedTender;
    el('workspace-content').hidden = false;
    el('workspace-status').textContent = '';
  } catch(error) { if (version === loadVersion) el('workspace-status').textContent = error.message; }
}
el('credentials-form').onsubmit = async event => {
  event.preventDefault();
  const form = event.target.elements;
  const lines = text => text.split('\n').map(line => line.trim()).filter(Boolean);
  const body = {turnover_inr: form.turnover_inr.value.trim() || null, similar_work_inr: form.similar_work_inr.value.trim() || null,
    registrations: lines(form.registrations.value), certifications: lines(form.certifications.value)};
  try { await api('/company-credentials', {method:'PUT', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)}); announce('Credentials saved.'); }
  catch(error) { announce(error.message); }
};
el('company-form').onsubmit = async event => {
  event.preventDefault();
  const body = Object.fromEntries(new FormData(event.target));
  try { await api('/workspace/profile',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}); announce('Company profile saved.'); }
  catch(error) { announce(error.message); }
};

// ---- comparison, similar tenders, change history ----
function compareIds() {
  try { const list = JSON.parse(localStorage.getItem('tg-compare') || '[]'); return Array.isArray(list) ? list.filter(id => typeof id === 'string').slice(0, 4) : []; }
  catch { return []; }
}
function setCompare(list) {
  try { localStorage.setItem('tg-compare', JSON.stringify(list)); } catch { /* storage blocked: the bar simply will not persist */ }
  renderCompareBar();
}
function renderCompareBar() {
  const list = compareIds();
  el('compare-bar').hidden = !list.length || !!activePage || !!detailId;
  document.body.classList.toggle('comparing', !el('compare-bar').hidden);
  el('compare-count').textContent = list.length + (list.length === 1 ? ' tender selected. Pick at least one more.' : ' tenders selected.');
  el('compare-go').hidden = list.length < 2;
  el('compare-go').href = '/compare?ids=' + encodeURIComponent(list.join(','));
}
el('compare-clear').onclick = () => { setCompare([]); document.querySelectorAll('button[aria-label^="Compare:"]').forEach(b => b.setAttribute('aria-pressed', 'false')); };
renderCompareBar();

async function loadCompare() {
  const wanted = new URLSearchParams(location.search).get('ids');
  const ids = wanted ? wanted.split(',').filter(Boolean).slice(0, 4) : compareIds();
  const status = el('compare-status'), body = el('compare-body');
  body.replaceChildren();
  if (ids.length < 2) { status.textContent = 'Choose at least two tenders with the Compare button on a tender, then open this page.'; return; }
  try {
    const data = await api('/compare?ids=' + encodeURIComponent(ids.join(',')));
    status.textContent = 'Comparing ' + data.tenders.length + ' tenders. Values come straight from the district listings.';
    const table = node('table', null, 'data-table');
    table.append(node('caption', 'Tender comparison'));
    const head = node('tr'), corner = node('th', 'Detail'); corner.scope = 'col'; head.append(corner);
    for (const t of data.tenders) { const cell = node('th'); cell.scope = 'col'; cell.append(link(t.title, '/tenders/' + t.id)); head.append(cell); }
    const thead = node('thead'); thead.append(head); table.append(thead);
    const tbody = node('tbody');
    for (const row of data.rows) {
      const tr = node('tr'), label = node('th', row.label); label.scope = 'row'; tr.append(label);
      for (const value of row.values) {
        const cell = node('td');
        if (row.label === 'Official notice') cell.append(link('Official PDF', value)); else cell.textContent = value;
        tr.append(cell);
      }
      tbody.append(tr);
    }
    table.append(tbody);
    const notes = node('ul');
    for (const note of data.notes) notes.append(node('li', note.text));
    body.append(table, node('h3', 'Worth noticing'), notes, node('p', 'Always confirm dates, fees and eligibility in the official notice.', 'meta'));
  } catch(error) { status.textContent = error.message; }
}
function similarPanel(tender) {
  const panel = node('div');
  api('/tenders/' + encodeURIComponent(tender.id) + '/similar').then(found => {
    if (!found.length) return;
    const list = node('ul');
    for (const item of found) list.append(opsItem(' · ' + item.tender.district + ' · closes ' + dateText(item.tender.closes) + ' (' + item.why.join(', ') + ')'));
    found.forEach((item, index) => list.children[index].prepend(link(niceTitle(item.tender.title), '/tenders/' + item.tender.id)));
    panel.append(node('h3', 'Similar tenders'), list);
  }).catch(() => {});
  return panel;
}
function changesPanel(tender) {
  const panel = node('div');
  api('/tenders/' + encodeURIComponent(tender.id) + '/changes').then(versions => {
    if (!versions.length) return;
    const labels = {title: 'Title', reference: 'Reference', opens: 'Published', closes: 'Closing date', document: 'Official document', documents: 'Attachments', emd: 'EMD', official: 'Official budget', notice_type: 'Notice type', department: 'Department', district: 'District'};
    const list = node('ul');
    for (const version of versions) {
      const parts = Object.entries(version.changes).map(([key, change]) => (labels[key] || key) + ': ' + (change.was ?? 'none') + ' → ' + (change.now ?? 'none'));
      list.append(node('li', 'Seen changed on ' + dateText(version.recorded_at.slice(0, 10)) + ' · ' + parts.join(' · ')));
    }
    panel.append(node('h3', 'Changes since TenderGuru first saw this notice'), list,
      node('p', 'Shown when a later check of the district listing differed from the earlier one (for example a corrigendum moved a date). Confirm in the official notice.', 'meta'));
  }).catch(() => {});
  return panel;
}

// ---- teams, document vault, operator tools ----
const sendJSON = (path, method, body) => api(path, {method, headers: body === undefined ? {} : {'Content-Type':'application/json'},
  body: body === undefined ? undefined : JSON.stringify(body)});
function opsItem(text, ...actions) {
  const item = node('li');
  item.append(document.createTextNode(text + ' '), ...actions);
  return item;
}
const sizeText = bytes => bytes < 1024 * 1024 ? Math.max(1, Math.round(bytes / 1024)) + ' KB' : (bytes / 1024 / 1024).toFixed(1) + ' MB';
function attempt(action) {
  return async () => { try { await action(); } catch(error) { announce(error.message); } };
}

async function loadTeams() {
  const teams = await api('/teams');
  const cards = teams.map(team => {
    const box = node('article', null, 'card');
    const detail = node('div');
    box.append(node('h4', team.name + ' · ' + team.role), node('p', team.members + ' members · ' + team.tenders + ' shared tenders', 'meta'),
      button('Open team', attempt(() => openTeam(team, detail))), detail);
    return box;
  });
  el('team-list').replaceChildren(...(cards.length ? cards : [node('p', 'You are not in a team yet.')]));
}
async function openTeam(team, holder) {
  const [members, shared] = await Promise.all([api('/teams/' + team.id + '/members'), api('/teams/' + team.id + '/tenders')]);
  const owner = team.role === 'owner', editor = team.role !== 'viewer';
  const base = '/teams/' + team.id;
  const refresh = async () => { await openTeam(team, holder); };
  const people = node('ul');
  for (const member of members) {
    const item = opsItem(member.email + ' · ' + member.role);
    if (owner) for (const role of ['owner', 'editor', 'viewer'].filter(r => r !== member.role)) {
      item.append(button('Make ' + role, attempt(async () => { await sendJSON(base + '/members/' + member.user_id, 'PUT', {role}); await refresh(); })));
    }
    if (owner || member.email === account) {
      const leaving = member.email === account;
      item.append(button(leaving ? 'Leave team' : 'Remove', attempt(async () => {
        await sendJSON(base + '/members/' + member.user_id, 'DELETE');
        if (leaving) { holder.replaceChildren(); await loadTeams(); } else await refresh();
      })));
    }
    people.append(item);
  }
  const tenders = node('ul');
  for (const entry of shared) {
    const item = opsItem('', link(entry.tender.title, '/tenders/' + entry.tender.id));
    item.append(document.createTextNode(' · closes ' + dateText(entry.tender.closes) + (entry.note ? ' · Note: ' + entry.note : '') + (entry.added_by ? ' · added by ' + entry.added_by : '') + ' '));
    if (editor) item.append(button('Remove from shortlist', attempt(async () => { await sendJSON(base + '/tenders/' + encodeURIComponent(entry.tender.id), 'DELETE'); await refresh(); })));
    tenders.append(item);
  }
  const parts = [node('h5', 'Members'), people, node('h5', 'Shared tenders'), shared.length ? tenders : node('p', 'Nothing shared yet. Open a tender and choose Share with a team.', 'meta')];
  if (owner) {
    const form = node('form', null, 'stack');
    const email = node('input'); email.type = 'email'; email.required = true; email.maxLength = 254;
    const role = node('select'); for (const value of ['viewer', 'editor']) role.append(new Option(value, value));
    const emailLabel = node('label', 'Add a person by email'); emailLabel.append(email);
    const roleLabel = node('label', 'Role'); roleLabel.append(role);
    form.append(emailLabel, roleLabel, node('button', 'Add'));
    form.onsubmit = async event => {
      event.preventDefault();
      try { const result = await sendJSON(base + '/members', 'POST', {email: email.value, role: role.value}); announce(result.message); await refresh(); }
      catch(error) { announce(error.message); }
    };
    let armed = false;
    const remove = button('Delete team', attempt(async () => {
      if (!armed) { armed = true; remove.textContent = 'Click again to delete the team and its shortlist'; return; }
      await sendJSON(base, 'DELETE'); holder.replaceChildren(); await loadTeams();
    }));
    parts.push(form, remove);
  }
  holder.replaceChildren(...parts);
}
el('team-form').onsubmit = async event => {
  event.preventDefault();
  try { await sendJSON('/teams', 'POST', {name: event.target.elements.name.value}); event.target.reset(); await loadTeams(); announce('Team created.'); }
  catch(error) { announce(error.message); }
};

async function loadVault() {
  const docs = await api('/vault');
  el('vault-list').replaceChildren(...(docs.length ? docs.map(doc => opsItem(doc.name + ' · ' + sizeText(doc.size) + ' · ' + doc.pages + (doc.pages === 1 ? ' page' : ' pages') + (doc.tender_id ? ' · tender ' + doc.tender_id : ''),
    link('Download', '/api/vault/' + doc.id + '/file'),
    button('Delete', attempt(async () => { await sendJSON('/vault/' + doc.id, 'DELETE'); await loadVault(); })))) : [node('li', 'No files stored yet.')]));
}
el('vault-form').onsubmit = async event => {
  event.preventDefault();
  const form = event.target.elements, file = form.file.files[0];
  if (!file) return;
  const params = new URLSearchParams({name: file.name});
  if (form.tender_id.value.trim()) params.set('tender_id', form.tender_id.value.trim());
  try {
    const response = await fetch('/api/vault?' + params, {method: 'PUT', headers: {'Content-Type': 'application/octet-stream'}, body: file});
    const body = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(typeof body.detail === 'string' ? body.detail : 'The file could not be stored.');
    event.target.reset(); announce('File stored.'); await loadVault();
  } catch(error) { announce(error.message); }
};
el('vault-search').onsubmit = async event => {
  event.preventDefault();
  try {
    const hits = await api('/vault/search?q=' + encodeURIComponent(event.target.elements.q.value));
    el('vault-hits').replaceChildren(...(hits.length ? hits.flatMap(doc => doc.hits.map(hit =>
      opsItem(doc.name + ' · page ' + hit.page + ': ' + hit.snippet, link('Download', '/api/vault/' + doc.id + '/file')))) : [node('li', 'Nothing in your files matches that.')]));
  } catch(error) { announce(error.message); }
};

function teamSharePanel(tender) {
  const panel = node('div', null, 'stack');
  api('/teams').then(teams => {
    const writable = teams.filter(team => team.role !== 'viewer');
    if (!writable.length) return;
    const choose = node('select'); for (const team of writable) choose.append(new Option(team.name, team.id));
    const note = node('input'); note.maxLength = 500; note.placeholder = 'Optional note for your team';
    const chooseLabel = node('label', 'Share with a team'); chooseLabel.append(choose);
    const noteLabel = node('label', 'Note'); noteLabel.append(note);
    panel.append(chooseLabel, noteLabel, button('Add to team shortlist', attempt(async () => {
      await sendJSON('/teams/' + choose.value + '/tenders', 'PUT', {tender_id: tender.id, note: note.value});
      announce('Added to the team shortlist.');
    })));
  }).catch(() => {});
  return panel;
}

async function loadAdminOps() {
  const portals = await api('/portal-status');
  el('portal-status').replaceChildren(...portals.map(portal => node('li', portal.name + ': ' + portal.access +
    ' · ' + portal.captures.imported + ' admitted captures · ' + portal.captures.review_required + ' need review.')));
  const collection = await api('/admin/source-collection');
  const names = Object.fromEntries((await api('/sources')).sources.map(source => [source.id, source.name]));
  const runtime = await api('/admin/extraction-engine');
  const heartbeat = runtime.snapshots.worker?.checked;
  el('engine-note').textContent = (heartbeat ? 'Last worker activity ' + new Date(heartbeat * 1000).toLocaleString('en-IN') : 'No worker activity recorded. Start the background services to process jobs.') +
    ' · ' + (runtime.counts.queued || 0) + ' queued · ' + (runtime.counts.running || 0) + ' running · ' + (runtime.counts.failed || 0) + ' failed.';
  el('engine-jobs').replaceChildren(...runtime.jobs.map(job => node('li', job.kind + ' · ' + (names[job.source_id] || job.source_id || 'scheduled maintenance') + ' · ' + job.state + ' · ' + job.attempts + ' attempts · ' + job.detail)));
  el('engine-verifications').replaceChildren(...runtime.verifications.map(item => opsItem((names[item.source_id] || item.source_id) + ' · ' + item.state + ' · ' + item.reason,
    button('Retry after authorized verification', attempt(async () => { await sendJSON('/admin/extraction-engine/' + encodeURIComponent(item.source_id) + '/retry', 'POST'); await loadAdminOps(); announce('Retry queued. A remaining gate will be reported again.'); })))));
  el('engine-connectors').replaceChildren(...Object.entries(names).map(([id, name]) => {
    const choice = node('select');
    for (const mode of ['http', 'auto', 'playwright', 'seleniumbase']) choice.append(new Option(mode, mode));
    choice.value = runtime.connectors[id]?.mode || 'auto';
    choice.setAttribute('aria-label', name + ' extraction mode');
    return opsItem(name, choice, button('Save extraction mode', attempt(async () => {
      await sendJSON('/admin/extraction-engine/' + encodeURIComponent(id) + '/connector', 'PUT', {mode: choice.value, actions: runtime.connectors[id]?.actions || []}); await loadAdminOps(); announce('Extraction mode saved.');
    })), button('Queue synchronization', attempt(async () => {
      await sendJSON('/admin/extraction-engine/' + encodeURIComponent(id) + '/retry', 'POST'); await loadAdminOps(); announce('Source check queued.');
    })));
  }));
  el('source-collection-note').textContent = collection.sources.length + ' source checks recorded · ' +
    (collection.intake.extraction_required || 0) + ' documents need metadata extraction.';
  el('source-collection-results').replaceChildren(...collection.sources.map(source =>
    node('li', (names[source.source_id] || source.source_id) + ' · ' + source.state.replaceAll('_', ' ') + ' · ' +
      source.imported + ' notices parsed · ' + source.pending + ' pages queued · ' + source.detail)));
  el('source-intake-results').replaceChildren();
  async function loadIntake(offset = 0) {
    const intake = await api('/admin/source-intake?offset=' + offset);
    el('source-intake-results').append(...intake.records.map(item => {
      const row = node('li', (names[item.source_id] || item.source_id) + ' · ');
      row.append(link(item.title, item.document_url), document.createTextNode(' · needs extraction'));
      if (item.stored_document_id) row.append(document.createTextNode(' · '), link('Download stored document', '/api/stored-documents/' + item.stored_document_id));
      return row;
    }));
    el('source-intake-more').hidden = intake.next_offset === null;
    el('source-intake-more').onclick = attempt(() => loadIntake(intake.next_offset));
  }
  await loadIntake();
  const coverage = await api('/sources/coverage');
  const checked = coverage.checked ? ' Live check ' + coverage.checked + ': ' + Object.entries(coverage.check_summary)
    .map(([state, count]) => count + ' ' + state.replaceAll('_', ' ')).join(', ') + '.' : '';
  el('source-coverage-note').textContent = coverage.document_rows + ' directory entries tracked. ' + coverage.note + checked;
  el('source-coverage-gaps').replaceChildren(...coverage.requirements.map(item =>
    node('li', item.group + ' · ' + item.name + ' · ' + item.status.replaceAll('_', ' ') + ' · ' + item.route +
      item.checks.map(check => ' · ' + check.state.replaceAll('_', ' ') + ': ' + check.detail).join(''))),
    ...coverage.additional_requirements.map(item => node('li', item.text + ' · review required')));
  const [users, jobs, hidden, merges, duplicates, copies] = await Promise.all([api('/admin/users'), api('/admin/source-jobs'),
    api('/admin/hidden-tenders'), api('/admin/contractor-merges'), api('/admin/contractor-duplicates'), api('/admin/tender-duplicates')]);
  const again = async () => { await loadAdminOps(); };
  el('tender-duplicates').replaceChildren(...(copies.length ? copies.map(group => {
    const item = node('li', group.reason + ':');
    const inner = node('ul');
    for (const entry of group.tenders) inner.append(opsItem(entry.title + ' (' + entry.id + ') · ' + entry.district + ' · closes ' + entry.closes,
      link('Open', '/tenders/' + entry.id),
      button('Hide this copy', attempt(async () => { await sendJSON('/admin/tenders/' + encodeURIComponent(entry.id) + '/hidden', 'PUT', {reason: 'Duplicate listing'}); await again(); }))));
    item.append(inner);
    return item;
  }) : [node('li', 'No duplicate notices found.')]));
  el('admin-users').replaceChildren(...users.map(person => opsItem(person.email + ' · ' + (person.operator ? 'operator' : 'member') + (person.verified ? ' · verified' : ' · not verified') +
    ' · ' + person.saved + ' saved, ' + person.bids + ' bids, ' + person.active_sessions + ' active sessions',
    button(person.operator ? 'Remove operator access' : 'Make operator', attempt(async () => { await sendJSON('/admin/users/' + person.id + '/operator', 'PUT', {operator: !person.operator}); await again(); })),
    button('Sign out everywhere', attempt(async () => { const result = await sendJSON('/admin/users/' + person.id + '/sign-out', 'POST'); announce(result.signed_out + ' sessions ended.'); await again(); })))));
  const problems = jobs.districts.filter(job => job.state !== 'ok').length;
  el('source-jobs-note').textContent = jobs.districts.length + ' district sources, ' + problems + ' need attention' + (jobs.running ? ' · a sync is running now' : '') + '.';
  el('source-jobs').replaceChildren(...jobs.districts.map(job => opsItem(job.district + ' · ' + job.state +
    (job.last_success ? ' · last success ' + new Date(job.last_success).toLocaleString('en-IN') + ' (' + job.last_records + ' notices)' : '') +
    (job.failing_in_a_row ? ' · ' + job.failing_in_a_row + ' failures in a row' : '') + (job.last_error ? ' · ' + job.last_error : ''),
    button('Run now', attempt(async () => { await sendJSON('/admin/source-jobs/' + encodeURIComponent(job.district) + '/run', 'POST'); announce('Sync started for ' + job.district + '. Refresh in a minute.'); })))));
  el('hidden-tenders').replaceChildren(...(hidden.length ? hidden.map(item => opsItem(item.title + ' (' + item.id + ') · ' + item.reason,
    button('Show again', attempt(async () => { await sendJSON('/admin/tenders/' + encodeURIComponent(item.id) + '/hidden', 'DELETE'); await again(); })))) : [node('li', 'No tenders are hidden.')]));
  const mergeNames = Object.fromEntries(merges.map(m => [m.alias, m.target]));
  el('merge-candidates').replaceChildren(...(duplicates.length ? duplicates.filter(pair => !mergeNames[pair.a] && !mergeNames[pair.b]).map(pair => opsItem(pair.a + ' and ' + pair.b + ' · similarity ' + pair.similarity,
    button('Merge ' + pair.b + ' into ' + pair.a, attempt(async () => { await sendJSON('/admin/contractor-merges', 'POST', {alias: pair.b, target: pair.a}); await again(); })),
    button('Merge ' + pair.a + ' into ' + pair.b, attempt(async () => { await sendJSON('/admin/contractor-merges', 'POST', {alias: pair.a, target: pair.b}); await again(); })))) : [node('li', 'No similar names to review.')]));
  el('merge-list').replaceChildren(...(merges.length ? merges.map(m => opsItem(m.alias + ' → ' + m.target,
    button('Undo', attempt(async () => { await sendJSON('/admin/contractor-merges/' + encodeURIComponent(m.alias), 'DELETE'); await again(); })))) : [node('li', 'No merges yet.')]));
}
el('hide-form').onsubmit = async event => {
  event.preventDefault();
  const form = event.target.elements;
  try { await sendJSON('/admin/tenders/' + encodeURIComponent(form.id.value.trim()) + '/hidden', 'PUT', {reason: form.reason.value}); event.target.reset(); announce('Tender hidden.'); await loadAdminOps(); }
  catch(error) { announce(error.message); }
};
start();


el('portal-capture-form').onsubmit = async event => {
  event.preventDefault();
  const form = event.target, file = form.elements.capture.files[0], note = el('portal-import-note');
  if (!file || file.size > 8000000) { note.textContent = 'Choose a saved HTML file smaller than 8 MB.'; return; }
  const submit = form.querySelector('button'); submit.disabled = true;
  try {
    const result = await postJSON('/admin/portal-captures', {source_id:form.elements.source_id.value,
      source_url:form.elements.source_url.value, html:await file.text()});
    note.textContent = `${result.imported} admitted; ${result.review_required} need metadata/location review; ${result.out_of_scope} outside West Bengal.`;
    await loadAdminOps();
  } catch(error) { note.textContent = error.message; }
  finally { submit.disabled = false; }
};
