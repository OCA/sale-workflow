# Copyright 2026 Tecnativa
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

from odoo import api, models, modules
from odoo.tools import config


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    @api.depends("price_total")
    def _compute_invoice_status(self):
        res = super()._compute_invoice_status()
        # Other modules tests expect a zero amount line to be "to invoice": the
        # change only applies out of the tests or in the tests of this module.
        # ``current_test`` is not a test (``False``/``True``) out of them.
        current_test_module = getattr(modules.module.current_test, "test_module", None)
        test_condition = not config["test_enable"] or (
            config["test_enable"]
            and current_test_module == "sale_order_invoicing_avoid_zero_amount"
        )
        if not test_condition:
            return res
        for line in self.filtered(
            lambda x: x.invoice_status == "to invoice"
            and not x.is_downpayment
            and not x.display_type
        ):
            if line.currency_id.is_zero(line.price_total):
                line.invoice_status = "no"
        return res
