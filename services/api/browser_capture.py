"""Ordinary browser rendering for configured public sources; no stealth or CAPTCHA solving."""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
from urllib.parse import urlsplit

from . import engine, source_fetch
from .source_access import requires_human_verification


def validate_profile(profile):
    if profile.get('mode') not in {'http', 'auto', 'playwright', 'seleniumbase'}:
        raise ValueError('Choose http, auto, playwright or seleniumbase')
    actions = profile.get('actions', [])
    if len(actions) > 10:
        raise ValueError('At most ten source-specific filter actions are allowed')
    for action in actions:
        if action.get('kind') not in {'fill', 'select', 'click'} or not isinstance(action.get('selector'), str) or len(action['selector']) > 300:
            raise ValueError('Invalid source navigation action')
        if any(word in action['selector'].lower() for word in ('captcha', 'password', 'recaptcha', 'hcaptcha', 'turnstile')):
            raise ValueError('Verification and credential controls cannot be automated')
    return {'mode': profile['mode'], 'actions': actions}


def guard(content, url, client):
    client.validate(url)
    if requires_human_verification(content, {}):
        raise source_fetch.AccessError('human_verification', 'Administrator verification is required; browser extraction paused')
    if len(content) > getattr(client, 'max_bytes', source_fetch.MAX_BYTES):
        raise ValueError('Rendered page exceeds size limit')


def capture(source_id, url, mode, profile, *, session_root=None):
    source = engine.source(source_id)
    if source.get('access_state'):
        raise source_fetch.AccessError(source['access_state'], source.get('access_note', 'Source is restricted'))
    seed = source_fetch.seeds(source)
    if not seed:
        raise ValueError('Source has no verified or candidate URL')
    client = source_fetch.Client(seed[0], max_bytes=source.get('max_listing_bytes', source_fetch.MAX_BYTES))
    client.validate(url)
    client.check_policy(url)
    root = Path(session_root or os.environ.get('TENDERGURU_BROWSER_SESSIONS', '/data/browser-sessions'))
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    session = root / source_id
    session.mkdir(exist_ok=True, mode=0o700)
    if mode == 'playwright':
        from playwright.sync_api import sync_playwright
        with sync_playwright() as runtime:
            context = runtime.chromium.launch_persistent_context(str(session / 'playwright'), headless=True,
                         executable_path=os.environ.get('TENDERGURU_CHROMIUM') or None,
                         args=['--disable-dev-shm-usage'], accept_downloads=False)
            try:
                def intercept(route):
                    if route.request.resource_type in {'image', 'media', 'font'}:
                        route.abort()
                        return
                    request_url = route.request.url
                    if request_url.startswith(('data:', 'blob:', 'about:')):
                        route.continue_()
                        return
                    try:
                        client.validate(request_url)
                        if route.request.is_navigation_request():
                            client.check_policy(request_url)
                    except (ValueError, OSError):
                        route.abort()
                    else:
                        route.continue_()
                context.route('**/*', intercept)
                page = context.new_page()
                page.set_default_timeout(15000)
                page.goto(url, wait_until='domcontentloaded', timeout=30000)
                page.wait_for_function('document.readyState === "complete"', timeout=15000)
                for action in profile.get('actions', []):
                    guard(page.content().encode(), page.url, client)
                    client.throttle()
                    target = page.locator(action['selector'])
                    if action['kind'] == 'fill': target.fill(action.get('value', ''))
                    elif action['kind'] == 'select': target.select_option(action.get('value', ''))
                    else: target.click()
                content, final = page.content().encode(), page.url
                guard(content, final, client)
                return content, final, 'text/html'
            finally:
                context.close()
    if mode == 'seleniumbase':
        from seleniumbase import Driver
        driver = Driver(browser='chrome', headless=True, uc=False, block_images=True,
                        driver_version='keep',
                        chromium_arg='--remote-debugging-pipe',
                        binary_location=os.environ.get('TENDERGURU_CHROMIUM') or None,
                        user_data_dir=str(session / 'seleniumbase'))
        try:
            driver.set_page_load_timeout(30)
            driver.get(url)
            from selenium.webdriver.common.by import By
            from selenium.webdriver.support.ui import Select
            for action in profile.get('actions', []):
                guard(driver.page_source.encode(), driver.current_url, client)
                client.throttle()
                element = driver.find_element(By.CSS_SELECTOR, action['selector'])
                if action['kind'] == 'fill':
                    element.clear(); element.send_keys(action.get('value', ''))
                elif action['kind'] == 'select': Select(element).select_by_value(action.get('value', ''))
                else: element.click()
            content, final = driver.page_source.encode(), driver.current_url
            guard(content, final, client)
            return content, final, 'text/html'
        finally:
            driver.quit()
    raise ValueError('Unsupported browser engine')


def run_capture(arguments, timeout=90):
    process = subprocess.Popen(arguments, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    try:
        stdout, stderr = process.communicate(timeout=timeout)
        return subprocess.CompletedProcess(arguments, process.returncode, stdout, stderr)
    except BaseException:
        try:
            os.killpg(process.pid, signal.SIGTERM)
            process.communicate(timeout=3)
        except (ProcessLookupError, subprocess.TimeoutExpired):
            try: os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError: pass
            process.communicate()
        raise


def isolated_capture(source_id, url, profile):
    mode = profile['mode']
    engines = ['playwright', 'seleniumbase'] if mode == 'auto' else [mode]
    last = None
    for selected in engines:
        try:
            result = run_capture([sys.executable, '-m', 'services.api.browser_capture', source_id, url, selected])
        except subprocess.TimeoutExpired:
            last = 'Browser exceeded its 90-second capture budget'
            continue
        try:
            data = json.loads(result.stdout.splitlines()[-1])
        except (ValueError, UnicodeDecodeError, IndexError):
            last = 'Browser process failed; inspect worker logs'
            continue
        if data.get('state') and data['state'] != 'browser_error':
            raise source_fetch.AccessError(data['state'], data['error'])
        if data.get('error'):
            last = data['error']; continue
        return data['html'].encode(), data['url'], 'text/html'
    raise source_fetch.AccessError('browser_error', last or 'No browser engine is available')


class HybridClient(source_fetch.Client):
    def __init__(self, source, profile):
        super().__init__(source_fetch.seeds(source)[0], max_bytes=source.get('max_listing_bytes', source_fetch.MAX_BYTES))
        self.source_id, self.profile = source['id'], profile

    def get(self, url):
        if self.profile['mode'] in {'playwright', 'seleniumbase'}:
            return isolated_capture(self.source_id, url, self.profile)
        result = super().get(url)
        if self.profile['mode'] == 'auto':
            content = result[0].lower()
            pages, documents = source_fetch.links_and_documents(result[0], result[1], {})
            if b'<script' in content and not documents and not pages:
                return isolated_capture(self.source_id, url, self.profile)
        return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('source_id'); parser.add_argument('url'); parser.add_argument('mode')
    args = parser.parse_args()
    try:
        content, url, _ = capture(args.source_id, args.url, args.mode, engine.profile(args.source_id))
        print(json.dumps({'html': content.decode(errors='replace'), 'url': url}))
    except Exception as error:
        print(json.dumps({'error': str(error)[:300], 'state': getattr(error, 'state', 'browser_error')}))


if __name__ == '__main__': main()
