# Copyright 2026 ACSONE SA/NV
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import models


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    def _is_auto_cancellable(self):
        """Tell whether this purchase follows the cancellation of its sales."""
        self.ensure_one()
        return (
            self.company_id.purchase_auto_cancel
            and self.state != "done"
            and all(order.state == "cancel" for order in self._get_sale_orders())
            and not any(move.state == "done" for move in self.order_line.move_ids)
        )
