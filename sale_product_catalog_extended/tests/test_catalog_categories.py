# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import Command
from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestCatalogCategories(HttpCase):
    def test_categories_follow_the_last_sales(self):
        """The categories of the search panel are the ones of the products shown,
        also after switching to the last sales."""
        self.env["product.product"].search([]).active = False
        chairs, tables = self.env["product.category"].create(
            [{"name": "Catalog Chairs"}, {"name": "Catalog Tables"}]
        )
        chair, __ = self.env["product.product"].create(
            [
                {"name": "Chair", "type": "service", "categ_id": chairs.id},
                {"name": "Table", "type": "service", "categ_id": tables.id},
            ]
        )
        partner = self.env["res.partner"].create({"name": "Catalog"})
        __, order = self.env["sale.order"].create(
            [
                {
                    "partner_id": partner.id,
                    "order_line": [
                        Command.create({"product_id": chair.id, "qty_delivered": 1})
                    ],
                },
                {"partner_id": partner.id},
            ]
        )
        self.start_tour(
            f"/odoo/action-sale.action_orders/{order.id}",
            "sale_product_catalog_extended_categories",
            login="admin",
        )
