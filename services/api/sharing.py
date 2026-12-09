"""Share messages and channel links built only from stored tender fields.

Only public tender fields are used; nothing about users, notes or sessions can
enter a share. Unavailable optional fields are omitted, never invented.
"""
from datetime import date
from urllib.parse import quote, urlparse

from .budget import format_inr

PUBLIC_FIELDS = ('title', 'department', 'district', 'reference', 'budget', 'emd', 'fee',
                 'closing', 'duration', 'link', 'official')
FORMATS = {
    'quick': ('title', 'department', 'district', 'reference', 'budget', 'closing', 'link'),
    'detailed': PUBLIC_FIELDS,
}
MAX_BULK = 20
MAX_WHATSAPP_ENCODED = 3500


def short_date(value):
    return date.fromisoformat(value).strftime('%d %b %Y').lstrip('0')


def budget_line(budget):
    if not budget or not budget.get('amount'):
        return None
    amount = budget.get('display') or format_inr(budget['amount'])
    if budget['label'] == 'Estimated Budget':
        return f'{amount} (Estimated from EMD; actual value may differ)'
    return f'{amount} (Official)'


def money_field(value):
    if value in (None, ''):
        return None
    try:
        return format_inr(value)
    except Exception:
        return None


def safe_url(value):
    parsed = urlparse(value or '')
    return value if parsed.scheme in {'http', 'https'} and parsed.netloc else None


def tender_link(base_url, tender):
    return base_url.rstrip('/') + '/tenders/' + tender['id']


def share_text(tender, base_url, fields=FORMATS['quick']):
    """Return the share message for one decorated tender."""
    chosen = [name for name in PUBLIC_FIELDS if name in fields]
    values = {
        'title': tender.get('title'), 'department': tender.get('department'),
        'district': tender.get('district'), 'reference': tender.get('reference'),
        'budget': budget_line(tender.get('budget')), 'emd': money_field(tender.get('emd')),
        'fee': money_field(tender.get('tender_fee')),
        'closing': short_date(tender['closes']) if tender.get('closes') else None,
        'duration': tender.get('duration'),
    }
    labels = [('title', 'Tender'), ('department', 'Department'), ('district', 'District'),
              ('reference', 'Reference'), ('budget', 'Budget'), ('emd', 'EMD'),
              ('fee', 'Tender Fee'), ('closing', 'Closing Date'), ('duration', 'Work Duration')]
    lines = ['TENDERGURU | TENDER OPPORTUNITY']
    lines += [f'{label}: {values[key]}' for key, label in labels if key in chosen and values[key]]
    if tender.get('status') in {'Closed', 'Cancellation notice'}:
        lines.append('Status: ' + tender['status'])
    if 'link' in chosen:
        lines += ['View Complete Tender:', tender_link(base_url, tender)]
    official = safe_url(tender.get('document'))
    if 'official' in chosen and official:
        lines += ['Official Tender:', official]
    lines.append('Shared via TenderGuru')
    return '\n'.join(lines)


def bulk_text(tenders, base_url):
    lines = [f'TENDERGURU | {len(tenders)} TENDER' + ('S' if len(tenders) != 1 else '')]
    for index, tender in enumerate(tenders, 1):
        parts = [tender['title'], tender['district'], tender['reference']]
        line = f'{index}. ' + ' | '.join(part for part in parts if part)
        amount = budget_line(tender.get('budget'))
        if amount:
            line += ' | ' + amount
        line += ' | Closes ' + short_date(tender['closes'])
        lines += [line, tender_link(base_url, tender)]
    lines.append('Shared via TenderGuru')
    return '\n'.join(lines)


def channels(text, url=None, subject='TenderGuru tender opportunity'):
    """Return share links for the channels that are web-addressable."""
    encoded = quote(text, safe='')
    links = {
        'whatsapp': 'https://wa.me/?text=' + encoded if len(encoded) <= MAX_WHATSAPP_ENCODED else None,
        'telegram': 'https://t.me/share/url?url=' + quote(url or '', safe='') + '&text=' + encoded,
        'email': 'mailto:?subject=' + quote(subject, safe='') + '&body=' + encoded,
    }
    if not url:
        links['telegram'] = 'https://t.me/share/url?text=' + encoded
    return links
