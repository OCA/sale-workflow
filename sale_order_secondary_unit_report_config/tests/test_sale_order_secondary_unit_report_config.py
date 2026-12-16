# Copyright 2026 Quartile (https://www.quartile.co)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import Command
from odoo.tests import tagged

from odoo.addons.base.tests.common import BaseCommon


@tagged("post_install", "-at_install")
class TestSaleOrderSecondaryUnitReportConfig(BaseCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.user.groups_id |= cls.env.ref("uom.group_uom")
        uom_unit = cls.env.ref("uom.product_uom_unit")
        template = cls.env["product.template"].create(
            {
                "name": "Test Product",
                "uom_id": uom_unit.id,
                "uom_po_id": uom_unit.id,
                "taxes_id": False,
                "secondary_uom_ids": [
                    Command.create(
                        {"name": "Box 12", "uom_id": uom_unit.id, "factor": 12}
                    )
                ],
            }
        )
        cls.product = product = template.product_variant_id
        cls.order = cls.env["sale.order"].create(
            {
                "partner_id": cls.env["res.partner"].create({"name": "Test"}).id,
                "order_line": [
                    Command.create(
                        {
                            "product_id": product.id,
                            "secondary_uom_id": template.secondary_uom_ids.id,
                            "secondary_uom_qty": 3,
                            "product_uom_qty": 36,
                            "price_unit": 7,
                            "tax_id": False,
                        }
                    )
                ],
            }
        )
        cls.company = cls.order.company_id

    def _render(self):
        html = self.env["ir.actions.report"]._render_qweb_html(
            "sale.action_report_saleorder", self.order.ids
        )[0]
        return html.decode()

    def test_report_price_display(self):
        """The report shows the primary price, the secondary one or both."""
        self.assertEqual(self.order.order_line.secondary_uom_unit_price, 84)
        for mode, primary_shown, secondary_shown in (
            ("primary", True, False),
            ("secondary", False, True),
            ("both", True, True),
        ):
            self.company.secondary_uom_price_display_sale = mode
            html = self._render()
            self.assertEqual("7.00" in html, primary_shown, mode)
            self.assertEqual("84.00" in html, secondary_shown, mode)

    def test_report_hide_secondary_qty_column(self):
        """The Second Qty column shows only in primary mode, unless it is hidden."""
        self.assertIn("Second. Qty", self._render())
        self.company.secondary_uom_price_display_sale = "secondary"
        self.assertNotIn("Second. Qty", self._render())
        self.company.secondary_uom_price_display_sale = "primary"
        self.company.hide_secondary_uom_column_sale = True
        self.assertNotIn("Second. Qty", self._render())

    def test_report_secondary_price_with_discounts(self):
        """The secondary price is shown before discount, and only once per line."""
        plain_product = self.env["product.product"].create(
            {"name": "Plain Product", "taxes_id": False}
        )
        line = self.order.order_line
        self.order.order_line = [
            Command.update(line.id, {"discount": 10}),
            Command.create(
                {
                    "product_id": self.product.id,
                    "secondary_uom_id": line.secondary_uom_id.id,
                    "secondary_uom_qty": 3,
                    "product_uom_qty": 36,
                    "price_unit": 7,
                    "discount": -10,
                    "tax_id": False,
                }
            ),
            Command.create(
                {
                    "product_id": plain_product.id,
                    "product_uom_qty": 3,
                    "price_unit": 5,
                    "tax_id": False,
                }
            ),
        ]
        self.company.secondary_uom_price_display_sale = "secondary"
        html = self._render()
        # 84.00 before the 10% discount, 92.40 with the 10% surcharge.
        self.assertIn("84.00", html)
        self.assertNotIn("75.60", html)
        self.assertIn("92.40", html)
        self.assertNotIn("7.70", html)
        self.assertIn("5.00", html)
        self.assertAlmostEqual(
            self.order.order_line[0].get_secondary_uom_report_price(
                apply_discount=True
            ),
            75.6,
        )

    def test_secondary_price_zero_quantity(self):
        """A zero-quantity line falls back on the secondary unit factor."""
        line = self.order.order_line
        line.write({"secondary_uom_qty": 0, "product_uom_qty": 0})
        line.price_unit = 7
        self.assertAlmostEqual(line.get_secondary_uom_report_price(), 84)
