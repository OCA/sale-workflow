import math

from odoo import api, fields, models
from odoo.tools import float_round

from .lead_time_range import lead_time_range_to_days

RANGE_FIELDS = {"sale_delay_range_value", "sale_delay_range_type"}


class ProductTemplate(models.Model):
    _inherit = "product.template"

    sale_delay_range_value = fields.Float(
        "Customer Lead Time (Range)",
        store=True,
        inverse="_inverse_sale_delay_range_value",
        help="Delivery lead time. It's the time, promised to the customer, "
        "between the confirmation of the sales order and the delivery.",
    )

    sale_delay_range_type = fields.Selection(
        [
            ("days", "Days"),
            ("weeks", "Weeks"),
            ("months", "Months"),
            ("years", "Years"),
        ],
        string="Range type",
        default="days",
        inverse="_inverse_sale_delay_range_value",
    )

    def _inverse_sale_delay_range_value(self):
        # sale_delay holds whole days: round the range up, as an
        # approximation. The order lines count the exact days from the range.
        today = fields.Date.context_today(self)
        for record in self.with_context(sale_lead_time_range_inverse=True):
            days = lead_time_range_to_days(
                record.sale_delay_range_value, record.sale_delay_range_type, today
            )
            record.sale_delay = math.ceil(float_round(days, precision_digits=6))

    def _sync_sale_delay_range_vals(self, vals):
        """A sale_delay written without the range sets the range in days."""
        if (
            "sale_delay" in vals
            and not RANGE_FIELDS & set(vals)
            and not self.env.context.get("sale_lead_time_range_inverse")
        ):
            vals.update(
                {
                    "sale_delay_range_value": vals["sale_delay"],
                    "sale_delay_range_type": "days",
                }
            )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            self._sync_sale_delay_range_vals(vals)
        return super().create(vals_list)

    def write(self, vals):
        self._sync_sale_delay_range_vals(vals)
        return super().write(vals)


class ProductProduct(models.Model):
    _inherit = "product.product"

    @api.model_create_multi
    def create(self, vals_list):
        # Before the defaults of the range fields are added for the template
        for vals in vals_list:
            self.env["product.template"]._sync_sale_delay_range_vals(vals)
        return super().create(vals_list)
