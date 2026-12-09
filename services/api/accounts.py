"""One-time account tokens (password reset, email verification) and the mail they are sent by.

Tokens are random, shown only once (in the emailed link), stored only as a hash, single-use and short-lived.
Mail goes out over SMTP when TENDERGURU_SMTP_HOST is set (for example Amazon SES SMTP credentials). Without it nothing is
sent, and an operator can still hand a link to a user: python -m services.api.operator reset-link EMAIL.
"""
import hashlib
import os
import secrets
import smtplib
import time
from email.message import EmailMessage

RESET, VERIFY = 'password-reset', 'verify-email'
LIFETIME = {RESET: 3600, VERIFY: 3 * 86400}


def initialize(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS account_tokens (digest TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
                                                   purpose TEXT NOT NULL, expires INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS email_verified (user_id INTEGER PRIMARY KEY REFERENCES users(id), at INTEGER NOT NULL);
    """)


def _digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def issue(db, user_id, purpose, now=None):
    """A new token for this user and purpose. Earlier unused tokens of the same purpose stop working."""
    now = int(now if now is not None else time.time())
    db.execute('DELETE FROM account_tokens WHERE expires<=? OR (user_id=? AND purpose=?)', (now, user_id, purpose))
    token = secrets.token_urlsafe(32)
    db.execute('INSERT INTO account_tokens VALUES (?,?,?,?)', (_digest(token), user_id, purpose, now + LIFETIME[purpose]))
    return token


def redeem(db, token, purpose, now=None):
    """The user id the token belongs to, or None. A token works once."""
    now = int(now if now is not None else time.time())
    row = db.execute('SELECT user_id FROM account_tokens WHERE digest=? AND purpose=? AND expires>?',
                     (_digest(token or ''), purpose, now)).fetchone()
    db.execute('DELETE FROM account_tokens WHERE digest=?', (_digest(token or ''),))
    return row[0] if row else None


def is_verified(db, user_id):
    return db.execute('SELECT 1 FROM email_verified WHERE user_id=?', (user_id,)).fetchone() is not None


def mark_verified(db, user_id, now=None):
    db.execute('INSERT OR REPLACE INTO email_verified VALUES (?,?)', (user_id, int(now if now is not None else time.time())))


def configured():
    return bool(os.environ.get('TENDERGURU_SMTP_HOST'))


def send(to, subject, body):
    """Send one plain-text email. Returns True if handed to the mail server, False if mail is not set up or failed."""
    if not configured():
        return False
    message = EmailMessage()
    message['From'] = os.environ.get('TENDERGURU_MAIL_FROM', 'TenderGuru <no-reply@localhost>')
    message['To'] = to
    message['Subject'] = subject
    message.set_content(body)
    try:
        with smtplib.SMTP(os.environ['TENDERGURU_SMTP_HOST'], int(os.environ.get('TENDERGURU_SMTP_PORT', '587')), timeout=15) as server:
            server.starttls()
            if os.environ.get('TENDERGURU_SMTP_USER'):
                server.login(os.environ['TENDERGURU_SMTP_USER'], os.environ.get('TENDERGURU_SMTP_PASSWORD', ''))
            server.send_message(message)
        return True
    except (OSError, smtplib.SMTPException):
        return False


def reset_email(link):
    return ('Password reset for TenderGuru',
            'Someone asked to reset the password for this TenderGuru account.\n\n'
            f'Open this link within one hour to choose a new password:\n{link}\n\n'
            'If it was not you, ignore this email: your password stays as it is.')


def verify_email(link):
    return ('Confirm your email for TenderGuru',
            f'Open this link to confirm your email address:\n{link}\n\nIf you did not create an account, ignore this email.')
