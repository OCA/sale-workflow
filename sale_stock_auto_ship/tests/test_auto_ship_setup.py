# Copyright 2026 Goodahead
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.exceptions import ValidationError
from odoo.tests import Form, tagged

from .common import NOTE_1, NOTE_2, NOTE_5, NOTE_6, AutoShipCommon


@tagged("post_install", "-at_install")
class TestAutoShipSetup(AutoShipCommon):
    """Customer, quotation, warehouse settings and order confirmation."""

    def test_a_t01_customer_choice_reaches_quotation(self):
        order_form = Form(self.env["sale.order"])
        order_form.partner_id = self.customer
        self.assertTrue(order_form.auto_ship)
        order_form.partner_id = self.customer_manual
        self.assertFalse(order_form.auto_ship)

    def test_customer_contact_follows_company(self):
        contact = self.env["res.partner"].create(
            {"name": "Test Contact A1", "parent_id": self.customer.id}
        )
        self.assertTrue(contact.auto_ship)
        self.assertTrue(self._create_order(partner=contact).auto_ship)

    def test_quotation_choice_can_be_changed(self):
        order = self._create_order()
        order.auto_ship = False
        order.action_confirm()
        self.assertFalse(order.picking_ids.auto_ship)
        self.assertFalse(self._notes(order, "Auto-ship"))

    def test_a_t02_confirmation_allowed_warehouse(self):
        order = self._confirm_order()
        picking = order.picking_ids
        self.assertEqual(len(picking), 1)
        self.assertTrue(picking.auto_ship)
        note = self._notes(order, NOTE_1)
        self.assertEqual(len(note), 1)
        self._assert_links_to(note, picking)
        self.assertEqual(note.subtype_id, self.env.ref("mail.mt_note"))

    def test_a_t03_confirmation_warehouse_not_allowed(self):
        order = self._confirm_order(warehouse=self.warehouse_manual)
        picking = order.picking_ids
        self.assertFalse(picking.auto_ship)
        note = self._notes(order, NOTE_2)
        self.assertEqual(len(note), 1)
        self.assertIn(self.warehouse_manual.name, note.body)
        self._assert_links_to(note, picking)

        self._add_stock(10, warehouse=self.warehouse_manual)
        self._run_job()
        self.assertNotEqual(picking.state, "done")
        self.assertFalse(self._notes(order, NOTE_5))
        # B-T7: nothing invoiced, even once shipped by hand.
        picking.action_assign()
        picking.button_validate()
        self._run_job()
        self.assertFalse(order.invoice_ids)

    def test_a_t04_normal_order(self):
        self._add_stock(10)
        order = self._confirm_order(partner=self.customer_manual)
        picking = order.picking_ids
        self.assertFalse(order.auto_ship)
        self.assertFalse(picking.auto_ship)
        self.assertFalse(self._notes(order, "Auto-ship"))
        self.assertFalse(self._notes(order, "automatically"))

        snapshot = self._snapshot(order, picking)
        self._run_job()
        self.assertEqual(self._snapshot(order, picking), snapshot)
        self.assertEqual(picking.state, "assigned")
        self.assertFalse(self._notes(picking, NOTE_6))
        # B-T7: nothing invoiced, even once shipped by hand.
        picking.button_validate()
        self._run_job()
        self.assertFalse(order.invoice_ids)

    def test_a_t05_warehouse_rule(self):
        two_steps = self.env["stock.warehouse"].create(
            {
                "name": "Test WH Large Items",
                "code": "TWL",
                "delivery_steps": "pick_ship",
            }
        )
        with self.assertRaises(ValidationError):
            two_steps.auto_ship_allowed = True
        with self.assertRaises(ValidationError):
            self.warehouse.delivery_steps = "pick_ship"
        with self.assertRaises(ValidationError):
            self.warehouse.delivery_steps = "pick_pack_ship"

    def test_services_only_order(self):
        order = self._confirm_order(product=self.service, qty=1)
        self.assertFalse(order.picking_ids)
        self.assertFalse(self._notes(order, "Auto-ship"))
