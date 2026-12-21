# Copyright 2024 ForgeFlow S.L. (http://www.forgeflow.com)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from odoo import api, fields, models

from .lead_time_range import lead_time_range_to_days


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    customer_lead_range_value = fields.Float(
        "Lead Time (Range)",
        compute="_compute_customer_lead_range",
        store=True,
        readonly=False,
        precompute=True,
        help="Time between the order confirmation and "
        "the shipping of the products to the customer",
        inverse="_inverse_customer_lead_range_value",
    )

    customer_lead_range_type = fields.Selection(
        [
            ("days", "Days"),
            ("weeks", "Weeks"),
            ("months", "Months"),
            ("years", "Years"),
        ],
        string="LT Range",
        compute="_compute_customer_lead_range",
        store=True,
        readonly=False,
        precompute=True,
        inverse="_inverse_customer_lead_range_value",
    )

    def _get_lead_time_range_start_date(self):
        self.ensure_one()
        return (self.order_id.date_order or fields.Datetime.now()).date()

    @api.onchange("customer_lead_range_value", "customer_lead_range_type")
    def _inverse_customer_lead_range_value(self):
        for record in self:
            record.customer_lead = lead_time_range_to_days(
                record.customer_lead_range_value,
                record.customer_lead_range_type,
                record._get_lead_time_range_start_date(),
            )

    @api.depends("product_id")
    def _compute_customer_lead(self):
        # The product's sale_delay is rounded up to whole days: count the
        # exact days of its range from the order date.
        res = super()._compute_customer_lead()
        for line in self.filtered("product_id"):
            line.customer_lead = lead_time_range_to_days(
                line.product_id.sale_delay_range_value,
                line.product_id.sale_delay_range_type,
                line._get_lead_time_range_start_date(),
            )
        return res

    @api.depends("product_id")
    def _compute_customer_lead_range(self):
        for line in self:
            line.customer_lead_range_value = line.product_id.sale_delay_range_value
            line.customer_lead_range_type = (
                line.product_id.sale_delay_range_type or "days"
            )
