# Copyright 2026 Goodahead
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import NOTE_7, NOTE_8, AutoShipCommon


@tagged("post_install", "-at_install")
class TestAutoShipInvoice(AutoShipCommon):
    """Automatic invoicing of fully shipped auto-ship orders."""

    def test_b_t01_invoiced_after_automatic_shipping(self):
        self._add_stock(10)
        order = self._confirm_order(qty=5)

        self._run_job()  # ships and invoices in one run

        self.assertEqual(order.picking_ids.state, "done")
        invoice = order.invoice_ids
        self.assertEqual(len(invoice), 1)
        self.assertEqual(invoice.state, "posted")
        self.assertEqual(invoice.move_type, "out_invoice")
        self.assertEqual(order.order_line.qty_invoiced, 5)
        self.assertEqual(order.order_line.qty_invoiced, order.order_line.qty_delivered)
        self.assertEqual(order.invoice_status, "invoiced")
        note_7 = self._notes(order, NOTE_7)
        self.assertEqual(len(note_7), 1)
        self._assert_links_to(note_7, invoice)

    def test_b_t02_invoiced_after_manual_shipping(self):
        self._add_stock(10)
        order = self._confirm_order(qty=5)
        order.picking_ids.with_user(self.stock_user).button_validate()

        self._run_job()

        self.assertEqual(order.invoice_ids.state, "posted")
        self.assertEqual(order.invoice_status, "invoiced")

    def test_b_t03_not_invoiced_when_the_warehouse_took_it_back(self):
        self._add_stock(10)
        order = self._confirm_order(qty=5)
        picking = order.picking_ids.with_user(self.stock_user)
        picking.auto_ship = False
        picking.button_validate()

        self._run_job()

        self.assertEqual(picking.state, "done")
        self.assertFalse(order.invoice_ids)
        self.assertEqual(order.invoice_status, "to invoice")

    def test_b_t04_already_invoiced(self):
        order = self._confirm_order(product=self.product_ordered, qty=5)
        invoice = order._create_invoices()
        invoice.action_post()
        self._add_stock(10, product=self.product_ordered)

        self._run_job()

        self.assertEqual(order.picking_ids.state, "done")
        self.assertEqual(order.invoice_ids, invoice)
        self.assertFalse(self._notes(order, NOTE_7))
        self.assertFalse(self._notes(order, NOTE_8))

    def test_b_t05_invoicing_fails(self):
        self._add_stock(10)
        order = self._confirm_order(qty=5)
        move_class = type(self.env["account.move"])

        def action_post_failing(moves):
            raise UserError(self.env._("Test posting error"))

        logger = "odoo.addons.sale_stock_auto_ship.models.sale_order"
        with (
            patch.object(move_class, "action_post", action_post_failing),
            self.assertLogs(logger, "WARNING"),
        ):
            self._run_job()

        self.assertEqual(order.picking_ids.state, "done")
        self.assertFalse(order.invoice_ids)  # the draft was rolled back too
        self.assertTrue(order.auto_ship_invoice_failed)
        note_8 = self._notes(order, NOTE_8)
        self.assertEqual(len(note_8), 1)
        self.assertIn("Test posting error", note_8.body)
        activity = order.activity_ids
        self.assertEqual(len(activity), 1)
        self.assertEqual(activity.user_id, order.user_id)
        self.assertIn(
            order,
            self.env["sale.order"].search(
                [
                    ("auto_ship_invoice_failed", "=", True),
                    ("invoice_status", "=", "to invoice"),
                ]
            ),
        )

        # Posting works again, but the order is not retried.
        snapshot = self._snapshot(order)
        self._run_job()
        self.assertFalse(order.invoice_ids)
        self.assertEqual(self._snapshot(order), snapshot)

    def test_b_t06_running_twice(self):
        self._add_stock(10)
        order = self._confirm_order(qty=5)

        self._run_job()
        snapshot = self._snapshot(order, order.picking_ids)
        self._run_job()

        self.assertEqual(len(order.invoice_ids), 1)
        self.assertEqual(self._snapshot(order, order.picking_ids), snapshot)

    def test_waits_for_the_backorder(self):
        self._add_stock(10)
        order = self._confirm_order(qty=5)
        picking = order.picking_ids
        picking.move_ids.quantity = 2
        picking.move_ids.picked = True
        picking.with_context(cancel_backorder=False)._action_done()
        backorder = picking.backorder_ids
        self.assertTrue(backorder.auto_ship)

        backorder.action_cancel()
        self.assertFalse(order.invoice_ids)
        self._run_job()
        self.assertEqual(order.invoice_ids.invoice_line_ids.quantity, 2)

    def test_order_locked_by_a_user_is_skipped(self):
        self._add_stock(10)
        order = self._confirm_order(qty=5)
        order.picking_ids.button_validate()
        order_class = type(self.env["sale.order"])

        def try_lock_for_update_busy(records, **kwargs):
            return records.browse()

        with patch.object(order_class, "try_lock_for_update", try_lock_for_update_busy):
            self._run_job()
        self.assertFalse(order.invoice_ids)
        self.assertFalse(order.auto_ship_invoice_failed)

        self._run_job()  # next run, once the user is done
        self.assertEqual(order.invoice_status, "invoiced")
