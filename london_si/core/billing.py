"""One single way to count billable periods, used by the cost estimate AND the invoices.
Rule: every started week / month is billed; the departure day alone does not start a period."""
import calendar
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal


def add_months(day, n):
    year, month = divmod(day.month - 1 + n, 12)
    year, month = day.year + year, month + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def periods(start, end, frequency):
    """[(period_start, period_end), ...] covering the stay."""
    def nth(i):
        return start + timedelta(weeks=i) if frequency == "weekly" else add_months(start, i)

    result, i = [], 0
    while nth(i) < end:
        result.append((nth(i), min(nth(i + 1) - timedelta(days=1), end)))
        i += 1
    return result


def convert(amount, source, target):
    """Convert a weekly amount to monthly (x 52 / 12) or the reverse."""
    if source != target:
        factor = Decimal(52) / Decimal(12)
        amount = amount * factor if target == "monthly" else amount / factor
    return Decimal(amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
