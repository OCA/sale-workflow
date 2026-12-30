# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import Command
from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestCatalogAmounts(HttpCase):
    def test_amounts_follow_the_lines(self):
        """The section subtotals and the total of the catalog follow the lines
        added and changed in the pop-up and on the cards of the lines."""
        self.env["product.product"].search([]).active = False
        product_a, product_b, __ = self.env["product.product"].create(
            [
                {
                    "name": f"Catalog Product {name}",
                    "type": "service",
                    "list_price": price,
                    "taxes_id": False,
                }
                for name, price in (("A", 10), ("B", 20), ("C", 40))
            ]
        )
        order = self.env["sale.order"].create(
            {
                "partner_id": self.env["res.partner"].create({"name": "Catalog"}).id,
                "order_line": [
                    Command.create({"product_id": product_a.id, "sequence": 1}),
                    Command.create(
                        {
                            "display_type": "line_section",
                            "name": "Section",
                            "sequence": 2,
                        }
                    ),
                    Command.create({"product_id": product_b.id, "sequence": 3}),
                ],
            }
        )
        self.start_tour(
            f"/odoo/action-sale.action_orders/{order.id}",
            "sale_product_catalog_extended_amounts",
            login="admin",
        )
        self.assertEqual(order.amount_untaxed, 230)
