# Copyright 2018 Tecnativa - Sergio Teruel
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import Command
from odoo.tests import Form, tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged("post_install", "-at_install")
class TestSaleElaboration(AccountTestInvoicingCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.user.group_ids += cls.env.ref(
            "sales_team.group_sale_manager"
        ) + cls.env.ref("sales_team.group_sale_salesman")
        cls.Elaboration = cls.env["product.elaboration"]
        cls.ElaborationProfile = cls.env["product.elaboration.profile"]
        cls.category_1 = cls.env["product.category"].create({"name": "Meat"})
        cls.category_2 = cls.env["product.category"].create({"name": "Fish"})
        cls.product = cls.env["product.product"].create(
            {"name": "test", "list_price": 1000}
        )
        cls.product_2 = cls.env["product.product"].create(
            {"name": "test 2", "list_price": 1000}
        )
        cls.product_3 = cls.env["product.product"].create(
            {"name": "test 2", "list_price": 1000}
        )
        cls.product.categ_id = cls.category_1
        cls.product_2.categ_id = cls.category_2
        cls.product_3.categ_id = cls.category_1
        cls.product_elaboration_A = cls.env["product.product"].create(
            {
                "name": "Product Elaboration A",
                "type": "service",
                "list_price": 50.0,
                "invoice_policy": "order",
                "is_elaboration": True,
            }
        )
        cls.product_elaboration_B = cls.env["product.product"].create(
            {
                "name": "Product Elaboration B",
                "type": "service",
                "list_price": 25.0,
                "invoice_policy": "order",
                "is_elaboration": True,
            }
        )
        cls.pricelist = cls.env["product.pricelist"].create({"name": "Test pricelist"})
        cls.partner = cls.env["res.partner"].create(
            {"name": "test - partner", "property_product_pricelist": cls.pricelist.id}
        )
        cls.elaboration_a = cls.Elaboration.create(
            {
                "code": "AA",
                "name": "Elaboration A",
                "product_id": cls.product_elaboration_A.id,
            }
        )
        cls.elaboration_b = cls.Elaboration.create(
            {
                "code": "BB",
                "name": "Elaboration B",
                "product_id": cls.product_elaboration_B.id,
            }
        )
        cls.elaboration_profile_a = cls.ElaborationProfile.create(
            {
                "name": "Elaboration Profile A",
                "elaboration_ids": [
                    Command.set([cls.elaboration_a.id, cls.elaboration_b.id])
                ],
            }
        )
        cls.elaboration_profile_b = cls.ElaborationProfile.create(
            {
                "name": "Elaboration Profile B",
                "elaboration_ids": [Command.set(cls.elaboration_a.ids)],
            }
        )
        cls.product.elaboration_profile_id = cls.elaboration_profile_a
        cls.order = cls._create_sale_order(
            cls, [(cls.product, 10, [cls.elaboration_a])]
        )
        cls.category_1.elaboration_profile_id = cls.elaboration_profile_b
        cls.env.user.group_ids += cls.env.ref("stock.group_adv_location")
        cls.route_elaboration = cls.env["stock.route"].create(
            {"name": "Elaboration route", "sale_selectable": True}
        )
        cls.route_manual = cls.env["stock.route"].create(
            {"name": "Manual route", "sale_selectable": True}
        )
        cls.elaboration_route = cls.Elaboration.create(
            {
                "code": "RR",
                "name": "Routed",
                "product_id": cls.product_elaboration_A.id,
                "route_ids": [Command.set(cls.route_elaboration.ids)],
            }
        )

    def _create_sale_order(self, products_info):
        order_form = Form(self.env["sale.order"])
        order_form.partner_id = self.partner
        for product, qty, elaborations in products_info:
            with order_form.order_line.new() as line_form:
                line_form.product_id = product
                line_form.product_uom_qty = qty
                for elaboration in elaborations:
                    line_form.elaboration_ids.add(elaboration)
        return order_form.save()

    def test_search_elaboration(self):
        elaboration = self.Elaboration.name_search("Elaboration")
        self.assertEqual(len(elaboration), 2)
        elaboration = self.Elaboration.name_search("AA")
        self.assertEqual(len(elaboration), 1)

    def test_sale_elaboration_doesnt_change(self):
        self.order.order_line.elaboration_note = "Some details"
        self.order.order_line.elaboration_ids = self.elaboration_b
        self.assertEqual(self.order.order_line.elaboration_note, "Some details")

    def test_sale_elaboration_onchange_disallow_auto_notes(self):
        self.env["ir.config_parameter"].sudo().set_bool(
            "sale_elaboration.auto_notes", False
        )
        order_form = Form(self.order)
        with order_form.order_line.new() as line_form:
            line_form.product_id = self.product
            line_form.product_uom_qty = 1
            line_form.elaboration_ids.add(self.elaboration_a)
            self.assertFalse(line_form.elaboration_note)

    def test_sale_elaboration(self):
        self.order.action_confirm()
        self.order.picking_ids.move_ids.quantity = 10.0
        self.order.picking_ids._action_done()
        elaboration_lines = self.order.order_line.filtered("is_elaboration")
        self.assertEqual(len(elaboration_lines), 1)
        self.assertEqual(elaboration_lines.price_unit, 50.0)

    def test_sale_elaboration_multi(self):
        self.order.order_line.create(
            {
                "order_id": self.order.id,
                "product_id": self.product_elaboration_A.id,
                "product_uom_qty": 1.0,
                "price_unit": 50.0,
                "is_elaboration": True,
            }
        )
        self.order.action_confirm()
        self.order.picking_ids.move_ids.quantity = 10.0
        self.order.picking_ids._action_done()
        elaboration_lines = self.order.order_line.filtered("is_elaboration")
        self.assertEqual(len(elaboration_lines), 1)
        self.assertEqual(elaboration_lines.product_uom_qty, 11.0)

    def test_invoice_elaboration(self):
        self.order = self._create_sale_order(
            [
                (self.product_elaboration_A, 1, []),
                (self.product_elaboration_B, 1, []),
            ]
        )
        self.order.order_line.filtered(
            lambda line: line.product_id == self.product_elaboration_B
        ).is_elaboration = False
        self.order.action_confirm()
        invoice = self.order._create_invoices()
        so_line_elaboration = self.order.order_line.filtered("is_elaboration")
        so_line_no_elaboration = self.order.order_line - so_line_elaboration
        inv_line_elaboration = invoice.invoice_line_ids.filtered(
            lambda x: x.sale_line_ids == so_line_elaboration
        )
        inv_line_no_elaboration = invoice.invoice_line_ids.filtered(
            lambda x: x.sale_line_ids == so_line_no_elaboration
        )
        self.assertEqual(
            inv_line_elaboration.name,
            f"{self.order.name} - {so_line_elaboration.name}",
        )
        self.assertNotEqual(
            inv_line_no_elaboration.name,
            f"{self.order.name} - {so_line_no_elaboration.name}",
        )

    def test_sale_elaboration_change_product(self):
        self.order.order_line.product_id = self.product_elaboration_A
        self.assertTrue(self.order.order_line.is_elaboration)
        self.order.order_line.product_id = self.product
        self.assertFalse(self.order.order_line.is_elaboration)

    def test_multi_elaboration_per_line(self):
        product2 = self.env["product.product"].create({"name": "product 2"})
        with Form(self.order) as order_form, order_form.order_line.new() as line_form:
            line_form.product_id = product2
            line_form.product_uom_qty = 1
            line_form.elaboration_ids.add(self.elaboration_a)
            line_form.elaboration_ids.add(self.elaboration_b)
        self.order.action_confirm()
        move_ids = self.order.picking_ids.move_ids
        move_line_a = move_ids.filtered(lambda r: r.product_id == self.product)
        move_line_a.quantity = 10.0
        move_line_b = move_ids.filtered(lambda r: r.product_id == product2)
        move_line_b.quantity = 1.0
        self.order.picking_ids._action_done()
        elaboration_lines = self.order.order_line.filtered("is_elaboration")
        self.assertEqual(len(elaboration_lines), 2)
        self.assertEqual(sum(elaboration_lines.mapped("product_uom_qty")), 12.0)

    def test_propagation_from_sale_order_to_stock_move(self):
        with Form(self.order) as order_f:
            # Edit order's line to add custom elaboration note
            with order_f.order_line.edit(0) as line_f:
                line_f.elaboration_note = "Custom note 1"
            # Add a new line with a custom elaboration note, but without elaborations
            with order_f.order_line.new() as line_f:
                line_f.product_id = self.product
                line_f.product_uom_qty = 1
                line_f.elaboration_note = "Custom note 2"
        self.order.action_confirm()
        # Check that the custom elaboration notes are propagated to the stock moves
        self.assertRecordValues(
            self.order.picking_ids.move_ids,
            [
                {
                    "product_id": self.product.id,
                    "elaboration_ids": self.elaboration_a.ids,
                    "elaboration_note": "Custom note 1",
                },
                {
                    "product_id": self.product.id,
                    "elaboration_ids": [],
                    "elaboration_note": "Custom note 2",
                },
            ],
        )

    def test_sale_elaboration_done_move_changes(self):
        self.order.action_confirm()
        self.order.picking_ids.move_ids.quantity = 10.0
        self.order.picking_ids.move_ids.picked = True
        self.order.picking_ids._action_done()
        self.order.picking_ids.move_ids.quantity = 15.0
        elaboration_lines = self.order.order_line.filtered("is_elaboration")
        self.assertEqual(len(elaboration_lines), 1)
        self.assertEqual(elaboration_lines.product_uom_qty, 15.0)

    def test_extra_coverage(self):
        # pre_init_hook
        from ..hooks import pre_init_hook

        pre_init_hook(self.env)
        # Product template create/compute/inverse elaboration_profile_id
        tmpl = self.env["product.template"].create(
            {
                "name": "Template Elab",
                "elaboration_profile_id": self.elaboration_profile_a.id,
            }
        )
        self.assertEqual(tmpl.elaboration_profile_id, self.elaboration_profile_a)
        # Multi-variant template -> elaboration_profile_id = False
        attr = self.env["product.attribute"].create({"name": "Size"})
        val1 = self.env["product.attribute.value"].create(
            {"name": "S", "attribute_id": attr.id}
        )
        val2 = self.env["product.attribute.value"].create(
            {"name": "M", "attribute_id": attr.id}
        )
        tmpl_multi = self.env["product.template"].create(
            {
                "name": "Multi Variant",
                "attribute_line_ids": [
                    Command.create(
                        {
                            "attribute_id": attr.id,
                            "value_ids": [Command.set([val1.id, val2.id])],
                        }
                    )
                ],
            }
        )
        self.assertFalse(tmpl_multi.elaboration_profile_id)
        # Sale order line elaboration_price_unit with pricelist
        self.order.pricelist_id = self.pricelist
        self.assertGreaterEqual(self.order.order_line[0].elaboration_price_unit, 0.0)
        # Stock move computed fields & zero qty_difference on done move
        self.order.action_confirm()
        move = self.order.picking_ids.move_ids
        self.assertEqual(move.sale_id, self.order)
        self.assertEqual(move.salesman_id, self.order.user_id)
        self.assertTrue(move.order_date)
        self.assertTrue(move.sequence_code)
        move.quantity = 10.0
        move.picked = True
        self.order.picking_ids._action_done()
        move.write({"quantity": 10.0})
        # Stock rule without sale_line_id
        rule = self.env["stock.rule"].search([], limit=1)
        if rule:
            vals = rule._get_stock_move_values(
                self.product,
                1.0,
                self.product.uom_id,
                self.order.warehouse_id.lot_stock_id,
                "Test",
                "Test",
                self.order.company_id,
                {
                    "warehouse_id": self.order.warehouse_id,
                    "date_planned": self.order.date_order,
                },
            )
            self.assertNotIn("elaboration_ids", vals)

    def test_route_new_line_elaboration_unset(self):
        order_form = Form(self.order)
        with order_form.order_line.new() as line_form:
            line_form.product_id = self.product
            line_form.elaboration_ids.add(self.elaboration_route)
            self.assertEqual(line_form.route_ids[:], self.route_elaboration)
            # Removed before saving the line
            line_form.elaboration_ids.remove(id=self.elaboration_route.id)
            self.assertFalse(line_form.route_ids)

    def test_route_saved_line_elaboration_unset(self):
        order_form = Form(self.order)
        with order_form.order_line.edit(0) as line_form:
            line_form.elaboration_ids.add(self.elaboration_route)
        order_form.save()
        self.assertEqual(self.order.order_line.route_ids, self.route_elaboration)
        order_form = Form(self.order)
        with order_form.order_line.edit(0) as line_form:
            line_form.elaboration_ids.clear()
        order_form.save()
        self.assertFalse(self.order.order_line.route_ids)

    def test_route_manual_kept(self):
        order_form = Form(self.order)
        with order_form.order_line.edit(0) as line_form:
            line_form.route_ids.add(self.route_manual)
            # Elaborations without route don't touch it
            line_form.elaboration_ids.add(self.elaboration_b)
            self.assertEqual(line_form.route_ids[:], self.route_manual)
            line_form.elaboration_ids.clear()
            self.assertEqual(line_form.route_ids[:], self.route_manual)
        order_form.save()
        self.assertEqual(self.order.order_line.route_ids, self.route_manual)

    def test_route_elaboration_unset_with_write(self):
        line = self.order.order_line
        line.write({"elaboration_ids": [Command.set(self.elaboration_route.ids)]})
        self.assertEqual(line.route_ids, self.route_elaboration)
        line.write({"elaboration_ids": [Command.clear()]})
        self.assertFalse(line.route_ids)

    def test_route_procurement(self):
        line = self.order.order_line
        line.elaboration_ids = self.elaboration_route
        self.assertEqual(line.route_ids, self.route_elaboration)
        self.assertEqual(
            line._prepare_procurement_values()["route_ids"], self.route_elaboration
        )

    def test_route_elaborations_union(self):
        route_2 = self.env["stock.route"].create(
            {"name": "Second route", "sale_selectable": True}
        )
        elaboration_2 = self.Elaboration.create(
            {
                "code": "R2",
                "name": "Routed 2",
                "product_id": self.product_elaboration_B.id,
                "route_ids": [Command.set((self.route_elaboration | route_2).ids)],
            }
        )
        order_form = Form(self.order)
        with order_form.order_line.new() as line_form:
            line_form.product_id = self.product
            line_form.elaboration_ids.add(self.elaboration_route)
            line_form.elaboration_ids.add(elaboration_2)
            # The shared route is set once
            self.assertEqual(len(line_form.route_ids), 2)
            self.assertEqual(line_form.route_ids[:], self.route_elaboration | route_2)
            line_form.elaboration_ids.remove(id=elaboration_2.id)
            self.assertEqual(line_form.route_ids[:], self.route_elaboration)

    def test_route_elaborations_complement(self):
        """Each elaboration route provides one step of the delivery chain"""
        warehouse = self.env["stock.warehouse"].search(
            [("company_id", "=", self.env.company.id)], limit=1
        )
        elaboration_area = self.env["stock.location"].create(
            {"name": "Elaboration area", "location_id": warehouse.view_location_id.id}
        )
        route_deliver = self.env["stock.route"].create(
            {
                "name": "Deliver elaborated",
                "sale_selectable": True,
                "rule_ids": [
                    Command.create(
                        {
                            "name": "Elaboration area to customer",
                            "action": "pull",
                            "location_src_id": elaboration_area.id,
                            "location_dest_id": (
                                self.partner.property_stock_customer.id
                            ),
                            "picking_type_id": warehouse.out_type_id.id,
                            "procure_method": "make_to_order",
                        }
                    )
                ],
            }
        )
        route_prepare = self.env["stock.route"].create(
            {
                "name": "Prepare elaboration",
                "sale_selectable": True,
                "rule_ids": [
                    Command.create(
                        {
                            "name": "Stock to elaboration area",
                            "action": "pull",
                            "location_src_id": warehouse.lot_stock_id.id,
                            "location_dest_id": elaboration_area.id,
                            "picking_type_id": warehouse.int_type_id.id,
                            "procure_method": "make_to_stock",
                        }
                    )
                ],
            }
        )
        elaboration_deliver = self.Elaboration.create(
            {
                "code": "D1",
                "name": "Deliver",
                "product_id": self.product_elaboration_A.id,
                "route_ids": [Command.set(route_deliver.ids)],
            }
        )
        elaboration_prepare = self.Elaboration.create(
            {
                "code": "P1",
                "name": "Prepare",
                "product_id": self.product_elaboration_B.id,
                "route_ids": [Command.set(route_prepare.ids)],
            }
        )
        order = self._create_sale_order(
            [(self.product, 1, [elaboration_deliver, elaboration_prepare])]
        )
        self.assertEqual(order.order_line.route_ids, route_deliver | route_prepare)
        order.action_confirm()
        delivery_move = order.order_line.move_ids.filtered(
            lambda m: m.picking_type_id == warehouse.out_type_id
        )
        self.assertEqual(delivery_move.rule_id.route_id, route_deliver)
        self.assertEqual(delivery_move.location_id, elaboration_area)
        self.assertEqual(delivery_move.move_orig_ids.rule_id.route_id, route_prepare)
        self.assertEqual(
            delivery_move.move_orig_ids.location_id, warehouse.lot_stock_id
        )
