# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from odoo.tests import tagged

from odoo.addons.payment.tests.common import PaymentCommon


@tagged("post_install", "-at_install")
class TestSaleIsolatedQuotationPayment(PaymentCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        product = cls.env["product.product"].create(
            {"name": "Test service", "type": "service", "list_price": 100.0}
        )
        cls.quotation = cls.env["sale.order"].create(
            {
                "partner_id": cls.partner.id,
                "order_sequence": False,
                "order_line": [
                    (0, 0, {"product_id": product.id, "product_uom_qty": 1})
                ],
            }
        )

    def _pay(self, order, reference):
        tx = self._create_transaction(
            flow="redirect",
            reference=reference,
            sale_order_ids=[order.id],
            state="done",
            amount=order.amount_total,
            currency_id=order.currency_id.id,
        )
        return tx._check_amount_and_confirm_order()

    def test_paid_quotation_stays_quotation(self):
        """A quotation paid online is accepted, not confirmed."""
        confirmed = self._pay(self.quotation, "Quotation payment")
        self.assertFalse(confirmed)
        self.assertEqual(self.quotation.state, "sent")
        self.assertFalse(self.quotation.order_id)

    def test_paid_order_is_confirmed(self):
        """A sales order paid online is confirmed as usual."""
        self.quotation.action_convert_to_order()
        order = self.quotation.order_id
        confirmed = self._pay(order, "Order payment")
        self.assertEqual(confirmed, order)
        self.assertEqual(order.state, "sale")
