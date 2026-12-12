# Copyright 2026 Goodahead
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests import Form, tagged

from .common import NOTE_3, NOTE_4, NOTE_5, NOTE_6, NOTE_FAILED, AutoShipCommon

LOGGER = "odoo.addons.sale_stock_auto_ship.models.stock_picking"


@tagged("post_install", "-at_install")
class TestAutoShipJob(AutoShipCommon):
    """The hourly scheduled action and what the warehouse can do by hand."""

    def _flush_tracking(self):
        # Tracking values are created when the cursor is flushed.
        self.env.flush_all()
        self.env.cr.flush()
        self.env.invalidate_all()

    def test_scheduled_action(self):
        cron = self.env.ref("sale_stock_auto_ship.ir_cron_auto_ship")
        self.assertTrue(cron.active)
        self.assertEqual((cron.interval_number, cron.interval_type), (1, "hours"))
        self.assertEqual(cron.code.strip(), "model._cron_auto_ship()")

    def test_a_t06_ships_when_stock_is_there(self):
        self._add_stock(10)
        order = self._confirm_order(qty=5)
        picking = order.picking_ids

        self._run_job()

        self.assertEqual(picking.state, "done")
        self.assertEqual(order.order_line.qty_delivered, 5)
        self.assertEqual(self._on_hand(), 5)
        note_5 = self._notes(order, NOTE_5)
        self.assertEqual(len(note_5), 1)
        self._assert_links_to(note_5, picking)
        self.assertEqual(len(self._notes(picking, NOTE_6)), 1)

    def test_a_t07_waits_when_only_part_is_in_stock(self):
        self._add_stock(2)
        order = self._confirm_order(qty=5)
        picking = order.picking_ids

        self._run_job()

        self.assertNotEqual(picking.state, "done")
        self.assertEqual(picking.move_ids.quantity, 2)
        self.assertEqual(order.order_line.qty_delivered, 0)
        self.assertFalse(self._notes(order, NOTE_5))
        self.assertFalse(self._notes(picking, NOTE_6))

    def test_a_t08_waits_without_stock_ships_after(self):
        order = self._confirm_order(qty=5)
        picking = order.picking_ids

        self._run_job()
        self.assertEqual(picking.state, "confirmed")  # shown as "Waiting"
        self.assertFalse(self._notes(order, NOTE_5))
        self.assertFalse(order.invoice_ids)  # B-T7

        self._add_stock(5)
        self._run_job()
        self.assertEqual(picking.state, "done")
        self.assertEqual(len(self._notes(order, NOTE_5)), 1)

    def test_a_t09_warehouse_holds_a_delivery(self):
        self._add_stock(10)
        order = self._confirm_order()
        picking = order.picking_ids
        # Confirmation and the user's change are separate transactions.
        self._flush_tracking()

        # The warehouse user has no access to sales orders.
        with Form(picking.with_user(self.stock_user)) as picking_form:
            picking_form.auto_ship = False
        self._flush_tracking()
        note_3 = self._notes(order, NOTE_3)
        self.assertEqual(len(note_3), 1)
        self._assert_links_to(note_3, picking)
        self.assertEqual(note_3.author_id, self.stock_user.partner_id)
        tracking = picking.message_ids.tracking_value_ids.filtered(
            lambda t: t.field_id.name == "auto_ship"
        )
        self.assertEqual(len(tracking), 1)

        self._run_job()
        self.assertEqual(picking.state, "assigned")
        self.assertFalse(self._notes(order, NOTE_5))

        with Form(picking.with_user(self.stock_user)) as picking_form:
            picking_form.auto_ship = True
        self.assertEqual(len(self._notes(order, NOTE_4)), 1)
        self.assertEqual(len(self._notes(order, NOTE_3)), 1)

        self._run_job()
        self.assertEqual(picking.state, "done")

    def test_a_t10_warehouse_paused(self):
        self._add_stock(10)
        picking = self._confirm_order().picking_ids

        self.warehouse.auto_ship_allowed = False
        self._run_job()
        self.assertEqual(picking.state, "assigned")
        self.assertTrue(picking.auto_ship)

        self.warehouse.auto_ship_allowed = True
        self._run_job()
        self.assertEqual(picking.state, "done")
        self.assertTrue(picking.auto_ship)

    def test_a_t11_backorder_keeps_the_choice(self):
        self._add_stock(20)
        picking_auto = self._confirm_order(qty=5).picking_ids
        picking_manual = self._confirm_order(qty=5).picking_ids
        picking_manual.with_user(self.stock_user).auto_ship = False

        for picking in picking_auto | picking_manual:
            picking = picking.with_user(self.stock_user)
            picking.move_ids.quantity = 2
            picking.move_ids.picked = True
            action = picking.button_validate()
            Form.from_action(self.env(user=self.stock_user), action).save().process()

        self.assertEqual(picking_auto.state, "done")
        self.assertTrue(picking_auto.backorder_ids.auto_ship)
        self.assertEqual(picking_manual.state, "done")
        self.assertTrue(picking_manual.backorder_ids)
        self.assertFalse(picking_manual.backorder_ids.auto_ship)

    def test_a_t12_manual_validation_still_works(self):
        self._add_stock(10)
        order = self._confirm_order(qty=5)
        picking = order.picking_ids

        picking.with_user(self.stock_user).button_validate()
        self.assertEqual(picking.state, "done")
        self.assertEqual(order.order_line.qty_delivered, 5)

        snapshot = self._snapshot(picking)
        self._run_job()
        self.assertEqual(self._snapshot(picking), snapshot)
        self.assertFalse(self._notes(order, NOTE_5))
        self.assertFalse(self._notes(picking, NOTE_6))
        # Part B still invoices it (B-T2), but nothing claims it was shipped
        # automatically.
        self.assertEqual(order.invoice_status, "invoiced")

    def test_a_t13_running_twice(self):
        self._add_stock(5)
        shipped = self._confirm_order(qty=5)
        waiting = self._confirm_order(qty=5)
        held = self._confirm_order(qty=5)
        held.picking_ids.auto_ship = False
        not_allowed = self._confirm_order(warehouse=self.warehouse_manual)
        records = [
            *(shipped, waiting, held, not_allowed),
            *(shipped | waiting | held | not_allowed).picking_ids,
        ]

        self._run_job()
        self.assertEqual(shipped.picking_ids.state, "done")
        snapshot = self._snapshot(*records)

        self._run_job()
        self.assertEqual(self._snapshot(*records), snapshot)

    def test_return_is_never_auto_ship(self):
        self._add_stock(5)
        picking = self._confirm_order(qty=5).picking_ids
        self._run_job()
        self.assertEqual(picking.state, "done")

        return_form = Form(
            self.env["stock.return.picking"].with_context(
                active_id=picking.id, active_model="stock.picking"
            )
        )
        wizard = return_form.save()
        wizard.product_return_moves.quantity = 5
        action = wizard.action_create_returns()
        return_picking = self.env["stock.picking"].browse(action["res_id"])
        self.assertFalse(return_picking.auto_ship)

    def _patch_validation_error(self, failing, message="Test validation error"):
        picking_class = type(self.env["stock.picking"])
        button_validate = picking_class.button_validate

        def button_validate_failing(pickings):
            if failing in pickings:
                raise UserError(message)
            return button_validate(pickings)

        return patch.object(picking_class, "button_validate", button_validate_failing)

    def test_one_failure_does_not_stop_the_run(self):
        self._add_stock(10)
        failing_order = self._confirm_order(qty=5)
        failing = failing_order.picking_ids
        other = self._confirm_order(qty=5).picking_ids

        with (
            self.assertLogs(LOGGER, "WARNING") as logs,
            self._patch_validation_error(failing),
        ):
            self._run_job()

        self.assertIn(failing.name, logs.output[0])
        self.assertNotEqual(failing.state, "done")
        self.assertFalse(self._notes(failing, NOTE_6))
        self.assertEqual(other.state, "done")
        # The problem is visible, not only in the server log.
        self.assertEqual(failing.auto_ship_error, "Test validation error")
        note = self._notes(failing_order, NOTE_FAILED)
        self.assertEqual(len(note), 1)
        self._assert_links_to(note, failing)
        self.assertIn("Test validation error", note.body)

    def test_failure_is_reported_once_and_cleared(self):
        self._add_stock(10)
        order = self._confirm_order(qty=5)
        picking = order.picking_ids

        with (
            self.assertLogs(LOGGER, "WARNING"),
            self._patch_validation_error(picking),
        ):
            self._run_job()
            self._run_job()
        self.assertEqual(len(self._notes(order, NOTE_FAILED)), 1)

        with (
            self.assertLogs(LOGGER, "WARNING"),
            self._patch_validation_error(picking, "Another error"),
        ):
            self._run_job()
        self.assertEqual(len(self._notes(order, NOTE_FAILED)), 2)
        self.assertEqual(picking.auto_ship_error, "Another error")

        self._run_job()  # the problem is gone
        self.assertEqual(picking.state, "done")
        self.assertFalse(picking.auto_ship_error)

    def test_delivery_locked_by_a_user_is_skipped(self):
        self._add_stock(10)
        order = self._confirm_order(qty=5)
        picking = order.picking_ids
        picking_class = type(self.env["stock.picking"])

        def try_lock_for_update_busy(records, **kwargs):
            return records.browse()

        with patch.object(
            picking_class, "try_lock_for_update", try_lock_for_update_busy
        ):
            self._run_job()
        self.assertEqual(picking.state, "assigned")
        self.assertFalse(picking.auto_ship_error)

        self._run_job()  # next run, once the user is done
        self.assertEqual(picking.state, "done")
