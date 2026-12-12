# Copyright 2026 Goodahead
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import models


class StockReturnPicking(models.TransientModel):
    _inherit = "stock.return.picking"

    def _prepare_picking_default_values_based_on(self, picking):
        # Returns and exchanges are copies of the delivery: never auto-ship them.
        vals = super()._prepare_picking_default_values_based_on(picking)
        vals["auto_ship"] = False
        return vals
