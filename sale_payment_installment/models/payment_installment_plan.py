# Copyright 2026 KMEE
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import fields, models


class PaymentInstallmentPlan(models.Model):
    _inherit = "payment.installment.plan"

    surcharge_product_id = fields.Many2one(
        comodel_name="product.product",
        string="Surcharge Product",
        domain="[('type', '=', 'service')]",
        default=lambda self: self.env.ref(
            "account_payment_installment.product_installment_surcharge",
            raise_if_not_found=False,
        ),
        help="Product of the line added to the sales order for the interest "
        "charged by the company; its income account receives the interest.",
    )
