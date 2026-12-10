import os
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright

base = os.environ.get('TENDERGURU_TEST_URL', 'http://127.0.0.1:8765')
with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN') or None,
                                           args=['--no-sandbox'])
    context = browser.new_context(permissions=['clipboard-read', 'clipboard-write'])
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(base)
    expect(page.locator('.card')).to_have_count(7)
    # names what sticks out, so a failure on another platform's fonts can be fixed without guessing
    overflow = """() => document.documentElement.scrollWidth <= innerWidth ? '' :
      [...document.querySelectorAll('body *')].filter(e => e.getBoundingClientRect().right > innerWidth + 0.5 && !e.closest('.quick'))
        .slice(0, 8).map(e => e.tagName + '.' + (e.getAttribute('class') || '') + ' right=' + Math.round(e.getBoundingClientRect().right)
        + ' "' + (e.textContent || '').trim().slice(0, 25) + '"').join(' | ') || 'unknown element'"""
    for width in (360, 390, 768, 1024, 1440, 1920):
        page.set_viewport_size({'width': width, 'height': 900})
        offenders = page.evaluate(overflow)
        assert not offenders, f'{width}px overflows: {offenders}'
    # phone: the site links sit behind a Menu button that opens, and closes with Escape
    page.set_viewport_size({'width': 390, 'height': 800})
    menu = page.get_by_role('button', name='Menu')
    menu.click()
    expect(menu).to_have_attribute('aria-expanded', 'true')
    expect(page.get_by_role('link', name='Analytics')).to_be_visible()
    page.keyboard.press('Escape')
    expect(menu).to_have_attribute('aria-expanded', 'false')
    expect(page.get_by_role('link', name='Analytics')).to_be_hidden()
    page.set_viewport_size({'width': 1440, 'height': 900})
    # quick filter chips mirror the form and reload the list
    chip = page.get_by_role('button', name='Open now')
    chip.click()
    expect(chip).to_have_attribute('aria-pressed', 'true')
    expect(page.locator('select[name=status]')).to_have_value('Open')
    chip.click()
    expect(chip).to_have_attribute('aria-pressed', 'false')
    expect(page.locator('select[name=status]')).to_have_value('Active tenders')
    tracker = page.get_by_role('button', name='Live corrigenda')
    tracker.click()
    expect(page.get_by_role('heading', name='Live corrigenda')).to_be_visible()
    expect(page.locator('select[name=status]')).to_have_value('Live corrigenda')
    tracker.click()

    expect(page.locator('.card')).to_have_count(7)
    page.get_by_role('searchbox').fill('Goalbari')
    page.get_by_role('button', name='Search', exact=True).click()
    expect(page.locator('.card')).to_have_count(2)
    export = page.get_by_role('link', name='Download CSV')
    expect(export).to_be_visible()
    assert 'q=Goalbari' in export.get_attribute('href') and export.get_attribute('href').startswith('/api/tenders.csv?')
    with page.expect_download() as table:
        export.click()
    assert table.value.suggested_filename.endswith('.csv')
    first = page.locator('.card').first
    assert first.get_by_role('link', name='Official PDF').get_attribute('href').endswith('.pdf')
    assert 'Goalbari' in first.get_by_role('link', name='WhatsApp').get_attribute('href')
    first.get_by_role('button', name='More actions').click()
    expect(first.get_by_role('button', name='More actions')).to_have_attribute('aria-expanded', 'true')
    first.get_by_role('button', name='Copy link').click()
    expect(first.get_by_role('button', name='Copy link')).to_be_hidden()
    expect(page.locator('#toast')).to_have_text('Tender link copied.')
    assert '/tenders/' in page.evaluate('navigator.clipboard.readText()')
    first.get_by_role('button', name='Save', exact=True).click()
    page.get_by_role('button', name='Create an account', exact=True).click()
    page.get_by_label('Email').fill(f'{uuid4().hex}@example.test')
    page.get_by_label('Password').fill('a secure local test password')
    page.get_by_role('button', name='Create an account', exact=True).click()
    expect(page.get_by_role('button', name='Sign out')).to_be_visible()
    first.get_by_role('button', name='Save', exact=True).click()
    expect(first.get_by_role('button', name='Saved', exact=True)).to_have_attribute('aria-pressed', 'true')
    page.get_by_role('button', name='Deadlines', exact=True).click()
    expect(page.get_by_role('heading', name='Saved tenders closing within 7 days')).to_be_visible()
    page.get_by_role('button', name='All tenders', exact=True).click()
    page.get_by_role('searchbox').fill('Khatra')
    page.get_by_role('button', name='Search', exact=True).click()
    expect(page.locator('.card')).to_have_count(1)
    expect(page.locator('.card')).to_contain_text('Khatra')
    page.get_by_role('button', name='Saved tenders').click()
    expect(page.locator('.card')).to_contain_text('Goalbari')
    page.get_by_role('button', name='All tenders').click()
    expect(page.get_by_role('searchbox')).to_have_value('Khatra')
    expect(page.locator('.card')).to_contain_text('Khatra')
    page.get_by_role('button', name='Saved tenders').click()
    expect(page.locator('.card')).to_have_count(1)
    page.locator('.card h3 a').click()
    expect(page.get_by_role('link', name='Bankura District source listing')).to_be_visible()
    with page.expect_download() as calendar:
        page.get_by_role('link', name='Add deadline to calendar').click()
    assert calendar.value.suggested_filename == 'tender-deadline.ics'
    page.get_by_role('button', name='Toggle colour theme').click()
    expect(page.locator('html')).to_have_attribute('data-theme', 'dark')
    page.get_by_role('link', name='Previous winners').click()
    expect(page.locator('#award-results .card')).to_have_count(5)
    page.locator('#award-district').select_option('Kolkata')
    page.get_by_role('button', name='Find winners').click()
    expect(page.locator('#award-results .card')).to_have_count(3)
    page.get_by_role('link', name='Ask TenderGuru', exact=True).click()
    expect(page.get_by_role('button', name='Which tenders close in the next 7 days?')).to_be_visible()
    page.get_by_role('textbox', name='Question').fill('Find 10 PWD contractors in Bankura')
    page.get_by_role('button', name='Ask', exact=True).click()
    # No API key is configured in CI: the assistant must say so instead of inventing an answer,
    # and the question must stay in the box so nothing is lost.
    expect(page.locator('#toast')).to_contain_text('Claude is not configured')
    expect(page.get_by_role('textbox', name='Question')).to_have_value('Find 10 PWD contractors in Bankura')
    expect(page.locator('#chat-log .card')).to_have_count(0)
    # comparison: pick two tenders on the list, open the comparison, see the table
    page.goto(base)
    expect(page.locator('.card')).to_have_count(7)
    picks = page.locator('.card button[aria-label^="Compare:"]')
    picks.nth(0).click()
    expect(page.locator('#compare-count')).to_contain_text('Pick at least one more')
    picks.nth(1).click()
    expect(page.locator('#compare-count')).to_have_text('2 tenders selected.')
    page.locator('#compare-go').click()
    expect(page.locator('table.data-table thead th')).to_have_count(3)
    expect(page.locator('table.data-table tbody tr').first).to_be_visible()
    expect(page.locator('#compare-body')).to_contain_text('Worth noticing')
    page.set_viewport_size({'width': 360, 'height': 800})
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'compare page overflows at 360px'
    page.set_viewport_size({'width': 1440, 'height': 900})
    page.evaluate("localStorage.removeItem('tg-compare')")
    # BOQ and corrigendum results render with their evidence (sample data: the smoke server has no AI key)
    page.goto(base)
    html = page.evaluate("""() => {
      const ev = {page: 2, quote: 'quoted row text'};
      const box = document.createElement('div');
      box.append(...renderBoq({disclaimer: 'd', summary: {item_count: 2, priced_items: 1, unpriced_items: 1, computed_total: '240000.00', stated_total: '250000.00', flagged_items: 1, note: 'n'},
        items: [{item_no: '2', description: 'Brick masonry', unit: 'cum', quantity: '40.00', rate: '6000.00', computed_amount: '240000.00', stated_amount: '250000.00', flags: ['stated amount differs from quantity x rate'], evidence: ev},
                {item_no: '3', description: 'Plastering', unit: 'sqm', quantity: '200.00', rate: null, computed_amount: null, stated_amount: null, flags: ['rate and amount not printed'], evidence: ev}]}));
      box.append(...renderCorrigendum({disclaimer: 'd', changes: [{kind: 'closing_date', description: 'Deadline extended', was: '20.01.2027', now: '05.02.2027', evidence: ev}]}));
      return box.textContent;
    }""")
    for expected in ('Brick masonry', '₹2,40,000', 'differs from quantity', 'not printed', 'Closing date', '20.01.2027 → 05.02.2027', 'quoted row text'):
        assert expected in html, f'AI result view is missing {expected!r}: {html[:300]}'
    # teams and the private vault, signed in
    page.goto(base + '/workspace')
    expect(page.get_by_role('heading', name='Teams', exact=True)).to_be_visible()
    page.get_by_label('New team name').fill('Smoke team')
    page.get_by_role('button', name='Create team').click()
    expect(page.locator('#team-list .card')).to_have_count(1)
    page.get_by_role('button', name='Open team').click()
    expect(page.locator('#team-list')).to_contain_text('Members')
    page.get_by_label('File', exact=True).set_input_files({'name': 'notes.txt', 'mimeType': 'text/plain',
                                                           'buffer': b'Performance guarantee is five percent of the contract value.'})
    page.get_by_role('button', name='Store file').click()
    expect(page.locator('#vault-list')).to_contain_text('notes.txt')
    page.get_by_label('Search inside your files').fill('performance guarantee')
    page.locator('#vault-search button').click()
    expect(page.locator('#vault-hits')).to_contain_text('page 1')
    for width in (360, 1440):
        page.set_viewport_size({'width': width, 'height': 900})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), ('workspace', width)
    page.set_viewport_size({'width': 1440, 'height': 900})
    first_id = page.request.get(base + '/api/tenders').json()[0]['id']
    page.goto(base + '/tenders/' + first_id)
    page.get_by_role('button', name='Add to team shortlist').click()
    expect(page.locator('#toast')).to_have_text('Added to the team shortlist.')
    page.goto(base + '/workspace')
    page.get_by_role('button', name='Open team').click()
    expect(page.locator('#team-list li').filter(has_text='added by')).to_have_count(1)
    page.goto(base + '/analytics')
    expect(page.get_by_role('heading', name='Analytics')).to_be_visible()
    expect(page.locator('.tile')).to_have_count(4)
    expect(page.locator('.tile').first).to_contain_text('open tenders')
    expect(page.locator('svg.map circle')).to_have_count(23)
    expect(page.locator('.data-table tr')).to_have_count(24)
    expect(page.locator('svg.chart')).to_have_count(5)
    for width in (360, 768, 1440):
        page.set_viewport_size({'width': width, 'height': 900})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), ('analytics', width)
    page.set_viewport_size({'width': 1440, 'height': 900})
    page.get_by_role('link', name='Bankura', exact=True).click()
    expect(page.locator('#district')).to_have_value('Bankura')
    expect(page.locator('.card')).to_have_count(7)
    missing = page.goto(base + '/tenders/unknown')
    assert missing.status == 404
    expect(page.locator('#detail')).to_contain_text('Tender not found.')
    page.goto(base + '/admin')
    expect(page.locator('#admin-status')).to_have_text('Operator access is required.')
    assert not errors, errors
    browser.close()
print('Browser smoke passed at six viewport widths.')
