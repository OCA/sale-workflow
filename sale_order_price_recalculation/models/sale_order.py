# Copyright 2014 Carlos Sánchez Cifuentes <csanchez@grupovermon.com>
# Copyright 2015-2020 Tecnativa - Pedro M. Baeza
# Copyright 2015 Oihane Crucelaegui <oihanecrucelaegi@avanzosc.es>
# Copyright 2016 Vicent Cubells <vicent.cubells@tecnativa.com>
# Copyright 2017 David Vidal <david.vidal@tecnativa.com>
# Copyright 2023 glueckkanja AG - CRogos
# License AGPL-3 - See http://www.gnu.org/licenses/agpl-3.0.html
from odoo import models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def action_update_prices(self):
        """Recompute the prices of the order lines with the current pricelist.

        Odoo 20.0 removed this action from core (the price update is now only
        triggered by the pricelist onchange), so it is provided here to keep
        the "Recalculate prices" button working.
        """
        for order in self:
            order._recompute_prices()
            if order.pricelist_id:
                message = self.env._(
                    "Product prices have been recomputed according to pricelist %s.",
                    order.pricelist_id._get_html_link(),
                )
            else:
                message = self.env._("Product prices have been recomputed.")
            order.message_post(body=message)
        return True

    def action_update_names(self):
        lines = self.mapped("order_line")
        lines._compute_name()
        return True
