# Copyright 2026 Tecnativa - Carlos Dauden
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from dateutil.relativedelta import relativedelta
from openupgradelib import openupgrade

from odoo import fields


def _move_cycle_to_recurrence(env):
    """The cycle values were stored on every event and never applied. They are
    now recurrence values: move them to the recurrences, start each cycle in
    the period of its base event and remove the pending visits from today on
    that fall in a skipped period. The recurrences that already have their
    cycle are left as they are (databases with an earlier version of this
    migration, whose anchors may have been changed since).
    """
    env.cr.execute(
        """
        UPDATE calendar_recurrence recurrence
        SET advanced_cycle = TRUE,
            cycle_number = event.cycle_number,
            cycle_skip = event.cycle_skip
        FROM calendar_event event
        WHERE event.id = recurrence.base_event_id
            AND event.advanced_cycle
            AND recurrence.advanced_cycle IS NOT TRUE
        RETURNING recurrence.id
        """
    )
    recurrences = (
        env["calendar.recurrence"]
        .with_context(active_test=False)
        .browse([row[0] for row in env.cr.fetchall()])
    )
    recurrences._set_cycle_anchor_date()
    today = fields.Date.context_today(env.user)
    to_unlink = env["calendar.event"]
    for recurrence in recurrences.filtered(lambda r: r._has_advanced_cycle()):
        # Pending visits nobody has worked on yet
        events = recurrence.calendar_event_ids.filtered(
            lambda e, recurrence=recurrence: (
                e != recurrence.base_event_id
                and e.sale_planner_state == "pending"
                and not (
                    e.sale_ids
                    or e.payment_sheet_line_ids
                    or e.calendar_summary_id
                    or e.comment
                    or e.calendar_issue_type_id
                    or e.sale_planner_rating
                )
            )
        )
        for event in events:
            start = event.start_date if event.allday else event.start
            if recurrence._get_cycle_local_date(
                start
            ) >= today and not recurrence._is_in_cycle(start):
                to_unlink |= event
    to_unlink.with_context(no_mail_to_attendees=True, dont_notify=True).unlink()


def _dynamic_end_date_to_forever(env):
    """The recurrences with a dynamic end date, moved forward every month, are
    now recurrences without end date, whose events are created for the forward
    months. Only the running ones are changed: the earlier part of a recurrence
    split by hand kept the flag and ends before the last month of them.
    """
    min_until = fields.Date.context_today(env.user) + relativedelta(
        months=max(env.company.sale_planner_forward_months - 1, 0), day=1
    )
    env.cr.execute(
        """
        SELECT recurrence.id
        FROM calendar_recurrence recurrence
        JOIN calendar_event event ON event.id = recurrence.base_event_id
        WHERE event.is_dynamic_end_date
            AND recurrence.end_type = 'end_date'
            AND recurrence.until >= %s
        """,
        (min_until,),
    )
    recurrence_ids = [row[0] for row in env.cr.fetchall()]
    env["calendar.recurrence"].browse(recurrence_ids).write(
        {"end_type": "forever", "until": False}
    )


def _move_unsubscribe_date_to_recurrence(env):
    env.cr.execute(
        """
        UPDATE calendar_recurrence recurrence
        SET unsubscribe_date = event.unsubscribe_date
        FROM (
            SELECT recurrence_id, MIN(unsubscribe_date) AS unsubscribe_date
            FROM calendar_event
            WHERE recurrence_id IS NOT NULL AND unsubscribe_date IS NOT NULL
            GROUP BY recurrence_id
        ) event
        WHERE event.recurrence_id = recurrence.id
        """
    )


def _rename_cron(env):
    """The cron data is not updated (noupdate): it no longer moves an end date,
    it creates the visits of the forward months. The translations of the old
    name are dropped, so the ones of the new name are loaded.
    """
    cron = env.ref(
        "sale_planner_calendar.cron_update_dynamic_final_date",
        raise_if_not_found=False,
    )
    if cron:
        langs = [code for code, _name in env["res.lang"].get_installed()]
        cron.ir_actions_server_id.update_field_translations(
            "name",
            {
                **dict.fromkeys(langs, False),
                "en_US": "Sale planner calendar: Create the visits of the forward "
                "months",
            },
        )


def _clear_forever_end_date(env):
    """Recurrences set to repeat forever kept their old end date."""
    env["calendar.recurrence"].search(
        [("end_type", "=", "forever"), ("until", "!=", False)]
    ).write({"end_type": "forever"})


@openupgrade.migrate()
def migrate(env, version):
    steps = (
        ("advanced_cycle", _move_cycle_to_recurrence),
        ("is_dynamic_end_date", _dynamic_end_date_to_forever),
        ("unsubscribe_date", _move_unsubscribe_date_to_recurrence),
    )
    for column, step in steps:
        if openupgrade.column_exists(env.cr, "calendar_event", column):
            step(env)
    # Values now kept in the recurrence, or not stored
    openupgrade.drop_columns(
        env.cr,
        [
            ("calendar_event", column)
            for column in (
                "advanced_cycle",
                "cycle_number",
                "cycle_skip",
                "is_dynamic_end_date",
                "unsubscribe_date",
                "is_base_recurrent_event",
            )
            if openupgrade.column_exists(env.cr, "calendar_event", column)
        ],
    )
    _clear_forever_end_date(env)
    _rename_cron(env)
