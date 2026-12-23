# Copyright 2021 Camptocamp SA
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html)
from odoo import models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def exception_partner_can_order_manufactured_for(self):
        """Return whether the partner can order all the items in the sale

        Used in a sales exception. Returns true only if the partner set in
        the sales order can buy all the products. This will happen if:
        1. it has a commercial entity that is listed as one of the
           partners for which the products can be manufactured for.
        2. it doesn't have a commercial entity and none of the products
           on the sale order have any restriction.
        """
        self.ensure_one()
        commercial_entity = self.partner_id.commercial_partner_id
        for product in self.order_line.filtered(
            lambda line: not line.display_type
        ).product_id:
            allowed_partners = product.manufactured_for_partner_ids
            if not allowed_partners:
                continue
            # The product has limitations but the partner doesn't have
            # a commercial entity, thus the condition is not fulfilled.
            if not commercial_entity:
                return False
            # The product has limitations and the commercial entity of
            # the partner is not listed as allowed.
            if commercial_entity not in allowed_partners:
                return False
        return True
