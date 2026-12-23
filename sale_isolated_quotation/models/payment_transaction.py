# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from odoo import models


class PaymentTransaction(models.Model):
    _inherit = "payment.transaction"

    def _check_amount_and_confirm_order(self):
        """Accept a paid quotation instead of confirming it.

        The quotation stays a quotation, to be converted to an order.
        """
        quotation_txs = self.filtered(
            lambda tx: len(tx.sale_order_ids) == 1
            and not tx.sale_order_ids.order_sequence
            and tx.sale_order_ids.state in ("draft", "sent")
        )
        for tx in quotation_txs:
            if tx.sale_order_ids._is_confirmation_amount_reached():
                tx.sale_order_ids._accept_quotation()
        return super(
            PaymentTransaction, self - quotation_txs
        )._check_amount_and_confirm_order()
