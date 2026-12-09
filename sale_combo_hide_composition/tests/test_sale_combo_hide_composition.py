# Copyright 2026 Tecnativa - Carlos Dauden
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo.fields import Command
from odoo.tests import HttpCase, tagged

from odoo.addons.sale.tests.common import SaleCommon


@tagged("post_install", "-at_install")
class TestSaleComboHideComposition(HttpCase, SaleCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Tax = cls.env["account.tax"]
        items = cls.env["product.product"]
        for name, price, rate in (
            ("Cheese", 12.0, 4),
            ("Nougat", 5.0, 10),
            ("Wine", 9.0, 21),
        ):
            tax = Tax.create({"name": f"Tax {rate}%", "amount": rate})
            items |= cls._create_product(
                name=name, list_price=price, taxes_id=[Command.set(tax.ids)]
            )
        cls.items = items
        cls.combos = cls.env["product.combo"].create(
            [
                {
                    "name": f"Hamper {item.name}",
                    "combo_item_ids": [Command.create({"product_id": item.id})],
                }
                for item in items
            ]
        )
        cls.hamper = cls._create_product(
            name="Christmas Hamper",
            type="combo",
            list_price=26.0,
            combo_ids=[Command.set(cls.combos.ids)],
            combo_hide_composition=True,
        )
        # Records the combo configurator saves from the order form
        cls.order = cls.env["sale.order"].create(
            {"partner_id": cls.partner.id, "user_id": cls._test_user.id}
        )
        cls.combo_line = cls.env["sale.order.line"].create(
            {
                "order_id": cls.order.id,
                "product_id": cls.hamper.id,
                "product_uom_qty": 2,
            }
        )
        cls.env["sale.order.line"].create(
            [
                {
                    "order_id": cls.order.id,
                    "product_id": combo.combo_item_ids.product_id.id,
                    "product_uom_qty": 2,
                    "combo_item_id": combo.combo_item_ids.id,
                    "linked_line_id": cls.combo_line.id,
                }
                for combo in cls.combos
            ]
        )

    def _assert_grouped_by_tax(self, html):
        for item in self.items:
            self.assertNotIn(item.name, html)
        # Subtotal and unit price of each tax group: 2 hampers
        for amount in ("24.00", "12.00", "10.00", "5.00", "18.00", "9.00"):
            self.assertIn(amount, html)

    def test_quotation_report(self):
        self.assertTrue(self.combo_line.collapse_composition)
        self.assertEqual(self.order._get_order_lines_to_report(), self.combo_line)
        html = str(
            self.env["ir.actions.report"]._render_qweb_html(
                "sale.action_report_saleorder", self.order.ids
            )[0]
        )
        self.assertIn("Christmas Hamper", html)
        for rate in ("4%", "10%", "21%"):
            self.assertIn(f"Tax {rate}", html)
        self._assert_grouped_by_tax(html)

    def test_portal(self):
        self.authenticate(None, None)
        response = self.url_open(self.order.get_portal_url())
        self.assertEqual(response.status_code, 200)
        self._assert_grouped_by_tax(response.text)
