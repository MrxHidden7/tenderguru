"""Grant or remove operator access for a registered local account."""
import argparse

from .catalog import connect, initialize


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['grant', 'revoke'])
    parser.add_argument('email')
    options = parser.parse_args()
    initialize()
    with connect() as db:
        account = db.execute('SELECT id FROM users WHERE email=?', (options.email.strip().casefold(),)).fetchone()
        if not account:
            parser.error('Create the local account first.')
        if options.action == 'grant':
            db.execute('INSERT OR IGNORE INTO admins VALUES (?)', account)
        else:
            db.execute('DELETE FROM admins WHERE user_id=?', account)
    print('Operator access updated.')


if __name__ == '__main__':
    main()
