# Copyright 2021 Tecnativa - Sergio Teruel
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, fields, models


class SalePlannerCalendarWizard(models.TransientModel):
    _name = "sale.planner.calendar.wizard"
    _description = "Sale planner calendar Wizard"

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
    # Special hack One2many field to manage and save records directly
    calendar_event_ids = fields.One2many(
        comodel_name="calendar.event",
        compute="_compute_calendar_event_ids",
        readonly=False,
    )

    @api.depends("user_id", "event_type_id", "week_list")
    def _compute_calendar_event_ids(self):
        for rec in self:
            domain = [("is_sale_planner_next_event", "=", True)]
            if rec.user_id:
                domain.append(("user_id", "=", rec.user_id.id))
            if rec.event_type_id:
                domain.append(("categ_ids", "in", rec.event_type_id.ids))
            if rec.week_list:
                domain.append(("recurrence_id." + rec.week_list, "=", True))
            rec.calendar_event_ids = (
                self.env["calendar.event"].search(domain).sorted("hour")
            )

    @api.depends("user_id", "event_type_id")
    def _compute_display_name(self):
        for line in self:
            event_type_name = line.event_type_id.name or "Plan"
            line.display_name = f"{line.user_id.name} - {event_type_name}"

    def apply(self):
        pass

    def write(self, vals):
        # The hour of the next visit changes the following ones too, which
        # keeps the past visits in the recurrence, and no emails to attendees
        # are sent unless the company asks for them.
        self = self.with_context(sale_planner_recurrence_update="future_events")
        if not self.env.company.sale_planner_mail_to_attendees:
            self = self.with_context(no_mail_to_attendees=True, dont_notify=True)
        return super().write(vals)
