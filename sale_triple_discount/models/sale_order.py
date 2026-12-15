# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def _recompute_prices(self):
        res = super()._recompute_prices()
        # super() resets discount and recomputes it. On saved lines that write goes
        # through triple.discount.mixin.write(), which moves it to discount1. In the
        # form the lines are new records and only the cache changes, so discount1
        # would keep the discount of the previous pricelist.
        lines = self._get_update_prices_lines()
        lines._compute_discount1()
        lines._compute_discount()
        return res
