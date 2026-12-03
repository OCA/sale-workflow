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
        vals = {
            "partner_id": cls.partner.id,
            "order_sequence": False,
        }
        cls.quotation = cls.env["sale.order"].create(vals)
