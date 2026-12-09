"""Operator tasks for registered local accounts.

    python -m services.api.operator grant EMAIL        give operator (admin) access
    python -m services.api.operator revoke EMAIL       remove it
    python -m services.api.operator reset-link EMAIL   print a one-hour password reset link to hand to the user
                                                       (for when outgoing mail is not set up)
"""
import argparse
import os

from . import accounts
from .catalog import connect, initialize


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('action', choices=['grant', 'revoke', 'reset-link'])
    parser.add_argument('email')
    options = parser.parse_args()
    initialize()
    with connect() as db:
        account = db.execute('SELECT id FROM users WHERE email=?', (options.email.strip().casefold(),)).fetchone()
        if not account:
            parser.error('Create the local account first.')
        if options.action == 'reset-link':
            base = os.environ.get('TENDERGURU_ORIGIN', 'http://localhost:8000').rstrip('/')
            print(f'{base}/?reset={accounts.issue(db, account[0], accounts.RESET)}')
            return
        if options.action == 'grant':
            db.execute('INSERT OR IGNORE INTO admins VALUES (?)', account)
        else:
            db.execute('DELETE FROM admins WHERE user_id=?', account)
    print('Operator access updated.')


if __name__ == '__main__':
    main()
