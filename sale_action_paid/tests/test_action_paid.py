# Copyright 2025 BCIM - Jacques-Etienne Baudoux <je@bcim.be>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from odoo import Command

from odoo.addons.account_payment.tests.common import AccountPaymentCommon


class TestActionPaid(AccountPaymentCommon):
    @classmethod
    def get_default_groups(cls):
        # AccountPaymentCommon sets up a dedicated test user with accounting
        # groups only; add the sales groups required to create sale orders.
        groups = super().get_default_groups()
        return groups | cls.quick_ref("sales_team.group_sale_manager")

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.product = cls.env["product.product"].create(
            {
                "name": "test product",
                "invoice_policy": "delivery",
            }
        )
        cls.sale_order = cls.env["sale.order"].create(
            {
                "partner_id": cls.partner.id,
                "order_line": [
                    Command.create(
                        {
                            "product_id": cls.product.id,
                            "product_uom_qty": 1,
                            "price_unit": 100,
                        }
                    )
                ],
            }
        )
        cls.sale_order.state = "sent"
        # Use the sale order currency for the transactions so that they are
        # expressed in the company currency of the accounting setup.
        cls.currency = cls.sale_order.currency_id
        # Deterministic journal/payment method line for the payment created on
        # manual orders (partner property used by the 'Register Payment' defaults)
        cls.partner.property_inbound_payment_method_line_id = (
            cls.inbound_payment_method_line
        )

    def test_action_paid_webshop_order(self):
        """Mark a sent SO with a pending transaction as paid"""
        self.amount = self.sale_order.amount_total
        tx = self._create_transaction(
            flow="direct", state="pending", sale_order_ids=[self.sale_order.id]
        )
        self.assertEqual(tx.state, "pending")
        self.env.company.sale_automatic_invoice = True
        self.sale_order.action_paid()
        self.assertEqual(len(tx), 1)
        self.assertEqual(tx.state, "done")
        self.assertTrue(tx.is_post_processed)
        self.assertEqual(self.sale_order.state, "sale")
        # Check the policy changed to "order" and the invoice is generated
        self.assertEqual(len(tx.invoice_ids), 1)
        self.assertEqual(tx.invoice_ids.state, "posted")
        # Check the payment is generated and linked to the invoice
        self.assertTrue(tx.payment_id)
        self.assertEqual(tx.payment_id.amount, tx.amount)
        self.assertIn(tx.payment_id.state, ("paid", "reconciled"))
        self.assertIn(tx.payment_id, tx.invoice_ids.matched_payment_ids)
        self.assertEqual(
            tx.invoice_ids.payment_state,
            tx.invoice_ids._get_invoice_in_payment_state(),
        )

    def test_action_paid_no_duplicate_payment(self):
        """Check the payment is only created once per transaction"""
        self.amount = self.sale_order.amount_total
        tx = self._create_transaction(
            flow="direct", state="pending", sale_order_ids=[self.sale_order.id]
        )
        self.env.company.sale_automatic_invoice = True
        self.sale_order.action_paid()
        payment = tx.payment_id
        self.assertTrue(payment)
        # A second call must not generate another payment
        self.sale_order._transaction_create_payment(tx)
        self.assertEqual(tx.payment_id, payment)

    def test_action_paid_manual_order(self):
        """Mark a manual SO without a pending transaction as paid"""
        tx = self.sale_order.transaction_ids
        self.assertFalse(tx)
        self.sale_order._action_paid(force_invoice=True)
        self.assertFalse(tx)
        self.assertEqual(self.sale_order.state, "sale")
        invoice = self.sale_order.invoice_ids
        # Check the policy changed to "order" and the invoice is generated
        self.assertEqual(len(invoice), 1)
        self.assertEqual(invoice.state, "posted")
        # A payment is registered and reconciled with the invoice
        payment = invoice.matched_payment_ids
        self.assertEqual(len(payment), 1)
        self.assertIn(payment.state, ("paid", "reconciled"))
        self.assertEqual(payment.amount, invoice.amount_total)
        self.assertEqual(invoice.amount_residual, 0)
        self.assertEqual(invoice.payment_state, invoice._get_invoice_in_payment_state())

    def test_action_paid_confirmed_order(self):
        """Mark a manual confirmed SO as paid"""
        tx = self.sale_order.transaction_ids
        self.assertFalse(tx)
        self.sale_order.action_confirm()
        self.sale_order._action_paid(force_invoice=True)
        self.assertFalse(tx)
        self.assertEqual(self.sale_order.state, "sale")
        invoice = self.sale_order.invoice_ids
        # Check the policy changed to "order" and the invoice is generated
        self.assertEqual(len(invoice), 1)
        self.assertEqual(invoice.state, "posted")
        # A payment is registered and reconciled with the invoice
        payment = invoice.matched_payment_ids
        self.assertEqual(len(payment), 1)
        self.assertIn(payment.state, ("paid", "reconciled"))
        self.assertEqual(payment.amount, invoice.amount_total)
        self.assertEqual(invoice.amount_residual, 0)
        self.assertEqual(invoice.payment_state, invoice._get_invoice_in_payment_state())

    def test_action_paid_downpayment_order(self):
        """Mark a manual confirmed SO with downpayment as paid"""
        wizard = self.sale_order.env["sale.advance.payment.inv"].create(
            {
                "sale_order_ids": self.sale_order,
                "advance_payment_method": "fixed",
                "fixed_amount": 10,
            }
        )
        down_invoice = wizard._create_invoices(self.sale_order)
        down_invoice.action_post()
        self.assertEqual(down_invoice.state, "posted")
        tx = self.sale_order.transaction_ids
        self.assertFalse(tx)
        self.sale_order.action_confirm()
        self.sale_order._action_paid(force_invoice=True)
        self.assertFalse(tx)
        self.assertEqual(self.sale_order.state, "sale")
        invoice = self.sale_order.invoice_ids - down_invoice
        # Check the policy changed to "order" and the invoice is generated
        self.assertEqual(len(invoice), 1)
        self.assertEqual(invoice.state, "posted")
        # A single payment covers the down payment and the final invoice
        invoices = self.sale_order.invoice_ids
        payment = invoices.matched_payment_ids
        self.assertEqual(len(payment), 1)
        self.assertEqual(payment.amount, sum(invoices.mapped("amount_total")))
        for inv in invoices:
            self.assertEqual(inv.amount_residual, 0)
            self.assertEqual(inv.payment_state, inv._get_invoice_in_payment_state())

    def test_action_paid_manual_without_invoice(self):
        """No posted unpaid invoice: no payment is created"""
        payments_before = self.env["account.payment"].search_count([])
        self.sale_order._action_paid(force_invoice=False)
        self.assertEqual(self.sale_order.state, "sale")
        self.assertFalse(self.sale_order.invoice_ids)
        self.assertEqual(self.env["account.payment"].search_count([]), payments_before)

    def test_action_paid_manual_payment_opt_out(self):
        """The payment creation can be disabled with a context key"""
        payments_before = self.env["account.payment"].search_count([])
        self.sale_order.with_context(skip_sale_action_paid_payment=True)._action_paid(
            force_invoice=True
        )
        invoice = self.sale_order.invoice_ids
        self.assertEqual(len(invoice), 1)
        self.assertEqual(invoice.state, "posted")
        self.assertFalse(invoice.matched_payment_ids)
        self.assertEqual(invoice.payment_state, "not_paid")
        self.assertEqual(self.env["account.payment"].search_count([]), payments_before)

    def test_action_paid_manual_no_duplicate_payment(self):
        """A second call on an already paid SO creates no new payment"""
        self.sale_order._action_paid(force_invoice=True)
        payment = self.sale_order.invoice_ids.matched_payment_ids
        self.assertEqual(len(payment), 1)
        payments_before = self.env["account.payment"].search_count([])
        self.sale_order._action_paid(force_invoice=False)
        self.assertEqual(self.env["account.payment"].search_count([]), payments_before)
        self.assertEqual(self.sale_order.invoice_ids.matched_payment_ids, payment)

    def test_action_paid_manual_set_reference(self):
        """The payment reference is set on the SO and on its invoice"""
        # Without wire transfer provider, the name of the SO is used as well
        self.sale_order._action_paid_get_provider().so_reference_type = "so_name"
        self.assertFalse(self.sale_order.reference)
        transactions_before = self.env["payment.transaction"].search_count([])
        self.sale_order._action_paid(force_invoice=True)
        self.assertEqual(self.sale_order.reference, self.sale_order.name)
        invoice = self.sale_order.invoice_ids
        self.assertEqual(invoice.payment_reference, self.sale_order.name)
        # The transaction used to compute the reference is not saved
        self.assertFalse(self.sale_order.transaction_ids)
        self.assertEqual(
            self.env["payment.transaction"].search_count([]), transactions_before
        )
