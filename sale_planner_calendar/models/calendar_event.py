# Copyright 2021-2024 Tecnativa - Sergio Teruel
# Copyright 2021-2026 Tecnativa - Carlos Dauden
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
import re
from datetime import datetime, time, timedelta

import pytz

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import SQL
from odoo.tools.safe_eval import safe_eval
from odoo.tools.sql import create_index

from odoo.addons.calendar.models.calendar_recurrence import weekday_to_field


class CalendarEvent(models.Model):
    _inherit = "calendar.event"

    target_partner_id = fields.Many2one(
        comodel_name="res.partner",
        string="Sale planner partner",
        help="Is the partner used in planner",
        index="btree_not_null",
    )
    hour = fields.Float(compute="_compute_hour", inverse="_inverse_hour")
    # Recurrence values, kept in the recurrence as the core ones
    unsubscribe_date = fields.Date(compute="_compute_recurrence", readonly=False)
    advanced_cycle = fields.Boolean(compute="_compute_recurrence", readonly=False)
    cycle_number = fields.Integer(
        string="Cycle periods", compute="_compute_recurrence", readonly=False
    )
    cycle_skip = fields.Integer(
        string="Skipped periods", compute="_compute_recurrence", readonly=False
    )
    # Event the planner shows and edits: the next pending visit of the recurrence,
    # from today on. Only running planner recurrences have one, so it needs no
    # other condition on the recurrence, its end or the planner partner.
    is_sale_planner_next_event = fields.Boolean(
        compute="_compute_is_sale_planner_next_event",
        search="_search_is_sale_planner_next_event",
    )
    sale_planner_currency_id = fields.Many2one(
        comodel_name="res.currency",
        related="target_partner_id.currency_id",
    )
    sale_ids = fields.One2many(
        comodel_name="sale.order",
        inverse_name="sale_planner_calendar_event_id",
    )
    # The result of a visit is not copied to the visits created from it
    sale_planner_state = fields.Selection(
        [
            ("pending", "Pending"),
            ("done", "Done"),
            ("cancel", "Cancelled"),
        ],
        default="pending",
        readonly=True,
        tracking=True,
        copy=False,
    )
    calendar_issue_type_id = fields.Many2one(
        comodel_name="sale.planner.calendar.issue.type",
        ondelete="restrict",
        copy=False,
    )
    comment = fields.Text(copy=False)
    sale_order_subtotal = fields.Monetary(
        compute="_compute_sale_order_subtotal",
        currency_field="sale_planner_currency_id",
    )
    calendar_summary_id = fields.Many2one(
        comodel_name="sale.planner.calendar.summary",
        copy=False,
        index="btree_not_null",
    )
    invoice_amount_residual = fields.Monetary(
        string="Invoice amount due",
        compute="_compute_invoice_amount_residual",
        compute_sudo=True,
        currency_field="sale_planner_currency_id",
    )
    invoice_date_due = fields.Date(
        string="Due Date",
        compute="_compute_invoice_amount_residual",
        compute_sudo=True,
    )
    off_planning = fields.Boolean(copy=False)
    payment_sheet_line_ids = fields.One2many(
        comodel_name="sale.payment.sheet.line",
        inverse_name="sale_planner_calendar_event_id",
    )
    # Helper fields for kanban views
    partner_ref = fields.Char(related="target_partner_id.ref")
    partner_name = fields.Char(compute="_compute_partner_name")
    partner_commercial_name = fields.Char(
        string="Commercial partner name",
        related="target_partner_id.commercial_partner_id.name",
    )
    partner_street = fields.Char(related="target_partner_id.street")
    partner_mobile = fields.Char(compute="_compute_contact")
    partner_contact_name = fields.Char(compute="_compute_contact")
    partner_city = fields.Char(related="target_partner_id.city")
    partner_user_id = fields.Many2one(
        related="target_partner_id.user_id", string="Partner salesperson"
    )
    sanitized_partner_mobile = fields.Char(compute="_compute_sanitized_partner_mobile")
    location_url = fields.Char(compute="_compute_location_url")
    categ_icons = fields.Char(compute="_compute_categ_icons")
    # Adding code \uFE0E to force monochrome emoji. Not supported with 🙁 and 🙂 emojis
    sale_planner_rating = fields.Selection(
        [
            ("1", "😞\ufe0e"),
            ("3", "😐\ufe0e"),
            ("5", "😊\ufe0e"),
        ],
        copy=False,
    )

    def init(self):
        res = super().init()
        # Next visit of every recurrence (_get_sale_planner_next_event_ids)
        create_index(
            self.env.cr,
            "calendar_event_recurrence_id_start_index",
            self._table,
            ["recurrence_id", "start"],
            where="recurrence_id IS NOT NULL",
        )
        return res

    @api.model
    def _get_sale_planner_next_event_ids(self, recurrence_ids=None):
        """Next pending visit of every planner recurrence, from the start of
        today on in the user timezone, or of a later date given in the context
        (sale_planner_date), e.g. the one a reassignment starts from.
        """
        tz = pytz.timezone(self.env.context.get("tz") or self.env.user.tz or "UTC")
        date = fields.Date.context_today(self)
        date = max(date, self.env.context.get("sale_planner_date") or date)
        date_start = (
            tz.localize(datetime.combine(date, time.min))
            .astimezone(pytz.utc)
            .replace(tzinfo=None)
        )
        if recurrence_ids is not None and not recurrence_ids:
            return []
        recurrence_filter = (
            SQL("WHERE recurrence.id IN %s", tuple(recurrence_ids))
            if recurrence_ids is not None
            else SQL()
        )
        self.flush_model(
            [
                "recurrence_id",
                "active",
                "target_partner_id",
                "sale_planner_state",
                "start",
            ]
        )
        self.env.cr.execute(
            SQL(
                """
                SELECT next_event.id
                FROM calendar_recurrence recurrence
                CROSS JOIN LATERAL (
                    SELECT event.id
                    FROM calendar_event event
                    WHERE event.recurrence_id = recurrence.id
                        AND event.active
                        AND event.target_partner_id IS NOT NULL
                        AND event.sale_planner_state = 'pending'
                        AND event.start >= %s
                    ORDER BY event.start, event.id
                    LIMIT 1
                ) next_event
                %s
                """,
                date_start,
                recurrence_filter,
            )
        )
        return [row[0] for row in self.env.cr.fetchall()]

    @api.depends_context("tz", "sale_planner_date")
    def _compute_is_sale_planner_next_event(self):
        next_ids = set(
            self._get_sale_planner_next_event_ids(self.recurrence_id.ids)
            if self.recurrence_id
            else []
        )
        for event in self:
            event.is_sale_planner_next_event = event.id in next_ids

    def _search_is_sale_planner_next_event(self, operator, value):
        if operator not in ("=", "!=") or not isinstance(value, bool):
            raise NotImplementedError(self.env._("Operation not supported"))
        ids = self._get_sale_planner_next_event_ids()
        return [("id", "in" if (operator == "=") == value else "not in", ids)]

    @api.depends("start")
    def _compute_hour(self):
        for rec in self:
            date = rec._get_hour_tz_offset()
            rec.hour = date.hour + date.minute / 60

    @api.depends("sale_ids.amount_untaxed")
    def _compute_sale_order_subtotal(self):
        for rec in self:
            rec.sale_order_subtotal = sum(rec.mapped("sale_ids.amount_untaxed"))

    @api.depends("target_partner_id")
    def _compute_invoice_amount_residual(self):
        # Each event's own contact can resolve to a different invoice
        # address than another event under the same commercial entity
        # (e.g. one delivery contact billed through "Facturación" while
        # another isn't) - address_get() is core's own lookup for that,
        # the same one sale.order uses for partner_invoice_id.
        invoice_partner_by_event = {
            rec.id: rec.target_partner_id.address_get(["invoice"])["invoice"]
            for rec in self
        }
        partner_ids = list(set(invoice_partner_by_event.values()))
        groups = self.env["account.move"]._read_group(
            domain=[
                ("state", "=", "posted"),
                ("payment_state", "!=", "paid"),
                ("partner_id", "in", partner_ids),
            ],
            aggregates=["amount_residual_signed:sum", "invoice_date_due:min"],
            groupby=["partner_id"],
        )
        invoice_dic = {
            partner.id: {"amount_residual_signed": amount, "invoice_date_due": date_due}
            for partner, amount, date_due in groups
        }
        for rec in self:
            partner_vals = invoice_dic.get(
                invoice_partner_by_event[rec.id],
                {"amount_residual_signed": 0.0, "invoice_date_due": False},
            )
            amount_residual = partner_vals["amount_residual_signed"]
            payment_amount = sum(
                rec.payment_sheet_line_ids.filtered(
                    lambda p: p.sheet_id.state == "open"
                ).mapped("amount")
            )
            rec.invoice_amount_residual = amount_residual - payment_amount
            rec.invoice_date_due = partner_vals["invoice_date_due"]

    @api.depends("target_partner_id")
    def _compute_partner_name(self):
        field_name = (
            self.env["ir.config_parameter"]
            .sudo()
            .get_param(
                "sale_planner_calendar.partner_name_field",
                default="name",
            )
        )
        for event in self:
            # If more flexibility is needed use event.mapped(field_name)[0]
            event.partner_name = (
                event.target_partner_id[field_name]
                or event.target_partner_id.name
                or event.target_partner_id.commercial_partner_id.name
            )

    @api.depends("target_partner_id")
    def _compute_contact(self):
        for rec in self:
            contact = rec.target_partner_id.child_ids.filtered(
                "is_sale_planner_contact"
            )[:1]
            rec.partner_mobile = (contact.mobile or contact.phone) or (
                rec.target_partner_id.mobile or rec.target_partner_id.phone
            )
            rec.partner_contact_name = contact.name

    @api.depends("partner_mobile")
    def _compute_sanitized_partner_mobile(self):
        self.sanitized_partner_mobile = False
        for rec in self.filtered("partner_mobile"):
            rec.sanitized_partner_mobile = re.sub(r"\W+", "", rec.partner_mobile)

    @api.depends("target_partner_id")
    def _compute_location_url(self):
        # The url is built to access the location from a google link. This will be done
        # taking into account the location of the calendar event associated with the
        # calendar planner event. If this location is not defined, the client's
        # coordinates will be taken into account if they are defined, otherwise the
        # client's address will be taken into account.
        self.location_url = False
        for event in self:
            event_location = event.location
            partner_latitude = str(event.target_partner_id.partner_latitude).replace(
                ",", "."
            )
            partner_longitude = str(event.target_partner_id.partner_longitude).replace(
                ",", "."
            )
            partner_location = f"{event.partner_city}+{event.partner_street}"
            if event_location:
                event.location_url = event_location.replace(" ", "+")
            elif partner_latitude != "0.0" or partner_longitude != "0.0":
                event.location_url = f"{partner_latitude}%2C{partner_longitude}"
            elif partner_location:
                event.location_url = partner_location.replace(" ", "+")

    @api.depends("categ_ids")
    def _compute_categ_icons(self):
        for event in self:
            categ_icons_list = []
            for categ in event.categ_ids.filtered("icon"):
                # Avoid repeat same icon
                if categ.icon not in categ_icons_list:
                    categ_icons_list.append(categ.icon)
            event.categ_icons = ",".join(categ_icons_list)

    def _inverse_hour(self):
        # The planner wizard changes the hour of the next visit and the
        # following ones, the visit cards only the hour of the visit.
        recurrence_update = self.env.context.get("sale_planner_recurrence_update")
        for rec in self:
            duration = rec.duration
            date = self._get_hour_tz_offset()
            days_diff = 0
            if rec.hour < 0:
                days_diff = -1
                rec.hour += 24
            elif rec.hour > 23:
                days_diff = 1
                rec.hour -= 24
            new_time = date.replace(
                hour=int(rec.hour), minute=int(round((rec.hour % 1) * 60))
            )
            if days_diff:
                new_time += timedelta(days=days_diff)
            # Force to onchange get correct value
            new_time = new_time.astimezone(pytz.utc).replace(tzinfo=None)
            rec.write(
                {
                    "recurrence_update": (rec.recurrence_id and recurrence_update)
                    or rec.recurrence_update,
                    "start": new_time,
                    "stop": new_time + timedelta(minutes=round((duration or 0.5) * 60)),
                }
            )

    @api.onchange("start", "stop", "duration")
    def _onchange_duration(self):
        """Show warning if duration more than max duration set in config."""
        if not self.target_partner_id:
            return
        max_duration = float(
            self.env["ir.config_parameter"]
            .sudo()
            .get_param(
                "sale_planner_calendar.max_duration",
                default="0.0",
            )
        )
        if max_duration and self.duration > max_duration:
            msg = f"Max duration set in config parameters is {max_duration} hours"
            return {
                "warning": {
                    "title": "Max duration exceeded",
                    "message": msg,
                    "type": "notification",
                }
            }

    @api.model
    def default_get(self, fields_list):
        """The planner opens new visits weekly recurrent on the weekday of
        today. Not as a default of the context: core adds those to the
        weekdays of every recurrence it shows (e.g. Friday to a Wednesday
        route opened on a Friday).
        """
        res = super().default_get(fields_list)
        days = [weekday_to_field(day) for day in range(7)]
        day = weekday_to_field(fields.Date.context_today(self).weekday())
        if (
            self.env.context.get("default_target_partner_id")
            and self.env.context.get("default_recurrency")
            and day in fields_list
            and not any(res.get(d) for d in days)
        ):
            res[day] = True
        return res

    def _is_new_sale_planner_weekly(self):
        """The planner opens a new visit already weekly recurrent, so core
        takes its weekday from the start when the form is opened and keeps it
        when the start changes, and a start out of the weekdays is archived
        when the visits are created. The start and the weekdays of a new visit
        follow each other.
        """
        return bool(
            not self._origin
            and self.target_partner_id
            and self.recurrency
            and self.start
            and not self.allday
            and self.rrule_type == "weekly"
        )

    @api.onchange("start")
    def _onchange_sale_planner_start(self):
        """A single weekday follows the start."""
        if not self._is_new_sale_planner_weekly():
            return
        chosen = [
            weekday_to_field(day) for day in range(7) if self[weekday_to_field(day)]
        ]
        day = weekday_to_field(self._get_sale_planner_local_date(self.start).weekday())
        if len(chosen) == 1 and chosen[0] != day:
            self.update({chosen[0]: False, day: True})

    @api.onchange("mon", "tue", "wed", "thu", "fri", "sat", "sun")
    def _onchange_sale_planner_weekdays(self):
        """A start out of the chosen weekdays moves to the first of them from
        today on, at the same time.
        """
        if not self._is_new_sale_planner_weekly():
            return
        chosen = {day for day in range(7) if self[weekday_to_field(day)]}
        tz = pytz.timezone(self.event_tz or self.env.context.get("tz") or "UTC")
        start = pytz.utc.localize(self.start).astimezone(tz)
        today = fields.Date.context_today(self)
        if not chosen or (start.date() >= today and start.weekday() in chosen):
            return
        date = next(
            today + timedelta(days=days)
            for days in range(7)
            if (today + timedelta(days=days)).weekday() in chosen
        )
        self.start = (
            tz.localize(datetime.combine(date, start.time()))
            .astimezone(pytz.utc)
            .replace(tzinfo=None)
        )

    @api.onchange("categ_ids")
    def _onchange_categ_ids(self):
        if not self.name and self.categ_ids:
            self.name = self.categ_ids[:1].name
        # Clean name if is equal to stored categ name and this categ is removed
        elif not self.categ_ids and self.name == self._origin.categ_ids[:1].name:
            self.name = False

    def _get_planner_sale_order_partner(self):
        """Return the partner a sale order created from this event should use:
        the planner partner itself, or its commercial partner, depending on
        the ``sale_planner_calendar.create_so_to_commercial_partner`` system
        parameter.
        """
        create_so_to_commercial_partner = (
            self.env["ir.config_parameter"]
            .sudo()
            .get_param("sale_planner_calendar.create_so_to_commercial_partner", "False")
        )
        return (
            self.target_partner_id
            if create_so_to_commercial_partner == "False"
            else self.target_partner_id.commercial_partner_id
        )

    def _get_planner_sale_order_vals(self):
        """Values for a sale order created/opened from this planner event.

        Shared by both paths below (direct ``create()`` for a brand new
        order, and the ``default_*`` context for the create-form of an
        existing/no-order-yet one), so the
        ``sale_planner_calendar.keep_partner_salesperson`` system parameter
        below applies to both consistently instead of having to be handled
        once per path.
        """
        partner = self._get_planner_sale_order_partner()
        vals = {
            "sale_planner_calendar_event_id": self.id,
            "partner_id": partner.id,
            "partner_shipping_id": self.target_partner_id.id,
            "user_id": self.user_id.id,
        }
        keep_partner_salesperson = (
            self.env["ir.config_parameter"]
            .sudo()
            .get_param("sale_planner_calendar.keep_partner_salesperson", "False")
        )
        if keep_partner_salesperson != "False":
            # Let sale.order's own precompute'd user_id (depends on
            # partner_id) assign the partner's salesperson instead of the
            # event's own one set above - by default (this parameter unset),
            # the event's salesperson is kept, as before.
            vals.pop("user_id", None)
        return vals

    def action_open_sale_order(self, new_order=False):
        """
        Search or Create an event planner  linked to sale order
        """
        if new_order and not self:
            # Toolbar "New Quotation" button: no event to prefill from.
            action = self.env["ir.actions.act_window"]._for_xml_id(
                "sale.action_quotations_with_onboarding"
            )
            action["context"] = self.env.context
            action["views"] = [(False, "form")]  # land on the create form
            return action
        if new_order or (self and not self.sale_ids):
            # The "Order" stat button doesn't pass new_order=True; catch
            # that case here too so a fresh event also gets its order.
            orders = self.env["sale.order"].create(self._get_planner_sale_order_vals())
            if not orders.company_id.sale_planner_open_order_form:
                action = orders.action_add_from_catalog()
                # action_add_from_catalog() only sets product_catalog_order_id,
                # not this - required by the catalog controller.
                action["context"]["order_id"] = orders.id
                return action
        else:
            orders = self.sale_ids
        action = self.env["ir.actions.act_window"]._for_xml_id(
            "sale.action_quotations_with_onboarding"
        )
        action["context"] = {
            f"default_{key}": value
            for key, value in self._get_planner_sale_order_vals().items()
        }
        if len(orders) > 1:
            action["domain"] = [("sale_planner_calendar_event_id", "=", self.id)]
        else:
            action["views"] = list(filter(lambda v: v[1] == "form", action["views"]))
            action["res_id"] = orders.id
        return action

    def action_open_invoices(self):
        action = self.env["ir.actions.act_window"]._for_xml_id(
            "sale_payment_sheet.action_invoice_sale_payment_sheet"
        )
        ctx = safe_eval(action["context"])
        ctx.update(
            {
                "default_partner_id": self.target_partner_id.id,
            }
        )
        action["context"] = ctx
        domain = safe_eval(action["domain"])
        # Same invoice-address resolution as _compute_invoice_amount_residual()
        # above - the commercial partner would also pull in debt from other
        # contacts' invoice addresses unrelated to this event's own contact.
        domain.append(
            (
                "partner_id",
                "=",
                self.target_partner_id.address_get(["invoice"])["invoice"],
            ),
        )
        action["domain"] = domain
        return action

    def action_open_unpaid_invoice(self):
        # Same invoice-address resolution as _compute_invoice_amount_residual()
        # above - the commercial partner would also pull in debt from other
        # contacts' invoice addresses unrelated to this event's own contact.
        domain = [
            ("state", "=", "posted"),
            ("move_type", "in", ["out_invoice", "out_refund"]),
            (
                "partner_id",
                "=",
                self.target_partner_id.address_get(["invoice"])["invoice"],
            ),
            ("payment_state", "!=", "paid"),
        ]
        unpaid_invoices = self.env["account.move"].search(domain)
        action = self.env["ir.actions.act_window"]._for_xml_id(
            "sale_payment_sheet.action_sale_invoice_payment_wiz"
        )
        ctx = safe_eval(action["context"])
        ctx.update(
            {
                "invoice_ids": unpaid_invoices.ids,
                "default_sale_planner_calendar_event_id": self.id,
                "default_partner_id": self.target_partner_id.id,
            }
        )
        action["context"] = ctx
        return action

    def action_done(self):
        self.write(
            {
                "sale_planner_state": "done",
            }
        )

    def action_cancel(self):
        self.write(
            {
                "sale_planner_state": "cancel",
                "comment": self.env._("Not done"),
            }
        )

    def action_pending(self):
        self.write(
            {
                "sale_planner_state": "pending",
                "comment": False,
                "sale_planner_rating": False,
            }
        )

    def action_open_issue(self):
        action = self.env["ir.actions.act_window"]._for_xml_id(
            "sale_planner_calendar.action_sale_planner_calendar_issue"
        )
        action["res_id"] = self.id
        return action

    def action_apply_issue(self):
        pass

    def action_open_change_hour_wiz(self):
        action = self.env["ir.actions.act_window"]._for_xml_id(
            "sale_planner_calendar.action_sale_planner_calendar_change_hour"
        )
        action["res_id"] = self.id
        return action

    def action_apply_change_hour_wiz(self):
        pass

    def action_open_rating(self):
        action = self.env["ir.actions.act_window"]._for_xml_id(
            "sale_planner_calendar.action_sale_planner_calendar_rating"
        )
        action["res_id"] = self.id
        return action

    def action_set_sale_planner_rating(self):
        self.action_done()

    def _get_hour_tz_offset(self):
        timezone = self._context.get("tz") or self.env.user.partner_id.tz or "UTC"
        self_tz = self.with_context(tz=timezone)
        date = fields.Datetime.context_timestamp(self_tz, self.start)
        return date

    @api.model
    def _get_recurrent_fields(self):
        return super()._get_recurrent_fields() | {
            "advanced_cycle",
            "cycle_number",
            "cycle_skip",
            "unsubscribe_date",
        }

    def write(self, vals):
        """The past visits of a planner recurrence are kept: a change of its
        repetition (end date included), or of the time of all its visits,
        applies from the visit on. The form does not ask for it, and core would
        archive and recreate every visit with "All events", or with "This and
        following" on the first one, done visits and their orders included.
        """
        policy = vals.get("recurrence_update")
        if (
            len(self) == 1
            and self.recurrence_id
            and self.target_partner_id
            and policy != "future_events"
            and (
                self._get_recurrent_fields() & set(vals)
                or (policy == "all_events" and self._get_time_fields() & set(vals))
            )
        ):
            if self._get_sale_planner_local_date(
                self.start
            ) < fields.Date.context_today(self):
                raise UserError(
                    self.env._(
                        "The visits before today are kept: change the repetition "
                        "of the planner from its next visit."
                    )
                )
            vals = dict(vals, recurrence_update="future_events")
        return super().write(vals)

    def _get_sale_planner_local_date(self, start):
        self.ensure_one()
        if self.allday:
            return self.start_date
        tz = pytz.timezone(self.event_tz or self.env.context.get("tz") or "UTC")
        return pytz.utc.localize(start).astimezone(tz).date()

    def _update_future_events(self, values, time_values, recurrence_values):
        return super(
            CalendarEvent, self._with_sale_planner_days(time_values)
        )._update_future_events(
            values,
            time_values,
            self.env["calendar.recurrence"]._get_cycle_reset_values(recurrence_values),
        )

    def _rewrite_recurrence(self, values, time_values, recurrence_values):
        return super(
            CalendarEvent, self._with_sale_planner_days(time_values)
        )._rewrite_recurrence(
            values,
            time_values,
            self.env["calendar.recurrence"]._get_cycle_reset_values(recurrence_values),
        )

    def _with_sale_planner_days(self, time_values):
        """Core takes the weekday of the new recurrence from the UTC date of the
        visit, and keeps the local weekday of the previous recurrence: a visit
        whose local date is not its UTC date (e.g. at 00:30 in Madrid) gets a
        second weekday when the recurrence is split. The local dates of the
        visit before and after the change are passed on for planner visits.
        TODO: remove when https://github.com/odoo/odoo/pull/311899 is merged.
        """
        if not (self.target_partner_id and self.recurrence_id) or self.allday:
            return self
        start = fields.Datetime.to_datetime(time_values.get("start"))
        stop = fields.Datetime.to_datetime(time_values.get("stop"))
        new_start = start or (stop and self.start + (stop - self.stop)) or self.start
        return self.with_context(
            sale_planner_days=(
                self._get_sale_planner_local_date(self.start),
                self._get_sale_planner_local_date(new_start),
            )
        )

    def _get_updated_recurrence_values(self, new_start_date):
        days = self.env.context.get("sale_planner_days")
        if not days:
            return super()._get_updated_recurrence_values(new_start_date)
        [values] = self.recurrence_id.copy_data()
        if days[0].weekday() != days[1].weekday():
            values.pop(weekday_to_field(days[0].weekday()), None)
        return values

    def _get_recurrence_params_by_date(self, event_date):
        days = self.env.context.get("sale_planner_days")
        return super()._get_recurrence_params_by_date(days[1] if days else event_date)

    @api.model
    def cron_update_dynamic_final_date(self):
        """Create the missing visits of the planner recurrences up to the end of
        the forward months (or their end date), none for archived customers.
        Run monthly, it usually adds the month that comes into that window.
        """
        self.env["calendar.recurrence"].search(
            [
                ("base_event_id.target_partner_id.active", "=", True),
                "|",
                ("end_type", "=", "forever"),
                "&",
                ("end_type", "=", "end_date"),
                ("until", ">=", fields.Date.context_today(self)),
            ]
        )._sale_planner_extend_until()

    def _compute_user_can_edit(self):
        # Allow sales managers to edit any non-private event, on top of the
        # default editability rules computed by the parent method.
        res = super()._compute_user_can_edit()
        for event in self:
            if (
                event.target_partner_id
                and self.env.context.get("force_user_can_edit_event")
                and self.env.user.has_group("sales_team.group_sale_manager")
            ):
                event.user_can_edit = True
        return res
