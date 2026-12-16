# Copyright 2021 Tecnativa - Sergio Teruel
# Copyright 2021-2026 Tecnativa - Carlos Dauden
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import Command, api, fields, models
from odoo.exceptions import ValidationError
from odoo.osv import expression


class SalePlannerCalendarReassignWiz(models.TransientModel):
    _name = "sale.planner.calendar.reassign.wiz"
    _description = "Sale planner calendar reassign wizard"
    _rec_name = "user_id"

    user_id = fields.Many2one(
        comodel_name="res.users",
        string="Salesperson",
        default=lambda self: self.env.user,
        domain="[('share','=',False)]",
    )
    event_type_id = fields.Many2one(
        comodel_name="calendar.event.type", string="Event type"
    )
    week_list = fields.Selection(
        [
            ("mon", "Monday"),
            ("tue", "Tuesday"),
            ("wed", "Wednesday"),
            ("thu", "Thursday"),
            ("fri", "Friday"),
            ("sat", "Saturday"),
            ("sun", "Sunday"),
        ],
        string="Weekday",
    )
    partner_id = fields.Many2one(comodel_name="res.partner")
    partner_user_id = fields.Many2one(
        comodel_name="res.users",
        string="Partner salesperson",
        domain="[('share','=',False)]",
    )
    new_user_id = fields.Many2one(
        comodel_name="res.users",
        string="New salesperson",
        domain="[('share','=',False)]",
    )
    new_start = fields.Date()
    new_end = fields.Date()
    assign_new_salesperson_to_partner = fields.Boolean()
    unsuscribe_old_salesperson = fields.Boolean()
    line_ids = fields.One2many(
        comodel_name="sale.planner.calendar.reassign.line.wiz",
        inverse_name="reassign_wiz_id",
    )
    new_event_categ_ids = fields.Many2many(
        comodel_name="calendar.event.type",
        string="New tags",
        help="Forces new tags for the specified period. Leave empty to keep current "
        "tags.",
    )

    @api.constrains("new_start", "new_end")
    def _check_new_end(self):
        for wiz in self:
            if wiz.new_end and (not wiz.new_start or wiz.new_end <= wiz.new_start):
                raise ValidationError(
                    self.env._(
                        "The new end date must be later than the new start date."
                    )
                )

    @api.onchange(
        "user_id",
        "event_type_id",
        "week_list",
        "partner_user_id",
        "partner_id",
        "new_start",
    )
    def onchange_filter_values(self):
        self.line_ids = False

    def action_get_lines(self):
        # The visit every recurrence is split at: its next one from the new start
        domain = [("is_sale_planner_next_event", "=", True)]
        if self.user_id:
            domain = expression.AND([domain, [("user_id", "=", self.user_id.id)]])
        if self.partner_user_id:
            domain = expression.AND(
                [domain, [("target_partner_id.user_id", "=", self.partner_user_id.id)]]
            )
        if self.partner_id:
            domain = expression.AND(
                [domain, [("target_partner_id", "=", self.partner_id.id)]]
            )
        if self.event_type_id:
            domain = expression.AND(
                [domain, [("categ_ids", "in", self.event_type_id.ids)]]
            )
        if self.week_list:
            domain = expression.AND(
                [domain, [("recurrence_id." + self.week_list, "=", True)]]
            )
        calendar_events = (
            self.env["calendar.event"]
            .with_context(sale_planner_date=self.new_start)
            .search(domain)
        )
        self.line_ids = False
        for calendar_event in calendar_events:
            self.env["sale.planner.calendar.reassign.line.wiz"].create(
                {
                    "reassign_wiz_id": self.id,
                    "calendar_event_id": calendar_event.id,
                    "event_user_id": calendar_event.user_id.id,
                    "partner_id": calendar_event.target_partner_id.id,
                    "partner_user_id": calendar_event.partner_user_id.id,
                    "event_start": calendar_event.start,
                    "until": calendar_event.until,
                }
            )

    def action_assign_new_values(self):
        lines = self.line_ids.filtered("selected")
        lines.new_user_id = self.new_user_id
        lines.new_event_categ_ids = self.new_event_categ_ids
        lines.selected = False

    def select_all_lines(self):
        self.line_ids.selected = True

    def unselect_all_lines(self):
        self.line_ids.selected = False

    def apply(self):
        # Not send emails to attendees in copy methods
        if not self.env.company.sale_planner_mail_to_attendees:
            self = self.with_context(no_mail_to_attendees=True, dont_notify=True)
        for line in self.line_ids.filtered(lambda x: x.new_user_id):
            if self.assign_new_salesperson_to_partner:
                old_salesperson = line.partner_id.user_id
                line.partner_id.with_context(
                    skip_sale_planner_check=True
                ).user_id = line.new_user_id
                if self.unsuscribe_old_salesperson and not self.new_end:
                    line.partner_id.message_unsubscribe(
                        partner_ids=old_salesperson.partner_id.ids
                    )
            # If new_start is empty only update partner user_id
            if not self.new_start:
                continue
            recurrence = line.calendar_event_id.recurrence_id
            if self.new_end and recurrence._is_sale_planner_window():
                # The first visits after the new end, where the old salesperson
                # takes the recurrence back, if they are not created yet
                recurrence.with_context(
                    sale_planner_horizon=self.new_end + relativedelta(months=1, day=31)
                )._sale_planner_extend_until()
            new_base_event_start = line.calendar_event_id
            if self.new_end and new_base_event_start.start.date() >= self.new_end:
                # No visit in the period
                continue
            whole_recurrence = new_base_event_start == recurrence.base_event_id
            new_base_event_end = (
                self.env["calendar.event"].browse(
                    self.env["calendar.event"]
                    .with_context(sale_planner_date=self.new_end)
                    ._get_sale_planner_next_event_ids(recurrence.ids)
                )
                if self.new_end
                else self.env["calendar.event"]
            )
            if new_base_event_end:
                # Split at the new end first: core archives and recreates the
                # events after a split, which would include this one if the
                # new start split was done before.
                partner_ids = (
                    new_base_event_end.partner_ids
                    + line.event_user_id.partner_id
                    - line.new_user_id.partner_id
                ).ids
                new_base_event_end.write(
                    {
                        "recurrence_update": "future_events",
                        "user_id": line.event_user_id.id,
                        "partner_ids": [Command.set(partner_ids)],
                    }
                )
            partner_ids = (
                new_base_event_start.partner_ids
                - line.event_user_id.partner_id
                + line.new_user_id.partner_id
            ).ids
            new_base_event_vals = {
                "recurrence_update": "future_events",
                "user_id": line.new_user_id.id,
                "partner_ids": [Command.set(partner_ids)],
                # The covered period ends at the new end, as the recurrence
                # it is split from after the split at the new end
                "unsubscribe_date": self.new_end,
            }
            if line.new_event_categ_ids:
                new_base_event_vals["categ_ids"] = [
                    Command.set(line.new_event_categ_ids.ids)
                ]
            new_base_event_start.write(new_base_event_vals)
            if not whole_recurrence:
                # The original recurrence now ends before the new start
                if self.unsuscribe_old_salesperson and not self.new_end:
                    recurrence.unsubscribe_date = self.new_start
            elif self.unsuscribe_old_salesperson and not self.new_end:
                # No event of the old salesperson is left to hold the
                # unsubscribe date
                self._unsubscribe(line.partner_id, line.event_user_id)
            line.update_subscriptions()
        self.action_get_lines()

    @api.model
    def _unsubscribe(self, partner, user):
        if partner.user_id != user:
            partner.message_unsubscribe(partner_ids=user.partner_id.ids)
        unsubscribe_domain = [
            ("message_partner_ids", "in", partner.ids),
            ("user_id", "!=", user.id),
            "|",
            ("partner_id", "=", partner.id),
            ("partner_shipping_id", "=", partner.id),
        ]
        self.env["sale.order"].search(unsubscribe_domain).message_unsubscribe(
            partner_ids=user.partner_id.ids
        )
        self.env["account.move"].search(unsubscribe_domain).message_unsubscribe(
            partner_ids=user.partner_id.ids
        )

    @api.model
    def cron_unsubscribe(self, date=None):
        if date is None:
            date = fields.Date.today()
        recurrences = self.env["calendar.recurrence"].search(
            [
                ("unsubscribe_date", "<=", date),
            ]
        )
        for recurrence in recurrences:
            event = recurrence.base_event_id
            if event.target_partner_id:
                self._unsubscribe(event.target_partner_id, event.user_id)
        recurrences.unsubscribe_date = False


class SalePlannerCalendarReassignLineWiz(models.TransientModel):
    _name = "sale.planner.calendar.reassign.line.wiz"
    _description = "Sale planner calendar reassign lines wizard"

    reassign_wiz_id = fields.Many2one(comodel_name="sale.planner.calendar.reassign.wiz")
    selected = fields.Boolean()
    calendar_event_id = fields.Many2one(comodel_name="calendar.event", readonly=True)
    event_categ_ids = fields.Many2many(
        comodel_name="calendar.event.type", related="calendar_event_id.categ_ids"
    )
    partner_id = fields.Many2one(comodel_name="res.partner", readonly=True)
    partner_user_id = fields.Many2one(
        comodel_name="res.users",
        string="Partner salesperson",
    )
    event_user_id = fields.Many2one(
        comodel_name="res.users",
        string="Planner salesperson",
        readonly=True,
        domain="[('share','=',False)]",
    )
    new_user_id = fields.Many2one(
        comodel_name="res.users",
        domain="[('share','=',False)]",
    )
    new_event_categ_ids = fields.Many2many(
        comodel_name="calendar.event.type",
        string="New tags",
        help="Forces new tags for the specified period. Leave empty to keep current "
        "tags.",
    )

    event_start = fields.Datetime(string="Next visit", readonly=True)
    until = fields.Date(readonly=True)

    def update_subscriptions(self):
        for line in self:
            backward_date = fields.Date.today() - timedelta(
                days=self.env.company.susbscriptions_backward_days
            )
            sale_orders = self.env["sale.order"].search(
                [
                    ("date_order", ">=", backward_date),
                    ("partner_id", "=", line.partner_id.id),
                    ("user_id", "!=", line.new_user_id.id),
                ]
            )
            invoices = (
                self.env["account.move"]
                .sudo()
                .search(
                    [
                        ("move_type", "in", ["out_invoice", "out_refund"]),
                        ("user_id", "!=", line.new_user_id.id),
                        "|",
                        ("invoice_date", ">=", backward_date),
                        ("payment_state", "!=", "paid"),
                        "|",
                        ("partner_id", "=", line.partner_id.id),
                        ("partner_shipping_id", "=", line.partner_id.id),
                    ]
                )
            )
            for records in [line.partner_id, sale_orders, invoices]:
                records.message_subscribe(partner_ids=line.new_user_id.partner_id.ids)
        self.reassign_wiz_id.cron_unsubscribe()
