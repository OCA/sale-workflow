# Copyright 2026 KMEE
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import models


class PaymentProvider(models.Model):
    _inherit = "payment.provider"

    def _can_take_installment_surcharge(
        self, payment_method, amount, sale_order_id=None, **documents
    ):
        order = self.env["sale.order"].sudo().browse(sale_order_id).exists()
        if not order:
            return super()._can_take_installment_surcharge(
                payment_method, amount, **documents
            )
        return bool(
            order._can_take_installment_surcharge(amount)
            and self._get_installment_plan(payment_method).surcharge_product_id
        )

    def _get_installment_surcharge_values(
        self, payment_method, sale_order_id=None, **documents
    ):
        if not sale_order_id:
            return super()._get_installment_surcharge_values(
                payment_method, **documents
            )
        plan = self._get_installment_plan(payment_method)
        return {"installment_surcharge_product_id": plan.surcharge_product_id.id}
