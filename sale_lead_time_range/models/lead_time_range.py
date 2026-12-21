# Copyright 2024 ForgeFlow S.L. (http://www.forgeflow.com)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from dateutil.relativedelta import relativedelta


def lead_time_range_to_days(value, range_type, start_date):
    """Return the days of a lead time given as a value and a unit, counted
    from start_date. The fraction of a month or a year is counted on the
    length of the month or year that follows the whole ones."""
    if not value:
        return 0.0
    if range_type == "weeks":
        return value * 7
    if range_type not in ("months", "years"):
        return value
    whole = int(value)
    whole_end = start_date + relativedelta(**{range_type: whole})
    next_end = whole_end + relativedelta(**{range_type: 1})
    return (whole_end - start_date).days + (value - whole) * (next_end - whole_end).days
