# Copyright 2026 KMEE
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

import logging

from odoo import fields, models

_logger = logging.getLogger(__name__)


class PaymentTransaction(models.Model):
    _inherit = "payment.transaction"

    installment_surcharge_product_id = fields.Many2one(
        comodel_name="product.product", readonly=True, copy=False
    )

    def _check_amount_and_confirm_order(self):
        """Add the surcharge to the order once its payment is confirmed, so
        that an abandoned or refused payment leaves the order untouched.

        A failure adding the surcharge must not undo the post-processing of a
        payment that was made: it is logged and told on the order."""
        for tx in self.filtered(
            lambda tx: tx.installment_surcharge_product_id
            and len(tx.sale_order_ids) == 1
        ):
            order = tx.sale_order_ids
            if order.state not in ("draft", "sent") or order.locked:
                tx._post_installment_surcharge_message(
                    self.env._(
                        "The order was no longer a quotation when the payment was "
                        "confirmed."
                    )
                )
                continue
            try:
                with self.env.cr.savepoint():
                    order._set_installment_surcharge(
                        tx.installment_surcharge_product_id,
                        tx.installments,
                        tx.installment_interest_amount,
                    )
            except Exception as error:  # pylint: disable=broad-except
                _logger.exception(
                    "Could not add the installment surcharge of the transaction %s "
                    "to the order %s",
                    tx.reference,
                    order.name,
                )
                tx._post_installment_surcharge_message(
                    self.env._("The surcharge line could not be added: %s", error)
                )
        return super()._check_amount_and_confirm_order()

    def _post_installment_surcharge_message(self, reason):
        """Tell the order that the interest paid was not added to it."""
        self.ensure_one()
        self.sale_order_ids.message_post(
            body=self.env._(
                "The payment %(reference)s includes %(amount)s of installment "
                "interest charged by the company, which was not added to the "
                "order. %(reason)s Check the payment.",
                reference=self.reference,
                amount=self.currency_id.format(self.installment_interest_amount),
                reason=reason,
            )
        )
