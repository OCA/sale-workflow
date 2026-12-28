# Copyright 2026 360ERP (https://www.360erp.com)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
from odoo import SUPERUSER_ID, Command
from odoo.api import Environment
from odoo.tests import TransactionCase

from odoo.addons.base_exception.exceptions import BaseExceptionError
from odoo.addons.base_exception.tests.common import mock_base_exception_method_env

from .common import mock_detect_exception_method_env


class TestSaleExceptionStaleLineException(TransactionCase):
    """A line exception stored by an earlier check must be removed once the
    line no longer fails.

    The rules on the order are checked before the rules on the lines. The
    exception stored on the order by a line rule used to make the order pass
    raise, so the line rules were never checked again and the order stayed
    blocked after the line was fixed.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.line_rule = cls.env.ref("sale_exception.excep_no_dumping").sudo()
        cls.line_rule.write({"active": True, "is_blocking": True})
        cls.order_rule = cls.env.ref("sale_exception.excep_no_zip").sudo()
        cls.product = cls.env["product.product"].create(
            {"name": "Product with cost", "standard_price": 10.0}
        )
        cls.partner = cls.env["res.partner"].create({"name": "Customer", "zip": "1000"})

    def _create_order(self, price_unit, partner=None):
        return self.env["sale.order"].create(
            {
                "partner_id": (partner or self.partner).id,
                "order_line": [
                    Command.create(
                        {
                            "product_id": self.product.id,
                            "product_uom_qty": 1,
                            "price_unit": price_unit,
                        }
                    )
                ],
            }
        )

    def _confirm(self, orders):
        """Confirm, and return False when the exceptions stop it.

        Not assertRaises: its savepoint would also roll back the exceptions,
        which are written in the ongoing transaction when running tests.
        """
        try:
            orders.action_confirm()
        except BaseExceptionError:
            return False
        return True

    def test_fixed_line_confirms(self):
        order = self._create_order(price_unit=5.0)
        self.assertFalse(self._confirm(order))
        self.assertEqual(order.exception_ids, self.line_rule)
        self.assertEqual(order.order_line.exception_ids, self.line_rule)
        order.order_line.price_unit = 20.0
        self.assertTrue(self._confirm(order))
        self.assertEqual(order.state, "sale")
        self.assertFalse(order.exception_ids)
        self.assertFalse(order.order_line.exception_ids)

    def test_line_still_failing_blocks(self):
        order = self._create_order(price_unit=5.0)
        self.assertFalse(self._confirm(order))
        self.assertFalse(self._confirm(order))
        self.assertEqual(order.state, "draft")
        self.assertEqual(order.exception_ids, self.line_rule)

    def test_blocking_order_rule_still_blocks(self):
        self.order_rule.write({"active": True, "is_blocking": True})
        partner = self.env["res.partner"].create({"name": "No zip"})
        order = self._create_order(price_unit=5.0, partner=partner)
        self.assertFalse(self._confirm(order))
        self.assertEqual(order.exception_ids, self.order_rule | self.line_rule)
        order.order_line.price_unit = 20.0
        self.assertFalse(self._confirm(order))
        self.assertEqual(order.state, "draft")
        # The line rule is checked even though the order rule blocks
        self.assertEqual(order.exception_ids, self.order_rule)
        self.assertFalse(order.order_line.exception_ids)

    def test_new_exception_raises_next_to_ignored_order(self):
        self.line_rule.is_blocking = False
        ignored = self._create_order(price_unit=5.0)
        self.assertFalse(self._confirm(ignored))
        ignored.ignore_exception = True
        order = self._create_order(price_unit=5.0)
        self.assertFalse(self._confirm(ignored | order))
        self.assertEqual(order.exception_ids, self.line_rule)
        self.assertEqual(ignored.state, "draft")
        self.assertEqual(order.state, "draft")

    def test_all_draft_orders_clears_fixed_line(self):
        order = self._create_order(price_unit=5.0)
        self.assertFalse(self._confirm(order))
        order.order_line.price_unit = 20.0
        # Leave out the other draft orders of the database
        self.env["sale.order"].search(
            [("state", "=", "draft"), ("id", "!=", order.id)]
        ).write({"state": "cancel"})
        self.env["sale.order"].test_all_draft_orders()
        self.assertFalse(order.exception_ids)
        self.assertFalse(order.order_line.exception_ids)

    def test_fixed_line_confirms_new_transaction(self):
        """The exceptions are written in a new transaction: the decision to
        raise must read them there, not in the cache of the ongoing one."""
        order = self._create_order(price_unit=5.0)
        self.registry.enter_test_mode(self.cr)
        self.addCleanup(self.registry.leave_test_mode)
        env = self.env(context=dict(self.env.context, test_base_exception=True))
        order = order.with_env(env)
        with self.registry.cursor() as new_cr:
            new_env = Environment(new_cr, SUPERUSER_ID, {"module": "sale_exception"})
            with (
                mock_base_exception_method_env(self, env=new_env),
                mock_detect_exception_method_env(self, env=new_env),
            ):
                self.assertFalse(self._confirm(order))
                self.assertEqual(order.with_env(new_env).exception_ids, self.line_rule)
                order.order_line.price_unit = 20.0
                # Next request: nothing cached yet
                env.invalidate_all()
                self.assertTrue(self._confirm(order))
            new_cr._savepoint = None
            self.assertEqual(order.state, "sale")
            self.assertFalse(order.with_env(new_env).exception_ids)
            self.assertFalse(order.order_line.with_env(new_env).exception_ids)
