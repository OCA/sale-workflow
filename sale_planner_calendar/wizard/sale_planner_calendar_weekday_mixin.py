# Copyright 2026 Tecnativa - Carlos Dauden
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields, models
from odoo.osv import expression

WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


class SalePlannerCalendarWeekdayMixin(models.AbstractModel):
    """Weekdays to filter the planner recurrences, chosen with the weekday
    buttons of the event form (`calendar_week_days` widget).
    """

    _name = "sale.planner.calendar.weekday.mixin"
    _description = "Sale planner calendar weekday filter"

    mon = fields.Boolean()
    tue = fields.Boolean()
    wed = fields.Boolean()
    thu = fields.Boolean()
    fri = fields.Boolean()
    sat = fields.Boolean()
    sun = fields.Boolean()

    def _get_weekday_domain(self):
        """Events whose recurrence repeats on any of the chosen weekdays."""
        days = [day for day in WEEKDAYS if self[day]]
        if not days:
            return []
        return expression.OR([[(f"recurrence_id.{day}", "=", True)] for day in days])
