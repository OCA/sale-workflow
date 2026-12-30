# Copyright 2018-2026 Tecnativa - Carlos Dauden
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from unittest.mock import patch

from odoo import Command
from odoo.tests import Form, tagged

from odoo.addons.base.tests.common import BaseCommon


@tagged("post_install", "-at_install")
class TestSaleOrder(BaseCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Remove this variable in v16 and put instead:
        # from odoo.addons.base.tests.common import DISABLED_MAIL_CONTEXT
        cls.product_uom_kg = cls.env.ref("uom.product_uom_kgm")
        cls.product_uom_gram = cls.env.ref("uom.product_uom_gram")
        cls.product_uom_unit = cls.env.ref("uom.product_uom_unit")
        cls.product = cls.env["product.product"].create(
            {
                "name": "test",
                "uom_id": cls.product_uom_kg.id,
                "uom_po_id": cls.product_uom_kg.id,
                "list_price": 1000,
            }
        )
        # Set secondary uom on product template
        cls.product.product_tmpl_id.write(
            {
                "secondary_uom_ids": [
                    Command.create(
                        {
                            "name": "unit-500",
                            "uom_id": cls.product_uom_unit.id,
                            "factor": 0.5,
                        },
                    )
                ],
            }
        )
        cls.secondary_unit = cls.env["product.secondary.unit"].search(
            [("product_tmpl_id", "=", cls.product.product_tmpl_id.id)]
        )
        cls.product.sale_secondary_uom_id = cls.secondary_unit.id
        cls.partner = cls.env["res.partner"].create({"name": "test - partner"})
        with Form(cls.env["sale.order"]) as order_form:
            order_form.partner_id = cls.partner
            with order_form.order_line.new() as line_form:
                line_form.product_id = cls.product
                line_form.product_uom_qty = 1
        cls.order = order_form.save()

    def test_onchange_secondary_uom(self):
        self.order.order_line.write(
            {"secondary_uom_id": self.secondary_unit.id, "secondary_uom_qty": 5}
        )
        self.order.order_line._compute_product_uom_qty()
        self.assertEqual(self.order.order_line.product_uom_qty, 2.5)

    def test_onchange_secondary_unit_product_uom_qty(self):
        self.order.order_line.update(
            {"secondary_uom_id": self.secondary_unit.id, "product_uom_qty": 3.5}
        )
        self.assertEqual(self.order.order_line.secondary_uom_qty, 7.0)

    def test_packaging_qty_updates_quantities(self):
        # Regression: changing the number of packages must propagate to both
        # product_uom_qty and secondary_uom_qty, also on a programmatic write.
        packaging = self.env["product.packaging"].create(
            {"name": "box-10", "product_id": self.product.id, "qty": 10.0}
        )
        line = self.order.order_line
        line.secondary_uom_id = self.secondary_unit.id
        line.write({"product_packaging_id": packaging.id, "product_packaging_qty": 2})
        self.assertEqual(line.product_uom_qty, 20.0)
        self.assertEqual(line.secondary_uom_qty, 40.0)

    def test_packaging_then_secondary_onchange_no_regression(self):
        # Secondary unit and packaging fields are only shown to these groups.
        self.env.user.groups_id |= self.env.ref("uom.group_uom")
        self.env.user.groups_id |= self.env.ref("product.group_stock_packaging")
        packaging = self.env["product.packaging"].create(
            {"name": "box-10", "product_id": self.product.id, "qty": 10.0}
        )
        with Form(self.order) as order_form:
            with order_form.order_line.edit(0) as line:
                line.secondary_uom_id = self.secondary_unit
                # Match the packaging size first so the "you should sell N"
                # onchange warning does not fire when assigning the packaging.
                line.product_uom_qty = 10
                line.product_packaging_id = packaging
                line.product_packaging_qty = 2
                self.assertEqual(line.product_uom_qty, 20.0)
                self.assertEqual(line.secondary_uom_qty, 40.0)
                line.secondary_uom_qty = 60.0
                self.assertEqual(line.product_uom_qty, 30.0)

    def test_default_secondary_unit(self):
        self.order.order_line._onchange_product_id_warning()
        self.assertEqual(self.order.order_line.secondary_uom_id, self.secondary_unit)

    def test_onchange_order_product_uom(self):
        self.order.order_line.update(
            {
                "secondary_uom_id": self.secondary_unit.id,
                "product_uom": self.product_uom_gram.id,
                "product_uom_qty": 3500.00,
            }
        )
        self.assertEqual(self.order.order_line.secondary_uom_qty, 7.0)

    def test_independent_type(self):
        # dependent type is already tested as dependency_type by default
        self.order.order_line.secondary_uom_id = self.secondary_unit.id
        self.order.order_line.secondary_uom_id.write({"dependency_type": "independent"})

        # Remember previous UoM quantity for avoiding interactions with other modules
        # Force product_uom_qty too to avoid that product_secondary_unit
        # _compute_helper_target_field_qty break process when product_uom_qty == 0
        previous_uom_qty = self.order.order_line.product_uom_qty = 9
        self.order.order_line.write({"secondary_uom_qty": 2})
        self.assertEqual(self.order.order_line.product_uom_qty, previous_uom_qty)
        self.assertEqual(self.order.order_line.secondary_uom_qty, 2)

        self.order.order_line.write({"product_uom_qty": 17})
        self.assertEqual(self.order.order_line.secondary_uom_qty, 2)
        self.assertEqual(self.order.order_line.product_uom_qty, 17)

    def test_secondary_uom_unit_price(self):
        # Remove secondary uom in sale line to do a complete test of secondary price
        self.order.order_line.secondary_uom_id = False
        self.assertEqual(self.order.order_line.secondary_uom_unit_price, 0)
        self.order.order_line.update(
            {"secondary_uom_id": self.secondary_unit.id, "product_uom_qty": 2}
        )

        self.assertEqual(self.order.order_line.secondary_uom_qty, 4)
        self.assertEqual(self.order.order_line.secondary_uom_unit_price, 500)

        self.order.order_line.write({"product_uom_qty": 8})
        self.assertEqual(self.order.order_line.secondary_uom_qty, 16)
        self.assertEqual(self.order.order_line.secondary_uom_unit_price, 500)
        self.assertEqual(self.order.order_line.price_subtotal, 8000)

    def test_report_secondary_unit(self):
        self.env.user.groups_id += self.env.ref("uom.group_uom")
        self.order.order_line.secondary_uom_id = self.secondary_unit

        def _compute_display_name(units):
            units.display_name = "Half kilo"

        # Another name than the default one, which the report used to repeat
        with patch.object(
            type(self.secondary_unit), "_compute_display_name", _compute_display_name
        ):
            self.secondary_unit.invalidate_recordset(["display_name"])
            html = (
                self.env["ir.actions.report"]
                ._render_qweb_html("sale.action_report_saleorder", self.order.ids)[0]
                .decode()
            )
        self.assertIn("Half kilo-kg", html)
