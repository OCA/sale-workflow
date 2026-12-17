# Copyright 2026 KMEE
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import fields, models


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    is_installment_surcharge = fields.Boolean(copy=False)

    def _is_not_sellable_line(self):
        return self.is_installment_surcharge or super()._is_not_sellable_line()
