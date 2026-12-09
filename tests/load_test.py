"""Simple load test: many concurrent readers against a running server, with latency percentiles and an error rate.

    python tests/load_test.py [BASE_URL] [--users 20] [--seconds 15] [--max-p95-ms 800] [--max-errors 0.01]

Each simulated visitor loops over a realistic read mix (home page, search, filters, analytics, a tender page, CSV).
Run it against a copy with TENDERGURU_RATE_LIMIT=off; against the live site the rate limiter (by design) answers 429
once one address goes over its limit, which this script counts separately and does not treat as a server error.
Exit code is 1 if the 95th percentile or the error rate exceeds the limits, so it can gate a release.
"""
import argparse
import json
import statistics
import sys
import threading
import time
import urllib.error
import urllib.request

MIX = ['/', '/api/tenders', '/api/tenders?q=road', '/api/tenders?status=Open&sort=latest', '/api/tenders?district=Bankura',
       '/api/analytics', '/api/budget', '/api/metadata', '/api/tenders.csv?status=Open', '/analytics', '/assets/app.js']


def fetch(url):
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(url, timeout=30) as response:
            response.read()
            return response.status, (time.perf_counter() - started) * 1000
    except urllib.error.HTTPError as error:
        return error.code, (time.perf_counter() - started) * 1000
    except OSError:
        return 0, (time.perf_counter() - started) * 1000


def worker(base, deadline, offset, results, lock):
    index = offset
    while time.time() < deadline:
        path = MIX[index % len(MIX)]
        index += 1
        status, millis = fetch(base + path)
        with lock:
            results.append((path, status, millis))


def percentile(values, share):
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(len(ordered) * share))] if ordered else 0.0


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('base', nargs='?', default='http://127.0.0.1:8765')
    parser.add_argument('--users', type=int, default=20)
    parser.add_argument('--seconds', type=float, default=15)
    parser.add_argument('--max-p95-ms', type=float, default=800)
    parser.add_argument('--max-errors', type=float, default=0.01)
    options = parser.parse_args(argv)
    base = options.base.rstrip('/')
    results, lock = [], threading.Lock()
    deadline = time.time() + options.seconds
    started = time.time()
    threads = [threading.Thread(target=worker, args=(base, deadline, number, results, lock)) for number in range(options.users)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    elapsed = time.time() - started
    total = len(results)
    limited = sum(1 for _, status, _ in results if status == 429)
    errors = sum(1 for _, status, _ in results if status == 0 or status >= 500 or (status >= 400 and status != 429))
    times = [millis for _, status, millis in results if status == 200]
    report = {'requests': total, 'per_second': round(total / elapsed, 1), 'users': options.users, 'seconds': round(elapsed, 1),
              'ok': len(times), 'rate_limited': limited, 'errors': errors,
              'error_rate': round(errors / total, 4) if total else 1.0,
              'ms': {'median': round(statistics.median(times), 1) if times else 0, 'p95': round(percentile(times, 0.95), 1),
                     'p99': round(percentile(times, 0.99), 1), 'max': round(max(times), 1) if times else 0}}
    slowest = {}
    for path, status, millis in results:
        if status == 200:
            slowest.setdefault(path, []).append(millis)
    report['by_path_p95_ms'] = {path: round(percentile(values, 0.95), 1) for path, values in sorted(slowest.items())}
    print(json.dumps(report, indent=2))
    failed = not total or report['error_rate'] > options.max_errors or report['ms']['p95'] > options.max_p95_ms
    print('LOAD TEST ' + ('FAILED' if failed else 'passed'))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
