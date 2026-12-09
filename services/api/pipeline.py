"""Bid pipeline (stages, priority, internal deadline, private notes) and calendar.

Notes and internal deadlines belong to one user and are never part of any share
payload. Tender listings carry a closing date but no closing time, so reminders
are date-based; hour-level reminders need the submission time from the official
notice.
"""
from datetime import date, datetime, timedelta, timezone

DEFAULT_STAGES = ['Discovered', 'Bookmarked', 'Under Evaluation', 'Interested', 'Eligibility Review',
                  'Documents Preparing', 'Ready to Submit', 'Bid Submitted', 'Technical Evaluation',
                  'Financial Evaluation', 'Won', 'Lost', 'Not Participating']
LEGACY_STAGES = ['Considering', 'Preparing', 'Submitted']  # stored by the first version of the app
PRIORITIES = ['Low', 'Normal', 'High', 'Urgent']
MAX_CUSTOM_STAGES = 10
REMINDER_DAYS = [7, 3, 2, 1]
FINISHED = {'Won', 'Lost', 'Not Participating'}


def initialize_pipeline(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS custom_stages (user_id INTEGER REFERENCES users(id), name TEXT NOT NULL, position INTEGER NOT NULL, PRIMARY KEY(user_id, name));
    CREATE TABLE IF NOT EXISTS bid_meta (user_id INTEGER REFERENCES users(id), tender_id TEXT REFERENCES tenders(id),
        priority TEXT NOT NULL DEFAULT 'Normal', internal_deadline TEXT, note TEXT NOT NULL DEFAULT '', PRIMARY KEY(user_id, tender_id));
    CREATE TABLE IF NOT EXISTS bid_activity (id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id), tender_id TEXT, at TEXT NOT NULL, action TEXT NOT NULL);
    """)


def custom_stages(db, uid):
    return [name for (name,) in db.execute('SELECT name FROM custom_stages WHERE user_id=? ORDER BY position, name', (uid,))]


def allowed_stages(db, uid):
    return DEFAULT_STAGES + custom_stages(db, uid)


def log(db, uid, tender_id, action):
    db.execute('INSERT INTO bid_activity (user_id,tender_id,at,action) VALUES (?,?,?,?)',
               (uid, tender_id, datetime.now(timezone.utc).isoformat(timespec='seconds'), action))


def update_bid(db, uid, tender_id, stage=None, priority=None, internal_deadline=None, note=None,
               clear_deadline=False):
    """Create or update a user's bid record. Raises ValueError for invalid values."""
    if stage is not None and stage not in allowed_stages(db, uid) + LEGACY_STAGES:
        raise ValueError('Unknown stage.')
    if priority is not None and priority not in PRIORITIES:
        raise ValueError('Unknown priority.')
    existing = db.execute('SELECT stage FROM bids WHERE user_id=? AND tender_id=?', (uid, tender_id)).fetchone()
    if existing is None:
        db.execute('INSERT INTO bids VALUES (?,?,?)', (uid, tender_id, stage or 'Discovered'))
        log(db, uid, tender_id, 'Added to pipeline at ' + (stage or 'Discovered'))
    elif stage is not None and stage != existing[0]:
        db.execute('UPDATE bids SET stage=? WHERE user_id=? AND tender_id=?', (stage, uid, tender_id))
        log(db, uid, tender_id, f'Stage {existing[0]} to {stage}')
    db.execute('INSERT OR IGNORE INTO bid_meta (user_id,tender_id) VALUES (?,?)', (uid, tender_id))
    if priority is not None:
        db.execute('UPDATE bid_meta SET priority=? WHERE user_id=? AND tender_id=?', (priority, uid, tender_id))
        log(db, uid, tender_id, 'Priority set to ' + priority)
    if internal_deadline is not None or clear_deadline:
        value = internal_deadline.isoformat() if internal_deadline else None
        db.execute('UPDATE bid_meta SET internal_deadline=? WHERE user_id=? AND tender_id=?', (value, uid, tender_id))
        log(db, uid, tender_id, 'Internal deadline ' + (value or 'cleared'))
    if note is not None:
        db.execute('UPDATE bid_meta SET note=? WHERE user_id=? AND tender_id=?', (note, uid, tender_id))
        log(db, uid, tender_id, 'Private note updated')


def add_stage(db, uid, name):
    name = ' '.join(name.split())
    if not 1 <= len(name) <= 40:
        raise ValueError('Stage names must be 1 to 40 characters.')
    if name.casefold() in {s.casefold() for s in allowed_stages(db, uid) + LEGACY_STAGES}:
        raise ValueError('That stage already exists.')
    existing = custom_stages(db, uid)
    if len(existing) >= MAX_CUSTOM_STAGES:
        raise ValueError(f'At most {MAX_CUSTOM_STAGES} custom stages are allowed.')
    db.execute('INSERT INTO custom_stages VALUES (?,?,?)', (uid, name, len(existing)))
    return name


def remove_stage(db, uid, name):
    """Returns False if the stage is not a custom stage of this user; raises if bids use it."""
    if name not in custom_stages(db, uid):
        return False
    if db.execute('SELECT 1 FROM bids WHERE user_id=? AND stage=?', (uid, name)).fetchone():
        raise ValueError('Move the bids out of this stage before removing it.')
    db.execute('DELETE FROM custom_stages WHERE user_id=? AND name=?', (uid, name))
    return True


def board(db, uid, decorate, load):
    """Return stages in order with this user's bid cards grouped under them."""
    stages = allowed_stages(db, uid)
    rows = db.execute('SELECT t.data,b.stage,m.priority,m.internal_deadline,m.note FROM bids b '
                      'JOIN tenders t ON t.id=b.tender_id LEFT JOIN bid_meta m ON m.user_id=b.user_id AND m.tender_id=b.tender_id '
                      'WHERE b.user_id=? ORDER BY b.tender_id', (uid,)).fetchall()
    columns = {stage: [] for stage in stages}
    for data, stage, priority, internal, note in rows:
        card = {'tender': decorate(load(data)), 'stage': stage, 'priority': priority or 'Normal',
                'internal_deadline': internal, 'note': note or ''}
        columns.setdefault(stage if stage in columns else 'Legacy: ' + stage, []).append(card)
    return {'stages': list(columns), 'columns': columns, 'priorities': PRIORITIES}


def activity(db, uid, tender_id, limit=50):
    return [{'at': at, 'action': action} for at, action in db.execute(
        'SELECT at,action FROM bid_activity WHERE user_id=? AND tender_id=? ORDER BY id DESC LIMIT ?',
        (uid, tender_id, limit))]


def calendar_events(db, uid, decorate, load, start=None, end=None):
    """Events for the user's saved and pipeline tenders, with date-based reminders."""
    rows = db.execute('SELECT t.data,b.stage,m.internal_deadline FROM tenders t '
                      'LEFT JOIN bids b ON b.tender_id=t.id AND b.user_id=? '
                      'LEFT JOIN bid_meta m ON m.tender_id=t.id AND m.user_id=? '
                      'LEFT JOIN saved s ON s.tender_id=t.id AND s.user_id=? '
                      'WHERE b.user_id IS NOT NULL OR s.user_id IS NOT NULL', (uid, uid, uid)).fetchall()
    events = []
    for data, stage, internal in rows:
        tender = decorate(load(data))
        base = {'tender_id': tender['id'], 'title': tender['title'], 'stage': stage}
        events.append(base | {'type': 'listing_closes', 'date': tender['closes']})
        if tender.get('opens'):
            events.append(base | {'type': 'listing_opens', 'date': tender['opens']})
        if internal:
            events.append(base | {'type': 'internal_deadline', 'date': internal})
    events = [e for e in events if (not start or e['date'] >= start.isoformat()) and (not end or e['date'] <= end.isoformat())]
    return sorted(events, key=lambda e: (e['date'], e['type'], e['tender_id']))


def reminders(events, today):
    """Date-based reminders for closing events that are still ahead."""
    result = []
    for event in events:
        if event['type'] != 'listing_closes' or event['stage'] in FINISHED:
            continue
        closes = date.fromisoformat(event['date'])
        for days in REMINDER_DAYS:
            due = closes - timedelta(days=days)
            if due >= today:
                result.append({'tender_id': event['tender_id'], 'title': event['title'],
                               'remind_on': due.isoformat(), 'days_before': days})
    return sorted(result, key=lambda r: (r['remind_on'], r['tender_id'], r['days_before']))


def ics_escape(value):
    return (value.replace('\\', '\\\\').replace(';', '\\;').replace(',', '\\,')
            .replace('\r\n', '\n').replace('\r', '\n').replace('\n', '\\n'))


def to_ics(events):
    labels = {'listing_closes': 'Listing closes', 'listing_opens': 'Listing opens', 'internal_deadline': 'Internal deadline'}
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//TenderGuru//Pipeline//EN']
    for event in events:
        lines += ['BEGIN:VEVENT', f"UID:{ics_escape(event['tender_id'])}-{event['type']}@tenderguru",
                  'DTSTAMP:' + stamp, 'DTSTART;VALUE=DATE:' + event['date'].replace('-', ''),
                  'SUMMARY:' + ics_escape(f"{labels[event['type']]}: {event['title']}"),
                  'DESCRIPTION:' + ics_escape('Confirm the actual submission time in the official notice.'),
                  'END:VEVENT']
    return '\r\n'.join(lines + ['END:VCALENDAR', ''])
