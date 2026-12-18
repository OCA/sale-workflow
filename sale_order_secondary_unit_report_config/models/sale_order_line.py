# Copyright 2026 Quartile (https://www.quartile.co)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import models


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    def _get_secondary_uom_report_type(self):
        return "sale"

    def get_secondary_uom_report_price(self, apply_discount=False):
        """Return the report price per secondary unit, discounted if apply_discount."""
        self.ensure_one()
        price = self.price_unit
        # Core prints a surcharge (negative discount) inside the unit price.
        if self.discount < 0 or apply_discount:
            price *= 1 - self.discount / 100.0
        if self.secondary_uom_qty and self.product_uom_qty:
            return price * self.product_uom_qty / self.secondary_uom_qty
        # No quantity to derive it from, as on a zero-quantity line.
        uom_price = self._get_uom_line()._compute_price(price, self._get_product_uom())
        return uom_price * self.secondary_uom_id.factor
