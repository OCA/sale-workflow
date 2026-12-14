# Copyright 2015 Pedro M. Baeza <pedro.baeza@serviciosbaeza.com>
# Copyright 2016 Vicent Cubells <vicent.cubells@tecnativa.com>
# Copyright 2017 David Vidal <david.vidal@tecnativa.com>
# Copyright 2018 Duc Dao Dong <duc.dd@komit-consulting.com>
# License AGPL-3 - See http://www.gnu.org/licenses/agpl-3.0.html
from odoo import Command

from odoo.addons.base.tests.common import BaseCommon


class TestSaleOrderPriceRecalculation(BaseCommon):
    # Groups of the user BaseCommon runs each test as
    _test_user_groups = (
        "sales_team.group_sale_manager",
        "sale.group_discount_per_so_line",
    )

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        uom_id = cls.env.ref("uom.product_uom_kgm")
        cls.product = cls.env["product.product"].create(
            {
                "name": "Jacket - Color: Black - Size: XL",
                "uom_id": uom_id.id,
                "list_price": 100.0,
            }
        )
        cls.pricelist = cls.env["product.pricelist"].create(
            {
                "name": "Test pricelist",
                "item_ids": [
                    Command.create(
                        {
                            "applied_on": "3_global",
                            "compute_price": "discount",
                            "base": "list_price",
                            "price_discount": 10.0,
                        },
                    ),
                ],
            }
        )
        cls.sale_order = cls.env["sale.order"].create(
            {
                "partner_id": cls.partner.id,
                "partner_invoice_id": cls.partner.id,
                "partner_shipping_id": cls.partner.id,
                "pricelist_id": cls.pricelist.id,
            }
        )
        line_vals = {
            "product_id": cls.product.id,
            "product_template_id": cls.product.product_tmpl_id.id,
            "name": cls.product.name,
            "product_uom_qty": 1.0,
            "product_uom_id": cls.product.uom_id.id,
            "price_unit": cls.product.lst_price,
            "order_id": cls.sale_order.id,
        }
        cls.sale_order_line = cls.env["sale.order.line"].create(line_vals)

    def test_price_recalculation(self):
        self.sale_order_line.write({"price_unit": 150.0, "discount": 0.0})
        self.assertEqual(self.sale_order_line.price_subtotal, 150.0)
        self.sale_order.action_update_prices()
        # List price 100.0 minus the 10% pricelist discount, whether the
        # discount is shown on the line or already applied to the unit price
        self.assertAlmostEqual(self.sale_order_line.price_subtotal, 90.0)
        message = self.sale_order.message_ids[0]
        self.assertIn("Product prices have been recomputed", message.body)
        self.assertIn(self.pricelist.name, message.body)

    def test_price_recalculation_without_pricelist(self):
        self.sale_order.pricelist_id = False
        self.sale_order_line.write({"price_unit": 150.0, "discount": 0.0})
        self.sale_order.action_update_prices()
        # Without pricelist, the product sales price applies
        self.assertAlmostEqual(self.sale_order_line.price_subtotal, 100.0)
        message = self.sale_order.message_ids[0]
        self.assertIn("Product prices have been recomputed.", message.body)
        self.assertNotIn(self.pricelist.name, message.body)

    def test_name_recalculation(self):
        self.sale_order_line.price_unit = 150.0
        initial_price = self.sale_order_line.price_unit
        self.assertEqual(self.sale_order_line.name, self.product.name)
        self.sale_order_line.name = "Custom Jacket"
        self.sale_order.action_update_names()
        self.assertNotEqual("Custom Jacket", self.sale_order_line.name)
        # Check the price wasn't reset
        self.assertEqual(initial_price, self.sale_order_line.price_unit)
