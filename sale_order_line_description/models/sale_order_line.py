# Copyright 2013 Agile Business Group sagl (<http://www.agilebg.com>)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import models


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    def _compute_name(self):
        res = super()._compute_name()
        has_group = self.env.user.has_group(
            "sale_order_line_description.group_use_product_description_per_so_line"
        )
        for line in self:
            if not line.product_id:
                continue
            if has_group and line.product_id.description_sale:
                product = line.product_id
                partner = line.order_id.partner_id
                if partner:
                    product = product.with_context(lang=partner.lang)
                line.name = product.description_sale
        return res

    def _prepare_invoice_line(self, **optional_values):
        res = super()._prepare_invoice_line(**optional_values)
        # Odoo prepends the product name when the description doesn't contain it:
        # keep the description of the order line
        if (
            res.get("display_type") == "product"
            and not self.is_downpayment
            and "name" not in optional_values
            and self.env.user.has_group(
                "sale_order_line_description.group_use_product_description_per_so_line"
            )
        ):
            res["name"] = self.name
        return res
