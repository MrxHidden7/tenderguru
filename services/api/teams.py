"""Teams: people from one firm sharing a shortlist of tenders, with notes.

Roles: owner (everything, including members), editor (add and remove shared tenders, edit notes), viewer (read only).
A team is invisible to non-members (they get "not found", never "forbidden"), and inviting someone never reveals whether
an email address has an account.
"""
import sqlite3
from datetime import datetime, timezone

ROLES = ('owner', 'editor', 'viewer')
INVITE_ROLES = ('editor', 'viewer')
MAX_OWNED_TEAMS = 10
MAX_MEMBERS = 25
MAX_TENDERS = 300


class TeamError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status, self.message = status, message


def initialize(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS teams (id INTEGER PRIMARY KEY, name TEXT NOT NULL, created_by INTEGER NOT NULL REFERENCES users(id), created_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS team_members (team_id INTEGER NOT NULL REFERENCES teams(id) ON DELETE CASCADE,
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        role TEXT NOT NULL CHECK (role IN ('owner','editor','viewer')), added_at TEXT NOT NULL, PRIMARY KEY(team_id, user_id));
    CREATE TABLE IF NOT EXISTS team_tenders (team_id INTEGER NOT NULL REFERENCES teams(id) ON DELETE CASCADE,
        tender_id TEXT NOT NULL REFERENCES tenders(id) ON DELETE CASCADE, note TEXT NOT NULL DEFAULT '',
        added_by INTEGER REFERENCES users(id), added_at TEXT NOT NULL, PRIMARY KEY(team_id, tender_id));
    """)


def _now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def role_of(db, team_id, user_id):
    row = db.execute('SELECT role FROM team_members WHERE team_id=? AND user_id=?', (team_id, user_id)).fetchone()
    return row[0] if row else None


def need(db, team_id, user_id, allowed=ROLES):
    role = role_of(db, team_id, user_id)
    if role is None:
        raise TeamError(404, 'Team not found.')
    if role not in allowed:
        raise TeamError(403, 'Your role in this team does not allow that.')
    return role


def create(db, user_id, name):
    name = ' '.join((name or '').split())
    if not 2 <= len(name) <= 80:
        raise TeamError(422, 'A team name needs 2 to 80 characters.')
    owned = db.execute("SELECT COUNT(*) FROM team_members WHERE user_id=? AND role='owner'", (user_id,)).fetchone()[0]
    if owned >= MAX_OWNED_TEAMS:
        raise TeamError(409, f'You can own up to {MAX_OWNED_TEAMS} teams.')
    team_id = db.execute('INSERT INTO teams(name,created_by,created_at) VALUES (?,?,?)', (name, user_id, _now())).lastrowid
    db.execute('INSERT INTO team_members VALUES (?,?,?,?)', (team_id, user_id, 'owner', _now()))
    return {'id': team_id, 'name': name, 'role': 'owner'}


def mine(db, user_id):
    rows = db.execute("""SELECT t.id, t.name, m.role,
        (SELECT COUNT(*) FROM team_members WHERE team_id=t.id), (SELECT COUNT(*) FROM team_tenders WHERE team_id=t.id)
        FROM teams t JOIN team_members m ON m.team_id=t.id WHERE m.user_id=? ORDER BY t.name, t.id""", (user_id,)).fetchall()
    return [dict(zip(('id', 'name', 'role', 'members', 'tenders'), row)) for row in rows]


def members(db, team_id, user_id):
    need(db, team_id, user_id)
    rows = db.execute('SELECT u.id, u.email, m.role FROM team_members m JOIN users u ON u.id=m.user_id WHERE m.team_id=? ORDER BY m.role, u.email',
                      (team_id,)).fetchall()
    return [{'user_id': uid, 'email': email, 'role': role} for uid, email, role in rows]


def invite(db, team_id, actor, email, role):
    need(db, team_id, actor, ('owner',))
    if role not in INVITE_ROLES:
        raise TeamError(422, 'Invite someone as an editor or a viewer. Ownership is given from the member list.')
    found = db.execute('SELECT id FROM users WHERE email=?', ((email or '').strip().casefold(),)).fetchone()
    if db.execute('SELECT COUNT(*) FROM team_members WHERE team_id=?', (team_id,)).fetchone()[0] >= MAX_MEMBERS:
        raise TeamError(409, f'A team can have up to {MAX_MEMBERS} members.')
    if found:
        db.execute('INSERT OR IGNORE INTO team_members VALUES (?,?,?,?)', (team_id, found[0], role, _now()))
    # the same answer whether or not the address has an account
    return {'message': 'If that address has a TenderGuru account, the person now has access. Ask them to sign in and open Teams.'}


def _owners(db, team_id):
    return db.execute("SELECT COUNT(*) FROM team_members WHERE team_id=? AND role='owner'", (team_id,)).fetchone()[0]


def set_role(db, team_id, actor, member_id, role):
    need(db, team_id, actor, ('owner',))
    if role not in ROLES:
        raise TeamError(422, 'Role must be owner, editor or viewer.')
    current = role_of(db, team_id, member_id)
    if current is None:
        raise TeamError(404, 'That person is not in this team.')
    if current == 'owner' and role != 'owner' and _owners(db, team_id) <= 1:
        raise TeamError(409, 'A team needs at least one owner. Make someone else an owner first.')
    db.execute('UPDATE team_members SET role=? WHERE team_id=? AND user_id=?', (role, team_id, member_id))
    return {'user_id': member_id, 'role': role}


def remove_member(db, team_id, actor, member_id):
    """Owners remove anyone; anyone may remove themselves (leave)."""
    need(db, team_id, actor, ROLES if actor == member_id else ('owner',))
    current = role_of(db, team_id, member_id)
    if current is None:
        raise TeamError(404, 'That person is not in this team.')
    if current == 'owner' and _owners(db, team_id) <= 1:
        raise TeamError(409, 'The last owner cannot leave. Make someone else an owner or delete the team.')
    db.execute('DELETE FROM team_members WHERE team_id=? AND user_id=?', (team_id, member_id))
    return {'removed': True}


def delete_team(db, team_id, actor):
    need(db, team_id, actor, ('owner',))
    db.execute('DELETE FROM team_tenders WHERE team_id=?', (team_id,))
    db.execute('DELETE FROM team_members WHERE team_id=?', (team_id,))
    db.execute('DELETE FROM teams WHERE id=?', (team_id,))
    return {'deleted': True}


def share_tender(db, team_id, actor, tender_id, note=''):
    need(db, team_id, actor, ('owner', 'editor'))
    if not db.execute('SELECT 1 FROM tenders WHERE id=?', (tender_id,)).fetchone():
        raise TeamError(404, 'Tender not found.')
    note = (note or '').strip()[:500]
    existing = db.execute('SELECT 1 FROM team_tenders WHERE team_id=? AND tender_id=?', (team_id, tender_id)).fetchone()
    if not existing and db.execute('SELECT COUNT(*) FROM team_tenders WHERE team_id=?', (team_id,)).fetchone()[0] >= MAX_TENDERS:
        raise TeamError(409, f'A team shortlist holds up to {MAX_TENDERS} tenders.')
    db.execute("""INSERT INTO team_tenders(team_id,tender_id,note,added_by,added_at) VALUES (?,?,?,?,?)
        ON CONFLICT(team_id,tender_id) DO UPDATE SET note=excluded.note""", (team_id, tender_id, note, actor, _now()))
    return {'shared': True}


def unshare_tender(db, team_id, actor, tender_id):
    need(db, team_id, actor, ('owner', 'editor'))
    db.execute('DELETE FROM team_tenders WHERE team_id=? AND tender_id=?', (team_id, tender_id))
    return {'shared': False}


def shared_tenders(db, team_id, actor):
    need(db, team_id, actor)
    rows = db.execute("""SELECT t.data, s.note, u.email, s.added_at FROM team_tenders s JOIN tenders t ON t.id=s.tender_id
        LEFT JOIN users u ON u.id=s.added_by WHERE s.team_id=? ORDER BY s.added_at DESC, s.tender_id""", (team_id,)).fetchall()
    return rows


def purge_user(db, user_id):
    """Used when an account is removed: leave teams and drop teams that would be left without an owner."""
    try:
        db.execute('DELETE FROM team_members WHERE user_id=?', (user_id,))
    except sqlite3.Error:
        pass
