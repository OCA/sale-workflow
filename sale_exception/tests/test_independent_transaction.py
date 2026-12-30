# Copyright 2026 360ERP (https://www.360erp.com)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from types import SimpleNamespace
from unittest.mock import patch

from odoo import SUPERUSER_ID, Command
from odoo.api import Environment
from odoo.http import request_var
from odoo.sql_db import db_connect
from odoo.tests import TransactionCase

from odoo.addons.base_exception.exceptions import BaseExceptionError


class TestSaleExceptionIndependentTransaction(TransactionCase):
    """Detect exceptions through two real transactions, as in production.

    The other tests share one connection, or mock the environment of the
    independent transaction, so they do not see what happens when that
    transaction cannot see, or cannot lock, the records to write.

    The data is committed and removed at the end, and the orders are confirmed
    in a transaction of their own (``self.ongoing_env``).
    """

    def setUp(self):
        super().setUp()
        self.dbname = self.env.cr.dbname
        # The cursor commits at the end of the block
        with db_connect(self.dbname).cursor() as cr:
            env = Environment(cr, SUPERUSER_ID, {})
            # Only the rules of the tests must apply
            active_rules = env["exception.rule"].search([])
            active_rules.active = False
            product = env["product.product"].create(
                {"name": "Independent transaction product", "type": "service"}
            )
            partner = env["res.partner"].create(
                {"name": "Independent transaction customer"}
            )
            order = env["sale.order"].create(self._order_values(partner, product))
            rules = env["exception.rule"].create(
                [
                    {
                        "name": "Test order rule",
                        "model": "sale.order",
                        "code": "failed = True",
                        "active": False,
                    },
                    {
                        "name": "Test line rule",
                        "model": "sale.order.line",
                        "code": "failed = True",
                        "active": False,
                    },
                ]
            )
            self.product_id = product.id
            self.partner_id = partner.id
            self.order_id = order.id
            self.order_rule_id, self.line_rule_id = rules.ids
            self.active_rule_ids = active_rules.ids
        self.addCleanup(self._delete_committed)

        self.ongoing_cr = db_connect(self.dbname).cursor()
        self.addCleanup(self.ongoing_cr.close)
        # test_base_exception: use an independent transaction in the tests too
        # Not the superuser: reading a record that the transaction cannot see
        # only raises MissingError when the access rights are checked
        self.ongoing_env = Environment(
            self.ongoing_cr,
            self.env.ref("base.user_admin").id,
            {"test_base_exception": True},
        )
        self.startPatcher(
            patch.object(
                self.registry["sale.order"],
                "_get_exception_lock_timeout",
                lambda records: 100,
            )
        )
        self.startPatcher(
            patch.object(
                self.registry["sale.order.line"],
                "_get_exception_lock_timeout",
                lambda records: 100,
            )
        )

    def _delete_committed(self):
        with db_connect(self.dbname).cursor() as cr:
            cr.execute("SET statement_timeout = 10000")
            env = Environment(cr, SUPERUSER_ID, {})
            env["sale.order"].browse(self.order_id).unlink()
            env["product.product"].browse(self.product_id).product_tmpl_id.unlink()
            env["res.partner"].browse(self.partner_id).unlink()
            env["exception.rule"].browse(
                [self.order_rule_id, self.line_rule_id]
            ).unlink()
            env["exception.rule"].browse(self.active_rule_ids).active = True

    @staticmethod
    def _order_values(partner, product):
        return {
            "partner_id": partner.id,
            "order_line": [
                Command.create({"product_id": product.id, "product_uom_qty": 1})
            ],
        }

    def _activate_rule(self, rule_id):
        with db_connect(self.dbname).cursor() as cr:
            env = Environment(cr, SUPERUSER_ID, {})
            env["exception.rule"].browse(rule_id).active = True

    def _create_ongoing_order(self):
        """An order that only the ongoing transaction can see"""
        return self.ongoing_env["sale.order"].create(
            self._order_values(
                self.ongoing_env["res.partner"].browse(self.partner_id),
                self.ongoing_env["product.product"].browse(self.product_id),
            )
        )

    def _get_stored_exceptions(self):
        """Exceptions of the order and of its line, in a new transaction"""
        with db_connect(self.dbname).cursor() as cr:
            env = Environment(cr, SUPERUSER_ID, {})
            order = env["sale.order"].browse(self.order_id)
            return order.exception_ids.ids, order.order_line.exception_ids.ids

    def _assert_confirm_blocked(self, order):
        # Not assertRaises: it would add a savepoint on the cursor of the test
        try:
            order.action_confirm()
        except BaseExceptionError:
            return
        self.fail("The exceptions did not stop the confirmation")

    def test_created_order_without_exception(self):
        """Created and confirmed at once, e.g. from a task"""
        order = self._create_ongoing_order()
        order.action_confirm()
        self.assertEqual(order.state, "sale")
        self.assertFalse(order.exception_ids)

    def test_created_order_with_order_exception(self):
        self._activate_rule(self.order_rule_id)
        order = self._create_ongoing_order()
        self._assert_confirm_blocked(order)
        self.assertEqual(order.state, "draft")
        self.assertEqual(order.exception_ids.ids, [self.order_rule_id])

    def test_created_order_with_line_exception(self):
        self._activate_rule(self.line_rule_id)
        order = self._create_ongoing_order()
        self._assert_confirm_blocked(order)
        self.assertEqual(order.state, "draft")
        self.assertEqual(order.exception_ids.ids, [self.line_rule_id])
        self.assertEqual(order.order_line.exception_ids.ids, [self.line_rule_id])

    def test_locked_line(self):
        """The ongoing transaction locks the line: the independent one must
        not wait for it forever."""
        self._activate_rule(self.line_rule_id)
        order = self.ongoing_env["sale.order"].browse(self.order_id)
        order.order_line.name = "Locked"
        order.order_line.flush_recordset()
        # Without a lock timeout, fail instead of blocking the tests
        get_cursor = type(self.registry).cursor

        def cursor(registry, *args, **kwargs):
            cr = get_cursor(registry, *args, **kwargs)
            cr.execute("SET LOCAL statement_timeout = 10000")
            return cr

        with patch.object(type(self.registry), "cursor", cursor):
            self._assert_confirm_blocked(order)
        self.ongoing_cr.rollback()
        self.assertEqual(
            self._get_stored_exceptions(), ([self.line_rule_id], [self.line_rule_id])
        )

    def test_locked_order_request_teardown(self):
        """The ongoing transaction locks the order, so its exceptions are
        written after the rollback. In a request, that happens when
        ``request.env`` is already reset, and sale.order reads it."""
        self._activate_rule(self.order_rule_id)
        order = self.ongoing_env["sale.order"].browse(self.order_id)
        order.client_order_ref = "Locked"
        order.flush_recordset()
        self._assert_confirm_blocked(order)
        self.assertEqual(self._get_stored_exceptions(), ([], []))
        token = request_var.set(SimpleNamespace(env=None))
        try:
            self.ongoing_cr.close()
        finally:
            request_var.reset(token)
        self.assertEqual(self._get_stored_exceptions(), ([self.order_rule_id], []))
