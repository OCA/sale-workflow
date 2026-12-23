# Copyright 2026 KMEE
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from unittest.mock import patch

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import JsonRpcException, tagged
from odoo.tools import mute_logger

from odoo.addons.account_payment.tests.common import AccountPaymentCommon
from odoo.addons.payment.tests.http_common import PaymentHttpCommon
from odoo.addons.sale.tests.common import SaleCommon


@tagged("post_install", "-at_install")
class TestSaleInstallmentSurcharge(AccountPaymentCommon, SaleCommon, PaymentHttpCommon):
    chart_template = "generic_coa"

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        provider_class = type(cls.env["payment.provider"])
        compute_support = provider_class._compute_feature_support_fields

        def _compute_feature_support_fields(self):
            compute_support(self)
            self.filtered(lambda p: p.code == "none").update(
                {"support_installments": True}
            )

        cls.classPatch(
            provider_class,
            "_compute_feature_support_fields",
            _compute_feature_support_fields,
        )
        cls.provider.invalidate_recordset(["support_installments"])
        cls.currency = cls.sale_order.currency_id
        cls.partner = cls.sale_order.partner_invoice_id
        cls.sale_order.order_line[1:].unlink()
        cls.sale_order.order_line.write(
            {"product_uom_qty": 1, "price_unit": 1200.0, "tax_id": [Command.clear()]}
        )
        cls.surcharge_product = cls.env.ref(
            "account_payment_installment.product_installment_surcharge"
        )
        cls.plan = cls.env["payment.installment.plan"].create(
            {
                "name": "Up to 12x",
                "provider_ids": [Command.set(cls.provider.ids)],
                "payment_method_ids": [Command.set(cls.payment_method.ids)],
                "currency_id": cls.currency.id,
                "line_ids": [
                    Command.create({"installments": 3}),
                    Command.create(
                        {
                            "installments": 6,
                            "interest_percent": 5.0,
                            "interest_bearer": "company",
                        }
                    ),
                    Command.create({"installments": 10, "interest_percent": 8.0}),
                    Command.create(
                        {
                            "installments": 12,
                            "interest_percent": 10.0,
                            "interest_charged_by": "merchant",
                        }
                    ),
                ],
            }
        )

    def _options(self, amount, sale_order_id=None):
        options = self.provider._get_document_installment_options(
            self.payment_method, amount, self.currency, sale_order_id=sale_order_id
        )
        return [o["installments"] for o in options]

    def _pay(self, amount=None, **extra):
        order = self.sale_order
        route_values = {
            "provider_id": self.provider.id,
            "payment_method_id": self.payment_method_id,
            "token_id": None,
            "amount": order.amount_total if amount is None else amount,
            "flow": "direct",
            "tokenization_requested": False,
            "landing_route": order.get_portal_url(),
            "access_token": order._portal_ensure_token(),
            **extra,
        }
        with mute_logger("odoo.addons.payment.models.payment_transaction"):
            processing_values = self._get_processing_values(
                tx_route=f"/my/orders/{order.id}/transaction", **route_values
            )
        order.invalidate_recordset()
        return self._get_tx(processing_values["reference"])

    def test_surcharge_options_are_only_offered_for_the_whole_order(self):
        order_id = self.sale_order.id
        self.assertEqual(self._options(1200.0, order_id), [1, 3, 6, 10, 12])
        self.assertEqual(self._options(600.0, order_id), [1, 3, 6, 10])
        self.assertEqual(self._options(1200.0), [1, 3, 6, 10])

    def test_selector_on_the_order_portal_offers_the_surcharge_option(self):
        order = self.sale_order
        order.write({"require_signature": False, "require_payment": True})
        response = self.url_open(order.get_portal_url())
        self.assertEqual(response.status_code, 200)
        self.assertIn('name="o_payment_installments"', response.text)
        self.assertIn('value="12"', response.text)

    def test_order_is_untouched_until_the_payment_is_confirmed(self):
        tx = self._pay(installments=12)
        order = self.sale_order
        self.assertEqual(tx.amount, 1320.0)
        self.assertEqual(tx.amount_charged, 1320.0)
        self.assertEqual(tx.installment_amount, 110.0)
        self.assertEqual(tx.installment_interest_charged_by, "merchant")
        self.assertFalse(order._get_installment_surcharge_lines())
        self.assertEqual(order.amount_total, 1200.0)
        tx._set_canceled()
        tx._post_process()
        self.assertFalse(order._get_installment_surcharge_lines())
        self.assertEqual(order.state, "draft")
        # A new attempt is charged the same, not a partial payment of a new total.
        tx = self._pay(installments=12)
        self.assertEqual(tx.amount, 1320.0)
        tx = self._pay()
        self.assertEqual(tx.amount, 1200.0)
        self.assertEqual(tx.installments, 1)

    def test_confirmed_payment_adds_the_surcharge_and_confirms_the_order(self):
        self.enable_post_process_patcher = False
        tx = self._pay(installments=12)
        tx._set_done()
        tx._post_process()
        order = self.sale_order
        line = order._get_installment_surcharge_lines()
        self.assertEqual(line.product_id, self.surcharge_product)
        self.assertEqual(line.price_total, 120.0)
        self.assertIn("12x", line.name)
        self.assertEqual(order.amount_total, 1320.0)
        self.assertEqual(order.state, "sale")
        invoice = order._create_invoices()
        self.assertEqual(invoice.amount_total, 1320.0)
        self.assertFalse(order.copy()._get_installment_surcharge_lines())

    def test_total_paid_above_the_amount_keeps_the_surcharge_of_the_order(self):
        """The provider adds its own interest to what the payer is charged and
        records it in `amount_charged`: the surcharge of the order is the
        interest of the company, and the order is confirmed."""
        self.enable_post_process_patcher = False
        tx = self._pay(installments=12)
        tx.amount_charged = 1500.0
        tx._set_done()
        tx._post_process()
        order = self.sale_order
        self.assertEqual(order._get_installment_surcharge_lines().price_total, 120.0)
        self.assertEqual(order.amount_total, 1320.0)
        self.assertEqual(order.state, "sale")

    def test_surcharge_with_taxes_adds_what_the_payer_was_shown(self):
        tax = self.env["account.tax"].create(
            {"name": "Tax 10%", "amount": 10.0, "amount_type": "percent"}
        )
        self.surcharge_product.taxes_id = [Command.set(tax.ids)]
        tx = self._pay(installments=12)
        tx._set_done()
        tx._check_amount_and_confirm_order()
        order = self.sale_order
        self.assertEqual(order._get_installment_surcharge_lines().price_total, 120.0)
        self.assertEqual(order.amount_total, 1320.0)
        self.assertEqual(order.state, "sale")

    def test_surcharge_with_taxes_never_exceeds_what_was_paid(self):
        """No price with a 10% tax gives a total of 0.05: the line takes the
        closest total below it, so that the payment covers the order."""
        tax = self.env["account.tax"].create(
            {"name": "Tax 10%", "amount": 10.0, "amount_type": "percent"}
        )
        self.surcharge_product.taxes_id = [Command.set(tax.ids)]
        order = self.sale_order
        total_before = order.amount_total
        order._set_installment_surcharge(self.surcharge_product, 12, 0.05)
        added = order.currency_id.round(order.amount_total - total_before)
        self.assertLessEqual(added, 0.05)
        self.assertGreaterEqual(added, 0.04)

    def test_order_confirmed_meanwhile_is_told_about_the_surcharge(self):
        self.enable_post_process_patcher = False
        tx = self._pay(installments=12)
        order = self.sale_order
        order.action_confirm()
        tx._set_done()
        tx._post_process()
        self.assertFalse(order._get_installment_surcharge_lines())
        messages = "".join(order.message_ids.mapped("body"))
        self.assertIn("no longer a quotation", messages)
        self.assertIn(tx.reference, messages)

    def test_failure_adding_the_surcharge_does_not_undo_the_post_processing(self):
        self.enable_post_process_patcher = False
        tx = self._pay(installments=12)
        order = self.sale_order
        order_class = type(order)
        with (
            patch.object(
                order_class,
                "_set_installment_surcharge",
                side_effect=UserError("No account"),
            ),
            self.assertLogs(
                "odoo.addons.sale_payment_installment.models.payment_transaction",
                level="ERROR",
            ),
        ):
            tx._set_done()
            tx._post_process()
        self.assertEqual(tx.state, "done")
        self.assertFalse(order._get_installment_surcharge_lines())
        messages = "".join(order.message_ids.mapped("body"))
        self.assertIn("could not be added", messages)
        self.assertIn("No account", messages)

    def test_interest_of_the_provider_or_of_the_company_leaves_the_order_alone(self):
        tx = self._pay(installments=10)
        self.assertEqual(tx.amount, 1200.0)
        self.assertEqual(tx.amount_charged, 1296.0)
        self.assertFalse(tx.installment_interest_charged_by)
        tx = self._pay(installments=6)
        self.assertEqual(tx.amount, 1200.0)
        self.assertEqual(tx.amount_charged, 1200.0)
        tx._set_done()
        tx._check_amount_and_confirm_order()
        self.assertFalse(self.sale_order._get_installment_surcharge_lines())
        self.assertEqual(self.sale_order.state, "sale")

    @mute_logger("odoo.http")
    def test_partial_payment_cannot_take_the_surcharge(self):
        with self.assertRaises(JsonRpcException):
            self._pay(amount=600.0, installments=12)
        tx = self._pay(amount=600.0, installments=3)
        self.assertEqual(tx.amount, 600.0)
        self.assertEqual(tx.installment_amount, 200.0)

    def test_order_takes_a_single_surcharge_before_confirmation(self):
        order = self.sale_order
        self.assertTrue(order._can_take_installment_surcharge(1200.0))
        with self.assertRaises(UserError):
            order._set_installment_surcharge(self.env["product.product"], 12, 120.0)
        self.assertFalse(
            order._set_installment_surcharge(self.surcharge_product, 12, 0.0)
        )
        line = order._set_installment_surcharge(self.surcharge_product, 12, 120.0)
        self.assertTrue(line._is_not_sellable_line())
        self.assertFalse(order._can_take_installment_surcharge())
        order._get_installment_surcharge_lines().unlink()
        order.action_confirm()
        self.assertFalse(order._can_take_installment_surcharge())
