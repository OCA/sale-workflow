# Copyright 2026 Tecnativa - Sergio Teruel
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
from unittest.mock import patch

from psycopg2 import IntegrityError

from odoo import Command
from odoo.api import Environment
from odoo.exceptions import ValidationError
from odoo.sql_db import db_connect
from odoo.tests import TransactionCase, tagged
from odoo.tools import mute_logger

from odoo.addons.base_exception.exceptions import BaseExceptionError


class TestSaleExceptionLockedLines(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, test_base_exception=True))
        cls.rule = cls.env["exception.rule"].create(
            {
                "name": "Big quantity",
                "model": "sale.order.line",
                "exception_type": "by_domain",
                "domain": "[('product_uom_qty', '>', 5)]",
            }
        )
        cls.order = cls.env["sale.order"].create(
            {
                "partner_id": cls.env.ref("base.res_partner_1").id,
                "order_line": [
                    Command.create(
                        {
                            "product_id": cls.env.ref("product.product_product_6").id,
                            "product_uom_qty": 10,
                        }
                    )
                ],
            }
        )

    def test_locked_lines_current_transaction(self):
        lines = self.order.order_line
        postrollback = self.env.cr.postrollback._funcs
        nb_callbacks = len(postrollback)
        rule_info = self.env["exception.rule"]._get_rules_info_for_domain(
            [("id", "=", self.rule.id)]
        )[0]
        with (
            patch.object(type(lines), "_new_cursor_can_lock", return_value=False),
            patch(
                "odoo.addons.sale_exception.models.sale_order_line.Environment"
            ) as mocked_env,
        ):
            self.assertEqual(lines._detect_exceptions(rule_info), self.order)
            mocked_env.assert_not_called()
        self.assertEqual(lines.exception_ids, self.rule)
        # Written again if the transaction is rolled back.
        self.assertEqual(len(postrollback), nb_callbacks + 1)
        postrollback.pop()


class SaleExceptionCommittedOrderCase(TransactionCase):
    """Regression tests: detecting exceptions on rows the ongoing transaction
    already wrote must neither hang forever nor lose the exceptions.

    The second cursor of ``detect_exceptions()`` waits on the row locks held
    by the ongoing transaction, while that transaction waits in Python for
    the second cursor: PostgreSQL cannot see it as a deadlock, so the request
    (and the Odoo worker) hangs until it is killed.

    Row locks only block other connections on rows they can see, so the
    order is created and committed through a separate connection, and
    removed at the end. A ``statement_timeout`` on the second cursors turns
    a regression into a failure instead of a hanging test run.

    All the tests of a class share one REPEATABLE READ transaction, which
    would not see an order committed after it started: each test lives in
    its own class.
    """

    order_state = "draft"

    def setUp(self):
        super().setUp()
        self.env = self.env(context=dict(self.env.context, test_base_exception=True))
        self.real_cr = self._independent_cursor()
        self.addCleanup(self.real_cr.close)
        self.real_env = Environment(self.real_cr, self.env.uid, {})
        self.rule = self.real_env["exception.rule"].create(
            {
                "name": "Self lock test: sold below cost",
                "model": "sale.order.line",
                "exception_type": "by_py_code",
                "code": "failed = obj.price_unit < obj.product_id.standard_price",
            }
        )
        self.product = self.real_env["product.product"].create(
            {
                "name": "Self lock test product",
                "list_price": 20.0,
                "standard_price": 10.0,
            }
        )
        self.order = self.real_env["sale.order"].create(
            {
                "partner_id": self.real_env.ref("base.res_partner_1").id,
                "order_line": [
                    Command.create(
                        {"product_id": self.product.id, "product_uom_qty": 1}
                    )
                ],
            }
        )
        if self.order_state == "sale":
            self.order.action_confirm()
        self.real_cr.commit()
        self.addCleanup(self._remove_committed_records)

    def _independent_cursor(self):
        cr = db_connect(self.env.cr.dbname).cursor()
        cr.execute("SET statement_timeout = 20000")
        return cr

    def _remove_committed_records(self):
        env = self.real_env
        self.real_cr.rollback()
        # Removed first and on its own: a rule left behind would change the
        # outcome of other tests.
        self.rule.with_env(env).unlink()
        self.real_cr.commit()
        order = self.order.with_env(env)
        # With sale_stock the order has deliveries referencing the product.
        pickings = order.picking_ids if "picking_ids" in order._fields else None
        order._action_cancel()
        if pickings:
            pickings.move_ids.unlink()
            pickings.unlink()
        order.unlink()
        self.real_cr.commit()
        product_tmpl = self.product.with_env(env).product_tmpl_id
        try:
            with mute_logger("odoo.sql_db"), self.real_cr.savepoint():
                product_tmpl.unlink()
        except IntegrityError:
            # Other installed modules may still reference it.
            product_tmpl.active = False
        self.real_cr.commit()

    def _sell_below_cost(self, order):
        """Write the line below cost and flush it, so the ongoing transaction
        holds the locks of the line and of the order (its amounts)."""
        order.write(
            {"order_line": [Command.update(order.order_line.id, {"price_unit": 5.0})]}
        )
        self.env.flush_all()


@tagged("post_install", "-at_install")
class TestSaleExceptionConfirmLockedLines(SaleExceptionCommittedOrderCase):
    def test_confirm_after_writing_lines(self):
        order = self.order.with_env(self.env)
        line = order.order_line
        # Rolling back this savepoint, as the request does when the exception
        # is raised to the user, releases the locks of the ongoing
        # transaction before the committed records are removed.
        savepoint = self.env.cr.savepoint()
        self.addCleanup(savepoint.close)
        with patch.object(
            self.registry, "cursor", side_effect=self._independent_cursor
        ):
            self._sell_below_cost(order)
            with self.assertRaises(BaseExceptionError):
                order.action_confirm()
        savepoint.close(rollback=True)
        # The second cursor could not lock the rows, so the exceptions were
        # written in the rolled back transaction...
        self.assertFalse(line.with_env(self.real_env).exception_ids)
        # ...and are written again in a new transaction once it is rolled
        # back, so the exception popup finds them.
        with patch.object(
            self.registry, "cursor", side_effect=self._independent_cursor
        ):
            self.env.cr.postrollback.run()
        self.real_cr.rollback()
        self.assertEqual(line.with_env(self.real_env).exception_ids, self.rule)
        self.assertEqual(order.with_env(self.real_env).exception_ids, self.rule)
        self.assertEqual(order.with_env(self.real_env).state, "draft")


@tagged("post_install", "-at_install")
class TestSaleExceptionEditConfirmedOrder(SaleExceptionCommittedOrderCase):
    order_state = "sale"

    def test_edit_confirmed_order(self):
        order = self.order.with_env(self.env)
        line = order.order_line
        savepoint = self.env.cr.savepoint()
        self.addCleanup(savepoint.close)
        with patch.object(
            self.registry, "cursor", side_effect=self._independent_cursor
        ):
            # Earlier work of the same request that reached the database keeps
            # the line and the order locked (in production, sale_stock flushed
            # the edited lines when updating their stock moves).
            order.write(
                {"order_line": [Command.update(line.id, {"product_uom_qty": 2})]}
            )
            self.env.flush_all()
            # Saving the order runs the constraint after the rows were
            # written: the exceptions are detected in the ongoing transaction.
            with self.assertRaises(ValidationError) as error:
                self._sell_below_cost(order)
        savepoint.close(rollback=True)
        self.assertIn(self.rule.name, str(error.exception))
