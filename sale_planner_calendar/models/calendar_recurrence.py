# Copyright 2026 Tecnativa - Carlos Dauden
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
import re
from datetime import datetime, timedelta
from itertools import takewhile

import pytz
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models

# A change of these values starts the cycle again in the changed event
CYCLE_FIELDS = {
    "advanced_cycle",
    "cycle_number",
    "cycle_skip",
    "rrule_type",
    "interval",
}


class CalendarRecurrence(models.Model):
    _inherit = "calendar.recurrence"

    advanced_cycle = fields.Boolean(
        help="Repeat the rule only in some periods: the events of 'Cycle periods' "
        "periods (weeks for a weekly rule) are kept, then the events of "
        "'Skipped periods' periods are skipped, and so on.",
    )
    cycle_number = fields.Integer(string="Cycle periods")
    cycle_skip = fields.Integer(string="Skipped periods")
    cycle_anchor_date = fields.Date(
        help="First day of the period where the cycle starts. Kept when the "
        "recurrence is split, so the following recurrence goes on with the "
        "same cycle.",
    )
    unsubscribe_date = fields.Date(
        help="The salesperson of the recurrence is unsubscribed from the "
        "customer documents on this date.",
    )

    def _is_sale_planner_window(self):
        """Planner recurrences without end date or with an end date only have
        the visits of the months ahead of the company setting, the monthly cron
        creates the next ones.
        """
        return self.end_type in ("forever", "end_date") and bool(
            self.base_event_id.target_partner_id
        )

    def _get_sale_planner_horizon(self):
        """Last day with visits of a planner recurrence: the end of the month
        as many months ahead as the company setting says, or its first visit if
        it starts later, and never after its end date.
        """
        self.ensure_one()
        horizon = fields.Date.context_today(self) + relativedelta(
            months=self.env.company.sale_planner_forward_months, day=31
        )
        # Visits further ahead, e.g. to split the recurrence after them
        horizon = max(horizon, self.env.context.get("sale_planner_horizon") or horizon)
        event = self.base_event_id
        if event:
            horizon = max(
                horizon,
                self._get_cycle_local_date(
                    event.start_date if event.allday else event.start
                ),
            )
        if self.end_type == "end_date" and self.until:
            horizon = min(horizon, self.until)
        return horizon

    def _has_advanced_cycle(self):
        self.ensure_one()
        return self.advanced_cycle and self.cycle_number > 0 and self.cycle_skip > 0

    def _get_cycle_local_date(self, dt):
        """Local date of an occurrence (naive UTC datetime or date)."""
        if not isinstance(dt, datetime):
            return dt
        if self._is_allday():
            return dt.date()
        return pytz.utc.localize(dt).astimezone(self._get_timezone()).date()

    def _get_cycle_period_start(self, day):
        """First day of the rule period of a local date, the same for every
        user (core _get_start_of_period takes the week start of the user
        language).
        """
        if self.rrule_type == "weekly":
            return day - timedelta(days=day.weekday())
        if self.rrule_type == "monthly":
            return day + relativedelta(day=1)
        if self.rrule_type == "yearly":
            return day + relativedelta(month=1, day=1)
        return day

    def _get_cycle_period_index(self, day):
        """Number of rule periods (weeks, months...) from the anchor to a local
        date, in steps of the rule interval.
        """
        anchor = self.cycle_anchor_date
        start = self._get_cycle_period_start(day)
        if self.rrule_type == "weekly":
            periods = (start - anchor).days // 7
        elif self.rrule_type == "monthly":
            periods = (start.year - anchor.year) * 12 + start.month - anchor.month
        elif self.rrule_type == "yearly":
            periods = start.year - anchor.year
        else:
            periods = (start - anchor).days
        return periods // max(self.interval, 1)

    def _is_in_cycle(self, dt, day=None):
        """`day` is the local date of `dt`, when it is known already."""
        index = self._get_cycle_period_index(day or self._get_cycle_local_date(dt))
        return index % (self.cycle_number + self.cycle_skip) < self.cycle_number

    def _rrule_serialize(self):
        """Core writes the 720 events it creates for a recurrence without end
        date as COUNT=720 in the rule, which is read back as a number of
        repetitions. Planner recurrences keep no end date.
        """
        rule = super()._rrule_serialize()
        if self.end_type == "forever" and self.base_event_id.target_partner_id:
            rule = re.sub(r";COUNT=\d+", "", rule)
        return rule

    def _get_occurrences(self, dtstart):
        """Leave out the occurrences of the skipped periods of the cycle, and
        the ones after the months ahead of the company setting in the planner
        recurrences (core creates 720 of them without end date, and every one
        up to the end date). Every core computation of the recurrence goes
        through here: the events created, the ones kept or detached when the
        rule is applied again and the outliers.
        """
        occurrences = super()._get_occurrences(dtstart)
        # Once per recurrence, core _is_allday() reads every event
        allday = self._is_allday()
        tz = self._get_timezone()

        def local_date(dt):
            if not isinstance(dt, datetime):
                return dt
            if allday:
                return dt.date()
            return pytz.utc.localize(dt).astimezone(tz).date()

        if self._has_advanced_cycle() and self.cycle_anchor_date:
            occurrences = (
                dt for dt in occurrences if self._is_in_cycle(dt, local_date(dt))
            )
        if self._is_sale_planner_window():
            horizon = self._get_sale_planner_horizon()
            occurrences = takewhile(lambda dt: local_date(dt) <= horizon, occurrences)
        return occurrences

    def _set_cycle_anchor_date(self):
        """Start the cycle in the period of the base event."""
        for recurrence in self:
            event = recurrence.base_event_id
            recurrence.cycle_anchor_date = recurrence._get_cycle_period_start(
                recurrence._get_cycle_local_date(
                    event.start_date if event.allday else event.start
                )
            )

    @api.model_create_multi
    def create(self, vals_list):
        """A recurrence split from another one keeps its anchor (copied), so
        the cycle goes on. The base event is an occurrence of the rule: the
        cycle starts in its period when there is no anchor, or when the base
        event would be skipped with the copied one (core would detach it).
        """
        recurrences = super().create(
            [self._get_end_type_values(vals) for vals in vals_list]
        )
        recurrences.filtered(
            lambda r: (
                r.advanced_cycle
                and r.base_event_id
                and (
                    not r.cycle_anchor_date
                    or (
                        r._has_advanced_cycle()
                        and not r._is_in_cycle(
                            r.base_event_id.start_date
                            if r.base_event_id.allday
                            else r.base_event_id.start
                        )
                    )
                )
            )
        )._set_cycle_anchor_date()
        return recurrences

    def write(self, vals):
        return super().write(self._get_end_type_values(vals))

    @api.model
    def _get_end_type_values(self, vals):
        """Core keeps the end date of a recurrence set to repeat forever (e.g.
        when the end date is removed from its first event), and the monthly
        cron would no longer create its visits after that date.
        """
        if vals.get("end_type") == "forever":
            return {**vals, "until": False}
        return vals

    @api.model
    def _get_cycle_reset_values(self, recurrence_values):
        """Recurrence values that start the cycle again in the base event of
        the new recurrence when they change it.
        """
        if CYCLE_FIELDS & set(recurrence_values or {}):
            return {**recurrence_values, "cycle_anchor_date": False}
        return recurrence_values

    def _split_from(self, event, recurrence_values=None):
        return super()._split_from(
            event, self._get_cycle_reset_values(recurrence_values)
        )

    def _stop_at(self, event):
        """Core ends the recurrence at the start of the period (week or month)
        of the event, so the occurrences of that period before the event are
        left out of the rule and dropped the next time the rule is applied
        (e.g. the Wednesday visit when splitting on Friday). Planner
        recurrences end the day before the event instead.
        """
        detached_events = super()._stop_at(event)
        if self.exists() and self.calendar_event_ids.target_partner_id:
            start = event.start_date if event.allday else event.start
            self.until = self._get_cycle_local_date(start) - timedelta(days=1)
        return detached_events

    def _sale_planner_extend_until(self):
        """Create the visits after the last one, from today on, up to the
        months ahead of the company setting or the end date.

        Rewriting the whole recurrence (recurrence_update="all_events") would
        archive and recreate every event, losing their sale orders and visit
        results, and core _apply_recurrence() detaches every existing event
        whose time no longer matches the rule (e.g. hour changed on one visit).
        """
        event_vals = []
        recurrences = self.filtered(lambda r: r._is_sale_planner_window())
        # Archived events still in the recurrence were deleted by the user,
        # they are not created again
        last_starts = dict(
            self.env["calendar.event"]
            .with_context(active_test=False)
            ._read_group(
                [("recurrence_id", "in", recurrences.ids)],
                ["recurrence_id"],
                ["start:max"],
            )
        )
        today = fields.Date.context_today(self)
        for recurrence in recurrences:
            start_date = max(
                recurrence._get_cycle_local_date(last_starts[recurrence])
                + timedelta(days=1),
                today,
            )
            end_date = recurrence._get_sale_planner_horizon()
            if start_date > end_date:
                continue
            event = recurrence.base_event_id
            tz = recurrence._get_timezone()
            ranges = {
                (start, stop)
                for start, stop in recurrence._range_calculation(
                    event, event.stop - event.start
                )
                if start_date
                <= pytz.utc.localize(start).astimezone(tz).date()
                <= end_date
            }
            if not ranges:
                continue
            _synced_events, ranges = recurrence._reconcile_events(ranges)
            [base_values] = event.copy_data()
            event_vals += [
                dict(
                    base_values,
                    start=start,
                    stop=stop,
                    recurrence_id=recurrence.id,
                    follow_recurrence=True,
                )
                for start, stop in ranges
            ]
        return (
            self.env["calendar.event"]
            .with_context(no_mail_to_attendees=True, mail_create_nolog=True)
            .create(event_vals)
        )
