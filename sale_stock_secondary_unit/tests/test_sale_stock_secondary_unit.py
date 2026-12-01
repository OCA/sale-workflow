# Copyright 2019 Tecnativa - Sergio Teruel
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import Command
from odoo.tests import Form, TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestSaleStockOrderSecondaryUnit(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Remove this variable in v16 and put instead:
        # from odoo.addons.base.tests.common import DISABLED_MAIL_CONTEXT
        DISABLED_MAIL_CONTEXT = {
            "tracking_disable": True,
            "mail_create_nolog": True,
            "mail_create_nosubscribe": True,
            "mail_notrack": True,
            "no_reset_password": True,
        }
        cls.env = cls.env(context=dict(cls.env.context, **DISABLED_MAIL_CONTEXT))
        cls.warehouse = cls.env.ref("stock.warehouse0")
        cls.product_uom_kg = cls.env.ref("uom.product_uom_kgm")
        cls.product_uom_gram = cls.env.ref("uom.product_uom_gram")
        cls.product_uom_unit = cls.env.ref("uom.product_uom_unit")
        cls.product = cls.env["product.product"].create(
            {
                "name": "test",
                "type": "consu",
                "is_storable": True,
                "uom_id": cls.product_uom_kg.id,
                "uom_po_id": cls.product_uom_kg.id,
            }
        )
        # Set secondary uom on product template
        cls.product.product_tmpl_id.write(
            {
                "secondary_uom_ids": [
                    Command.create(
                        {
                            "name": "unit-700",
                            "uom_id": cls.product_uom_unit.id,
                            "factor": 0.7,
                        }
                    )
                ],
            }
        )
        StockQuant = cls.env["stock.quant"]
        StockQuant.create(
            {
                "product_id": cls.product.id,
                "location_id": cls.warehouse.lot_stock_id.id,
                "quantity": 2000,
            }
        )
        cls.secondary_unit = cls.env["product.secondary.unit"].search(
            [("product_tmpl_id", "=", cls.product.product_tmpl_id.id)]
        )
        cls.product.sale_secondary_uom_id = cls.secondary_unit.id
        # A second product, kept out of the order, to be added from the catalog
        cls.product_2 = cls.env["product.product"].create(
            {
                "name": "test 2",
                "type": "consu",
                "is_storable": True,
                "uom_id": cls.product_uom_kg.id,
                "uom_po_id": cls.product_uom_kg.id,
                "list_price": 100.00,
            }
        )
        cls.product_2.product_tmpl_id.write(
            {
                "secondary_uom_ids": [
                    Command.create(
                        {
                            "name": "unit-700-2",
                            "uom_id": cls.product_uom_unit.id,
                            "factor": 0.7,
                        }
                    )
                ],
            }
        )
        cls.secondary_unit_2 = cls.env["product.secondary.unit"].search(
            [("product_tmpl_id", "=", cls.product_2.product_tmpl_id.id)]
        )
        cls.product_2.sale_secondary_uom_id = cls.secondary_unit_2.id
        StockQuant.create(
            {
                "product_id": cls.product_2.id,
                "location_id": cls.warehouse.lot_stock_id.id,
                "quantity": 2000,
            }
        )
        cls.partner = cls.env["res.partner"].create({"name": "test - partner"})
        so = cls.env["sale.order"].new(
            {
                "partner_id": cls.partner.id,
                "order_line": [
                    Command.create(
                        {
                            "name": cls.product.name,
                            "product_id": cls.product.id,
                            "product_uom_qty": 1,
                            "product_uom": cls.product.uom_id.id,
                            "price_unit": 1000.00,
                        }
                    )
                ],
            }
        )
        so._onchange_partner_id_warning()
        cls.order = cls.env["sale.order"].create(so._convert_to_write(so._cache))

    def test_stock_move_line_secondary_unit(self):
        self.order.order_line.write(
            {"secondary_uom_id": self.secondary_unit.id, "secondary_uom_qty": 5}
        )
        self.order.order_line._onchange_helper_product_uom_for_secondary()
        self.order.action_confirm()
        picking = self.order.picking_ids
        self.assertEqual(picking.move_line_ids.secondary_uom_qty, 5.0)

    def _catalog_line(self, product):
        return self.order.order_line.filtered(lambda line: line.product_id == product)

    def test_catalog_new_line_on_confirmed_order(self):
        """Adding a product from the catalog to a confirmed order must move the
        secondary unit to the generated move, not the secondary quantity into
        the product quantity.
        """
        self.order.action_confirm()
        self.order._update_order_line_info(self.product_2.id, 5)
        line = self._catalog_line(self.product_2)
        self.assertEqual(line.secondary_uom_id, self.secondary_unit_2)
        self.assertEqual(line.secondary_uom_qty, 5.0)
        self.assertEqual(line.product_uom_qty, 3.5)
        self.assertEqual(line.move_ids.secondary_uom_id, self.secondary_unit_2)
        self.assertEqual(line.move_ids.secondary_uom_qty, 5.0)
        self.assertEqual(line.move_ids.product_uom_qty, 3.5)

    def test_catalog_update_line_on_confirmed_order(self):
        """Raising the catalog quantity of an existing line must propagate the
        delta to the moves in both units.
        """
        self.order.action_confirm()
        self.order._update_order_line_info(self.product_2.id, 5)
        self.order._update_order_line_info(self.product_2.id, 8)
        line = self._catalog_line(self.product_2)
        self.assertEqual(line.secondary_uom_qty, 8.0)
        self.assertEqual(line.product_uom_qty, 5.6)
        moves = line.move_ids.filtered(lambda move: move.state != "cancel")
        self.assertEqual(sum(moves.mapped("product_uom_qty")), 5.6)
        self.assertEqual(sum(moves.mapped("secondary_uom_qty")), 8.0)

    def test_write_secondary_uom_qty_propagates_to_pending_move(self):
        """Correcting the piece count on an already-confirmed line (without
        touching the primary quantity) must update the still-pending
        delivery move directly - relaunching the stock rule
        (_action_launch_stock_rule) is a no-op here: it only ever creates
        a new move for a primary-quantity delta, it never touches an
        existing move's secondary_uom_qty (confirmed empirically before
        writing this test).
        """
        self.secondary_unit.dependency_type = "secondary_priority"
        self.order.order_line.write(
            {"secondary_uom_id": self.secondary_unit.id, "secondary_uom_qty": 5}
        )
        self.order.order_line._onchange_helper_product_uom_for_secondary()
        self.order.action_confirm()
        move = self.order.order_line.move_ids.filtered(
            lambda m: m.state not in ("done", "cancel")
        )
        self.assertEqual(move.secondary_uom_qty, 5.0)

        self.order.order_line.write({"secondary_uom_qty": 8})

        self.assertEqual(move.secondary_uom_qty, 8.0)
        # secondary_priority: the primary quantity is still estimated from
        # the corrected count.
        self.assertEqual(move.product_uom_qty, 8 * self.secondary_unit.factor)

    def test_write_secondary_uom_qty_distributes_across_multiple_pending_moves(self):
        """A line already partially processed can have more than one
        pending move at once (e.g. a backorder pick still pending
        alongside an earlier leg not yet processed) - the correction must
        distribute proportionally to each move's current share, not
        silently do nothing because there's more than one.
        """
        self.secondary_unit.dependency_type = "secondary_priority"
        self.order.order_line.write(
            {"secondary_uom_id": self.secondary_unit.id, "secondary_uom_qty": 10}
        )
        self.order.order_line._onchange_helper_product_uom_for_secondary()
        self.order.action_confirm()
        line = self.order.order_line
        move_1 = line.move_ids.filtered(lambda m: m.state not in ("done", "cancel"))
        self.assertEqual(len(move_1), 1)
        move_1.secondary_uom_qty = 6.0  # 60% of the pending total

        move_2 = self.env["stock.move"].create(
            {
                "product_id": line.product_id.id,
                "name": line.product_id.display_name,
                "sale_line_id": line.id,
                "secondary_uom_id": self.secondary_unit.id,
                "secondary_uom_qty": 4.0,  # 40% of the pending total
                "product_uom": line.product_id.uom_id.id,
                "product_uom_qty": move_1.product_uom_qty,
                "location_id": move_1.location_id.id,
                "location_dest_id": move_1.location_dest_id.id,
            }
        )
        move_2._action_confirm()
        pending_moves = line.move_ids.filtered(
            lambda m: m.state not in ("done", "cancel")
        )
        self.assertEqual(len(pending_moves), 2)

        line.write({"secondary_uom_qty": 20})

        self.assertEqual(move_1.secondary_uom_qty, 12.0)
        self.assertEqual(move_2.secondary_uom_qty, 8.0)

    def test_increase_confirmed_line_on_pull_chain(self):
        """Pieces added to a confirmed line reach every move of a pull chain
        once: each move procures its own count (the pieces added), not the
        whole line count again."""
        self.secondary_unit.dependency_type = "secondary_priority"
        warehouse = self.warehouse
        warehouse.delivery_steps = "pick_ship"
        output = warehouse.wh_output_stock_loc_id
        route = self.env["stock.route"].create(
            {
                "name": "Pick + ship with pull rules",
                "sale_selectable": True,
                "rule_ids": [
                    Command.create(
                        {
                            "name": "Stock -> Output",
                            "action": "pull",
                            "procure_method": "make_to_stock",
                            "location_src_id": warehouse.lot_stock_id.id,
                            "location_dest_id": output.id,
                            "picking_type_id": warehouse.pick_type_id.id,
                            "warehouse_id": warehouse.id,
                        }
                    ),
                    Command.create(
                        {
                            "name": "Output -> Customers",
                            "action": "pull",
                            "procure_method": "make_to_order",
                            "location_src_id": output.id,
                            "location_dest_id": self.env.ref(
                                "stock.stock_location_customers"
                            ).id,
                            "picking_type_id": warehouse.out_type_id.id,
                            "warehouse_id": warehouse.id,
                        }
                    ),
                ],
            }
        )
        line = self.order.order_line
        line.write(
            {
                "secondary_uom_id": self.secondary_unit.id,
                "secondary_uom_qty": 6,
                "route_id": route.id,
            }
        )
        line._onchange_helper_product_uom_for_secondary()
        self.order.action_confirm()
        self.assertEqual(len(self.order.picking_ids), 2)

        self.env.user.groups_id |= self.env.ref("uom.group_uom")
        with Form(self.order) as order_form:
            with order_form.order_line.edit(0) as line_form:
                line_form.secondary_uom_qty = 10

        moves = self.order.picking_ids.move_ids
        self.assertEqual(len(moves), 2)
        self.assertEqual(moves.mapped("secondary_uom_qty"), [10.0, 10.0])
        self.assertEqual(moves.mapped("product_uom_qty"), [7.0, 7.0])
