"""Isolated browser collector for the public latest panels, never CAPTCHA search."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from . import catalog, primary_portals as portals, source_fetch
from .browser_capture import guard


def stabilize_latest(page):
    """Keep the public scrolling panel readable without changing its actions.

    GePNIC animates the tbody inside a fixed-height, overflow-hidden wrapper.
    Off-panel rows cannot receive an ordinary Playwright click. Expand only
    that presentation container; leave dialogs and verification controls alone.
    """
    page.add_style_tag(content='''
        #home-table .scrolling-container tbody { animation: none !important; transform: none !important; }
        #home-table .scrolling-container, #home-table .scrolling-container > .v-table__wrapper,
        #home-table div:has(> .scrolling-container),
        #home-table .v-card-text:has(.scrolling-container), #home-table .v-card:has(.scrolling-container) {
            height: auto !important; min-height: 0 !important;
            max-height: none !important; overflow: visible !important;
        }
    ''')


def dismiss_tour(page):
    # The current GePNIC tour makes main inert and inherits pointer-events:none.
    # Its close button has no accessible name; the visible icon identifies it.
    # Never remove inert/classes or force a click through a blocking dialog.
    if page.locator('body.tour-active').count():
        card=page.locator('.tour-card')
        card.wait_for(state='visible',timeout=8000)
        close=card.get_by_role('button').filter(has=page.locator('.dialog-close'))
        close.wait_for(state='visible',timeout=8000)
        close.click()
    skip = page.get_by_role('button',name=re.compile('^skip$',re.I))
    if skip.count() and skip.first.is_visible():
        skip.first.click()
        yes=page.get_by_role('button',name='Yes',exact=True)
        if yes.count() and yes.first.is_visible(): yes.first.click()
    page.locator('body:not(.tour-active)').wait_for(state='attached',timeout=8000)


def capture(source_id, *, runtime_factory=None):
    key=portals.canonical(source_id)
    config=portals.PORTALS[key]
    if not config['public_latest']:
        from .gem_connector import collect
        return collect()
    from playwright.sync_api import sync_playwright
    client=source_fetch.Client(config['url'])
    client.check_policy(config['url'])
    totals={'state':'partial','pages':0,'imported':0,'review_required':0,'out_of_scope':0,
            'detail':'Public latest-page sample only. Full search and portal document downloads require separate verification; coverage is incomplete.'}
    root=Path(os.environ.get('TENDERGURU_BROWSER_SESSIONS','/data/browser-sessions'))/key/'public-latest'
    root.mkdir(parents=True,exist_ok=True,mode=0o700)
    with (runtime_factory or sync_playwright)() as runtime:
        context=runtime.chromium.launch_persistent_context(str(root),headless=True,
                    executable_path=os.environ.get('TENDERGURU_CHROMIUM') or None,
                    args=['--disable-dev-shm-usage'],accept_downloads=False)
        try:
            policy_errors=[]
            def intercept(route):
                if route.request.resource_type in {'image','font','media'}:
                    route.abort();return
                try:
                    client.validate(route.request.url)
                    if route.request.is_navigation_request() or route.request.resource_type in {'xhr','fetch'}:
                        client.check_policy(route.request.url)
                except (ValueError,OSError) as error:
                    policy_errors.append(error);route.abort()
                else: route.continue_()
            context.route('**/*',intercept)
            page=context.new_page();page.set_default_timeout(12000)
            def home():
                client.throttle()
                page.goto(config['url'],wait_until='domcontentloaded',timeout=30000)
                guard(page.content().encode(),page.url,client)
                dismiss_tour(page)
                try:
                    page.get_by_role('rowheader').first.wait_for(state='visible',timeout=20000)
                except Exception:
                    guard(page.content().encode(),page.url,client)
                    if policy_errors: raise policy_errors[-1]
                    raise
                guard(page.content().encode(),page.url,client)
                dismiss_tour(page)
                stabilize_latest(page)
            home()
            # The published latest-tender panel has ten entries. Do not confuse
            # this bounded sample with a complete active-search result.
            limit=max(1,min(10,int(os.environ.get('TENDERGURU_PORTAL_DETAIL_LIMIT','10'))))
            titles=page.get_by_role('rowheader').all_text_contents()[:limit]
            for index,title in enumerate(titles):
                if index: home()
                client.throttle()
                dismiss_tour(page)
                page.get_by_role('rowheader',name=title.strip(),exact=True).first.click()
                page.get_by_text(re.compile(r'^Tender ID\s*:')).first.wait_for(state='visible')
                guard(page.content().encode(),page.url,client)
                dismiss_tour(page)
                expand=page.get_by_role('button',name='Expand All',exact=True)
                expand.wait_for(state='visible');expand.click()
                page.get_by_text('Published Date',exact=True).first.wait_for(state='visible')
                content=page.content().encode()
                guard(content,page.url,client)
                result=portals.parse_capture(key,content,page.url,method='public_latest_browser')
                totals['pages']+=1
                for field in ('imported','review_required','out_of_scope'): totals[field]+=result[field]
            return totals
        finally:
            context.close()


def collect(source_id):
    if not portals.PORTALS[portals.canonical(source_id)]['public_latest']:
        try: return capture(source_id)
        except Exception as error:
            return {'state':getattr(error,'state','fetch_error'),'pages':0,'detail':type(error).__name__+': '+str(error)[:300]}
    from .browser_capture import run_capture
    try:
        result=run_capture([sys.executable,'-m','services.api.portal_worker',source_id],timeout=300)
        data=json.loads(result.stdout.splitlines()[-1])
    except (ValueError,IndexError,subprocess.TimeoutExpired) as error:
        return {'state':'browser_error','pages':0,'detail':str(error)[:300]}
    return data


if __name__=='__main__':
    catalog.initialize()
    try:
        print(json.dumps(capture(sys.argv[1])))
    except Exception as error:
        print(json.dumps({'state':getattr(error,'state','browser_error'),'pages':0,'detail':type(error).__name__+': '+str(error)[:300]}))
        sys.exit(1)
