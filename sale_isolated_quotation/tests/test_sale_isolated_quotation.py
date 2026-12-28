# © 2017 Ecosoft (ecosoft.co.th).
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).
import ast

from odoo.exceptions import UserError
from odoo.tests.common import TransactionCase

from ..hooks import uninstall_hook


class TestSaleIsolatedQuotation(TransactionCase):
    def test_quotation_convert_to_order(self):
        """
        - When quotation is converted to order
          - Quotation status changed to 'done' and the quotation is locked
          - New sale.order of order_sequence = True created
        - Quotation can refer to Order and Order can refer to Quotation
        """
        self.quotation.action_convert_to_order()
        self.assertEqual(self.quotation.quotation_state, "done")
        self.assertTrue(self.quotation.locked)
        self.sale_order = self.quotation.order_id
        self.assertNotEqual(self.sale_order.name, "/")
        self.assertTrue(self.sale_order.order_sequence)
        self.assertEqual(self.sale_order.state, "draft")
        self.assertEqual(self.sale_order.partner_id, self.partner)
        self.assertEqual(self.sale_order.quote_id, self.quotation)
        with self.assertRaises(UserError):
            self.sale_order.action_convert_to_order()
        # Make sure name of sale order is not changed
        so_name = self.sale_order.name
        self.sale_order.action_confirm()
        self.assertEqual(self.sale_order.name, so_name)

    def test_sent_quotation_convert_to_order(self):
        self.quotation.state = "sent"
        self.quotation.action_convert_to_order()
        self.assertEqual(self.quotation.quotation_state, "done")
        self.assertTrue(self.quotation.order_id.order_sequence)
        self.assertEqual(self.quotation.order_id.quote_id, self.quotation)

    def test_send_quotation_by_email(self):
        """The quotation is sent with the sale template, with the PDF named after
        the quotation, and is marked as sent."""
        self.quotation.write(
            {
                "order_line": [
                    (0, 0, {"product_id": self.product.id, "product_uom_qty": 1})
                ]
            }
        )
        action = self.quotation.action_quotation_send()
        self.assertEqual(action["res_model"], "mail.compose.message")
        ctx = action["context"]
        self.assertEqual(ctx["default_res_ids"], self.quotation.ids)
        self.assertTrue(ctx["default_template_id"])
        composer = (
            self.env["mail.compose.message"]
            .with_context(**ctx)
            .create({"partner_ids": [(6, 0, self.partner.ids)]})
        )
        composer._action_send_mail()
        self.assertEqual(self.quotation.state, "sent")
        self.assertEqual(self.quotation.quotation_state, "sent")
        self.assertFalse(self.quotation.order_sequence)
        message = self.quotation.message_ids[0]
        self.assertTrue(
            any(
                self.quotation.name.replace("/", "_") in name
                for name in message.attachment_ids.mapped("name")
            )
        )

    def test_signed_quotation_stays_quotation(self):
        """A quotation signed by the customer on the portal is not confirmed:
        it stays a sent quotation and the salesperson converts it to an order.
        """
        self.quotation.write(
            {
                "signed_by": "Customer",
                "order_line": [
                    (0, 0, {"product_id": self.product.id, "product_uom_qty": 1})
                ],
            }
        )
        self.quotation._validate_order()
        self.assertEqual(self.quotation.state, "sent")
        self.assertEqual(self.quotation.quotation_state, "sent")
        self.assertFalse(self.quotation.order_id)
        self.assertIn(
            "accepted the quotation online", str(self.quotation.message_ids[0].body)
        )
        self.quotation.action_convert_to_order()
        self.assertEqual(self.quotation.quotation_state, "done")
        order = self.quotation.order_id
        order._validate_order()
        self.assertEqual(order.state, "sale")

    def test_preview_quotation(self):
        action = self.quotation.action_preview_sale_order()
        self.assertEqual(action["type"], "ir.actions.act_url")

    def test_uninstall_hook(self):
        """ "Test uninstall_hook"""
        actions = [
            "sale.action_quotations_with_onboarding",
            "sale.action_orders",
        ]
        # Check context and domain in action before uninstall this module
        for action_id in actions:
            action = self.env.ref(action_id)
            ctx = ast.literal_eval(action.context)
            dom = ast.literal_eval(action.domain or "{}")
            self.assertTrue("order_sequence" in ctx)
            self.assertTrue("default_order_sequence" in ctx)
            self.assertTrue("order_sequence" in map(lambda d: d[0], dom))
        # Uninstall this module
        uninstall_hook(self.env)
        # Check context and domain in action after uninstall this module
        for action_id in actions:
            action = self.env.ref(action_id)
            ctx = ast.literal_eval(action.context)
            dom = ast.literal_eval(action.domain or "{}")
            self.assertTrue("order_sequence" not in ctx)
            self.assertTrue("default_order_sequence" not in ctx)
            self.assertTrue("order_sequence" not in map(lambda d: d[0], dom))
            if action_id == "sale.action_orders":
                self.assertTrue("state" in map(lambda d: d[0], dom))
            else:
                self.assertTrue("search_default_my_quotation" in ctx)

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env.ref("base.res_partner_2")
        cls.product = cls.env["product.product"].create({"name": "Test service"})
        vals = {
            "partner_id": cls.partner.id,
            "order_sequence": False,
        }
        cls.quotation = cls.env["sale.order"].create(vals)
