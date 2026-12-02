"""Daily primary-market estimates and matched-source error statistics."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from statistics import mean


@dataclass(frozen=True)
class Units:
    instrument: str
    session: date
    currency: str
    outstanding: int


@dataclass(frozen=True)
class Split:
    instrument: str
    effective: date
    multiplier: Fraction


def estimate(prior, current, prior_session, nav, nav_session, currency, *, split=None, event_unresolved=False):
    """Use dated observations for the same share class and an exact corporate-action factor."""
    if (event_unresolved or prior.session != prior_session or prior_session >= current.session
            or prior.instrument != current.instrument or prior.currency != current.currency
            or current.currency != currency or nav_session != current.session
            or type(prior.outstanding) is not int or type(current.outstanding) is not int
            or prior.outstanding <= 0 or current.outstanding <= 0):
        return None
    try:
        value = Decimal(str(nav))
    except InvalidOperation:
        return None
    if not value.is_finite() or value <= 0:
        return None
    opening = Fraction(prior.outstanding)
    if split:
        if (split.instrument != current.instrument or split.effective != current.session
                or type(split.multiplier) is not Fraction or split.multiplier <= 0):
            return None
        opening *= split.multiplier
    # A nonintegral adjusted share count requires a separately reported
    # cash-in-lieu or fractional-share reconciliation.
    if opening.denominator != 1:
        return None
    change = current.outstanding - opening.numerator
    amount = round(value * change, 2)
    return {'prior_units_adjusted': opening.numerator, 'net_units': change, 'amount': float(amount)}


def matched_errors(estimates, external):
    """Compare only the same share class, local currency and daily session."""
    pairs = []
    for key, amount in estimates.items():
        if key in external:
            reference = external[key]
            pairs.append((key, amount, reference))
    metrics = {}
    for currency in sorted({key[2] for key, _, _ in pairs}):
        batch = [(value, reference) for key, value, reference in pairs if key[2] == currency]
        errors = [value - reference for value, reference in batch]
        metrics[currency] = {'pairs': len(batch), 'mean_error': mean(errors),
                             'mean_absolute_error': mean(map(abs, errors)),
                             'same_direction': sum((a > 0) - (a < 0) == (b > 0) - (b < 0) for a, b in batch)}
    return {'pairs': len(pairs), 'by_currency': metrics}
