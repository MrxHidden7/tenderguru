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
    for width in (360, 390, 768, 1024, 1440, 1920):
        page.set_viewport_size({'width': width, 'height': 900})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), width
    page.set_viewport_size({'width': 1440, 'height': 900})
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
    first.get_by_role('button', name='Copy link').click()
    expect(page.locator('#toast')).to_have_text('Tender link copied.')
    assert '/tenders/' in page.evaluate('navigator.clipboard.readText()')
    first.get_by_role('button', name='Save', exact=True).click()
    page.get_by_role('button', name='Create an account', exact=True).click()
    page.get_by_label('Email').fill(f'{uuid4().hex}@example.test')
    page.get_by_label('Password').fill('a secure local test password')
    page.get_by_role('button', name='Create an account', exact=True).click()
    expect(page.get_by_role('button', name='Sign out')).to_be_visible()
    first.get_by_role('button', name='Save', exact=True).click()
    expect(first.get_by_role('button', name='Unsave', exact=True)).to_be_visible()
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
