"""Tender budget provenance rules.

Official values always win. Otherwise a budget is estimated from EMD only
when the EMD is a plain positive amount that is proportional to tender value.
All arithmetic uses Decimal.
"""
from decimal import Decimal, ROUND_HALF_UP

DEFAULT_EMD_PERCENTAGE = Decimal(2)
ESTIMATE_TOOLTIP = ('Estimated using EMD × 50, assuming EMD equals 2% of tender value. '
                    'Actual tender value may differ.')
NOT_ESTIMABLE_KINDS = {'fixed', 'capped', 'ambiguous', 'exempt'}
PROPORTIONAL_KINDS = {'unknown', 'proportional'}
CENT = Decimal('.01')


def to_decimal(value):
    """Convert a value to Decimal, rejecting negative or non-finite numbers."""
    if value is None:
        return None
    if isinstance(value, float):
        value = str(value)
    number = Decimal(str(value))
    if not number.is_finite() or number < 0:
        raise ValueError('Financial values must be finite and non-negative.')
    return number


def format_inr(amount):
    """Format an amount with Indian digit grouping, e.g. 1000000 -> ₹10,00,000."""
    if amount is None:
        return None
    number = Decimal(str(amount)).quantize(CENT, rounding=ROUND_HALF_UP)
    whole, _, fraction = f'{number:.2f}'.partition('.')
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    text = ','.join(groups + [tail])
    return '₹' + text + ('' if fraction == '00' else '.' + fraction)


def _result(label, amount=None, method=None, reason=None, **extra):
    result = {'label': label, 'amount': None if amount is None else str(amount),
              'display': format_inr(amount) if amount is not None else None,
              'method': method, 'estimated': label == 'Estimated Budget'}
    if reason:
        result['reason'] = reason
    if result['estimated']:
        result['tooltip'] = ESTIMATE_TOOLTIP if method == 'emd_x50' else (
            'Estimated as EMD ÷ the EMD percentage stated in the tender document. '
            'Actual tender value may differ.')
    result.update(extra)
    return result


def budget(official=None, emd=None, percentage=None, kind='unknown'):
    """Return the budget to display with its provenance.

    Rule order: official value, explicit EMD percentage, default EMD x 50,
    otherwise "Budget Not Disclosed" with the reason no estimate was made.
    """
    official, emd, percentage = to_decimal(official), to_decimal(emd), to_decimal(percentage)
    if percentage is not None and percentage > 100:
        raise ValueError('EMD percentage cannot exceed 100.')
    if official:
        return _result('Official Budget', official, 'official')
    if emd is None:
        return _result('Budget Not Disclosed', reason='EMD not disclosed')
    if emd == 0:
        return _result('Budget Not Disclosed', reason='EMD is zero')
    if kind in NOT_ESTIMABLE_KINDS:
        return _result('Budget Not Disclosed', reason=f'EMD is {kind}, so it is not proportional to tender value')
    if kind not in PROPORTIONAL_KINDS:
        return _result('Budget Not Disclosed', reason='EMD type is not recognised, so no estimate is made')
    if percentage == 0:
        return _result('Budget Not Disclosed', reason='EMD percentage is zero')
    if percentage is not None:
        amount = (emd * 100 / percentage).quantize(CENT, rounding=ROUND_HALF_UP)
        return _result('Estimated Budget', amount, 'emd_percentage', emd_percentage=str(percentage))
    amount = (emd * 50).quantize(CENT, rounding=ROUND_HALF_UP)
    return _result('Estimated Budget', amount, 'emd_x50', emd_percentage=str(DEFAULT_EMD_PERCENTAGE))
