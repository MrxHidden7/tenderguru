"""Run district connectors and registered-source discovery every 60 minutes."""
import argparse
import fcntl
import os
from pathlib import Path
import subprocess
import sys
import time

from . import catalog, source_fetch


def once():
    database = Path(os.environ.get('TENDERGURU_DB', str(catalog.ROOT / 'tenderguru.sqlite3')))
    with database.with_suffix('.source-sync.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print('A source collection pass is already running; skipping this launch.', flush=True)
            return
        catalog.initialize()
        # A failed district never prevents discovery of the remaining registry.
        subprocess.run([sys.executable, '-u', '-m', 'services.api.district_sources'], check=False)
        source_fetch.run()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--hourly', action='store_true')
    args = parser.parse_args()
    while True:
        started = time.monotonic()
        try:
            once()
        except Exception as error:
            print(type(error).__name__ + ': ' + str(error), flush=True)
            if not args.hourly:
                raise
        if not args.hourly:
            break
        time.sleep(max(0, 3600 - (time.monotonic() - started)))


if __name__ == '__main__':
    main()
