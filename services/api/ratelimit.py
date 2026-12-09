"""Technical rate limits (abuse protection, not monetisation).

A sliding window per client and per class of request, held in memory. One server process serves the site, so a shared
store is not needed; a restart simply forgets the windows. Behind the load balancer every request arrives from the
balancer's address, so the client is the last X-Forwarded-For entry: that is the one the balancer itself appends and a
caller cannot forge. Set TENDERGURU_RATE_LIMIT=off to disable (tests, local use).
"""
import os
import time
from collections import defaultdict, deque

# class -> (requests, seconds)
LIMITS = {
    'auth': (10, 300),      # sign-up and log-in: slows password guessing and account spraying
    'ai': (30, 60),         # anything that can spend on Claude
    'write': (120, 60),     # other changes
    'read': (600, 60),
}
AI_PATHS = ('/api/assistant', '/api/chat', '/ai-analysis', '/api/admin/ai', '/api/admin/document-reading',
            '/api/admin/classification')

_windows = defaultdict(deque)


def enabled():
    return os.environ.get('TENDERGURU_RATE_LIMIT', 'on').lower() != 'off'


def client(request):
    forwarded = request.headers.get('x-forwarded-for', '')
    if forwarded:
        return forwarded.split(',')[-1].strip()
    return request.client.host if request.client else 'unknown'


def kind(request):
    path = request.url.path
    if (path.startswith('/api/session') or path.startswith('/api/account/')) and request.method == 'POST':
        return 'auth'
    if not path.startswith('/api/'):
        return None
    if request.method == 'POST' and any(part in path for part in AI_PATHS):
        return 'ai'
    return 'read' if request.method in {'GET', 'HEAD'} else 'write'


def check(request, now=None):
    """Return None if allowed, else the number of seconds to wait."""
    if not enabled():
        return None
    label = kind(request)
    if label is None or request.url.path == '/api/health':
        return None
    limit, seconds = LIMITS[label]
    now = time.monotonic() if now is None else now
    window = _windows[(client(request), label)]
    while window and window[0] <= now - seconds:
        window.popleft()
    if len(window) >= limit:
        return max(1, int(window[0] + seconds - now) + 1)
    window.append(now)
    if len(_windows) > 50_000:  # bound memory under a flood of distinct addresses
        for key in [k for k, w in _windows.items() if not w or w[-1] <= now - 300][:10_000]:
            _windows.pop(key, None)
    return None


def reset():
    _windows.clear()
