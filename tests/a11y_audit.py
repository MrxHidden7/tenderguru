"""Accessibility audit of every page, in light and dark themes, using the browser's own computed styles.

    TENDERGURU_TEST_URL=http://127.0.0.1:8765 python tests/a11y_audit.py

It is an automated screen, not a full review: it catches missing names, labels, language, landmarks, heading jumps,
duplicate ids, unnamed dialogs, keyboard traps on the first screen and low text contrast. It cannot judge reading order,
focus order quality or screen-reader wording; those still need a person with a screen reader.
"""
import os
import sys

from playwright.sync_api import sync_playwright

BASE = os.environ.get('TENDERGURU_TEST_URL', 'http://127.0.0.1:8765')
PAGES = ['/', '/analytics', '/awards', '/contractors', '/workspace', '/assistant', '/admin']

AUDIT = r"""
() => {
  const problems = [];
  const visible = e => { const r = e.getBoundingClientRect(), s = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none' && !e.closest('[hidden]'); };
  const label = e => (e.getAttribute('aria-label') || '').trim()
    || (e.getAttribute('aria-labelledby') ? e.getAttribute('aria-labelledby').split(/\s+/).map(i => (document.getElementById(i) || {}).textContent || '').join(' ').trim() : '')
    || (e.labels && e.labels.length ? [...e.labels].map(l => l.textContent).join(' ').trim() : '')
    || (e.getAttribute('title') || '').trim();
  const tag = e => e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + (e.className && typeof e.className === 'string' ? '.' + e.className.trim().split(/\s+/)[0] : '');
  if (!document.documentElement.lang) problems.push('html has no lang attribute');
  if (!document.title.trim()) problems.push('page has no title');
  if (!document.querySelector('main, [role=main]')) problems.push('no main landmark');
  if (!document.querySelector('header, [role=banner]')) problems.push('no banner landmark');
  if (!document.querySelector('nav, [role=navigation]')) problems.push('no navigation landmark');
  const ids = {}; document.querySelectorAll('[id]').forEach(e => { ids[e.id] = (ids[e.id] || 0) + 1; });
  Object.entries(ids).filter(([, n]) => n > 1).forEach(([id]) => problems.push('duplicate id ' + id));
  document.querySelectorAll('img').forEach(i => { if (!i.hasAttribute('alt') && !i.closest('[hidden]')) problems.push('image without alt: ' + (i.currentSrc || i.src).slice(-40)); });
  document.querySelectorAll('input:not([type=hidden]), select, textarea').forEach(e => {
    if (visible(e) && !label(e)) problems.push('form control without a name: ' + tag(e) + ' name=' + e.name); });
  document.querySelectorAll('button, [role=button]').forEach(e => {
    if (visible(e) && !(e.textContent || '').trim() && !label(e)) problems.push('button without a name: ' + tag(e)); });
  document.querySelectorAll('a[href]').forEach(e => {
    if (visible(e) && !(e.textContent || '').trim() && !label(e)) problems.push('link without a name: ' + tag(e) + ' ' + e.getAttribute('href')); });
  document.querySelectorAll('svg[role=img]').forEach(e => { if (!label(e)) problems.push('svg image without a name: ' + tag(e)); });
  document.querySelectorAll('dialog').forEach(e => { if (!label(e) && !e.querySelector('h1,h2,h3')) problems.push('dialog without a name: ' + tag(e)); });
  document.querySelectorAll('table').forEach(t => { if (visible(t) && !t.querySelector('th')) problems.push('table without header cells: ' + tag(t)); });
  const headings = [...document.querySelectorAll('h1,h2,h3,h4,h5,h6')].filter(visible);
  if (headings.filter(h => h.tagName === 'H1').length > 1) problems.push('more than one visible h1');
  let last = 0; headings.forEach(h => { const n = +h.tagName[1]; if (last && n > last + 1) problems.push('heading level jumps h' + last + ' to h' + n + ': ' + h.textContent.trim().slice(0, 30)); last = n; });
  document.querySelectorAll('[tabindex]').forEach(e => { if (+e.getAttribute('tabindex') > 0) problems.push('positive tabindex on ' + tag(e)); });
  document.querySelectorAll('[aria-hidden=true]').forEach(e => { if (e.matches('a,button,input,select,textarea,[tabindex]') && visible(e)) problems.push('focusable element inside aria-hidden: ' + tag(e)); });

  // Contrast of every visible piece of text against its effective background (WCAG AA: 4.5, or 3 for large text).
  const parse = c => { const m = c.match(/rgba?\(([^)]+)\)/); if (!m) return null; const p = m[1].split(/[ ,\/]+/).filter(Boolean).map(Number); return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 }; };
  const lum = ({ r, g, b }) => { const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
  const over = (top, under) => ({ r: top.r * top.a + under.r * (1 - top.a), g: top.g * top.a + under.g * (1 - top.a), b: top.b * top.a + under.b * (1 - top.a), a: 1 });
  const background = e => { let layers = []; for (let n = e; n; n = n.parentElement) { const c = parse(getComputedStyle(n).backgroundColor); if (c && c.a > 0) { layers.push(c); if (c.a === 1) break; } }
    let base = { r: 255, g: 255, b: 255, a: 1 }; for (const c of layers.reverse()) base = over(c, base); return base; };
  const seen = new Set();
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let node; (node = walker.nextNode());) {
    const text = node.textContent.trim(); const e = node.parentElement;
    if (!text || !e || seen.has(e) || !visible(e) || e.closest('svg, script, style, [disabled]')) continue;
    seen.add(e);
    const s = getComputedStyle(e); const fg = parse(s.color); if (!fg) continue;
    const bg = background(e); const front = over(fg, bg);
    const a = lum(front), b = lum(bg); const ratio = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
    const size = parseFloat(s.fontSize), bold = parseInt(s.fontWeight, 10) >= 700;
    const need = size >= 24 || (size >= 18.66 && bold) ? 3 : 4.5;
    if (ratio < need) problems.push('low contrast ' + ratio.toFixed(2) + ':1 (needs ' + need + ') on ' + tag(e) + ': "' + text.slice(0, 30) + '"');
  }
  return problems;
}
"""


def main():
    failures = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN') or None, args=['--no-sandbox'])
        for theme in ('light', 'dark'):
            context = browser.new_context(viewport={'width': 1280, 'height': 900})
            page = context.new_page()
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            for path in PAGES:
                page.goto(BASE + path)
                page.wait_for_load_state('networkidle')
                page.evaluate("theme => document.documentElement.dataset.theme = theme", theme)
                # first screen must be reachable by keyboard: every Tab lands on a visible, focusable element, with a focus style
                reached = set()
                for _ in range(12):
                    page.keyboard.press('Tab')
                    info = page.evaluate("() => { const e = document.activeElement; if (!e || e === document.body) return null;"
                                         " const s = getComputedStyle(e); return {tag: e.tagName + (e.id ? '#' + e.id : ''), outline: s.outlineStyle + ' ' + s.outlineWidth, shadow: s.boxShadow}; }")
                    if info:
                        reached.add(info['tag'])
                        if info['outline'].startswith('none') and info['shadow'] == 'none':
                            failures.append(f'[{theme}] {path}: no visible focus style on {info["tag"]}')
                if len(reached) < 3:
                    failures.append(f'[{theme}] {path}: keyboard reached only {sorted(reached)}')
                for problem in page.evaluate(AUDIT):
                    failures.append(f'[{theme}] {path}: {problem}')
            # the signed-in workspace, with a team and a stored file so every list and control is rendered
            email = f'a11y-{theme}-{os.getpid()}@example.test'
            context.request.post(BASE + '/api/session/signup', data={'email': email, 'password': 'a long enough passphrase'})
            context.request.post(BASE + '/api/teams', data={'name': 'Audit team'})
            context.request.put(BASE + '/api/vault?name=audit.txt', data=b'accessibility audit text', headers={'Content-Type': 'application/octet-stream'})
            page.goto(BASE + '/workspace')
            page.wait_for_load_state('networkidle')
            page.get_by_role('button', name='Open team').click()
            page.wait_for_load_state('networkidle')
            page.evaluate("theme => document.documentElement.dataset.theme = theme", theme)
            for problem in page.evaluate(AUDIT):
                failures.append(f'[{theme}] /workspace (signed in): {problem}')
            if errors:
                failures.append(f'[{theme}] page errors: {errors}')
            context.close()
            # comparison page and a tender detail page (which loads similar tenders and change history)
            context = browser.new_context(viewport={'width': 1280, 'height': 900})
            page = context.new_page()
            ids = [t['id'] for t in context.request.get(BASE + '/api/tenders').json()[:3]]
            for path in (f'/compare?ids={",".join(ids)}', f'/tenders/{ids[0]}'):
                page.goto(BASE + path)
                page.wait_for_load_state('networkidle')
                page.evaluate("theme => document.documentElement.dataset.theme = theme", theme)
                for problem in page.evaluate(AUDIT):
                    failures.append(f'[{theme}] {path.split("?")[0].rsplit("/", 1)[0] or "/"}: {problem}')
            context.close()
        browser.close()
    unique = list(dict.fromkeys(failures))
    for line in unique:
        print('A11Y', line)
    print(f'Accessibility audit: {len(unique)} problem(s) across {len(PAGES)} pages in light and dark.')
    return 1 if unique else 0


if __name__ == '__main__':
    sys.exit(main())
