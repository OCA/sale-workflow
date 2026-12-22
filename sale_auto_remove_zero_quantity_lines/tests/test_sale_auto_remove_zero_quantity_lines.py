# Copyright 2024 Camptocamp (<https://www.camptocamp.com>).
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from odoo.tests import TransactionCase

from odoo.addons.base.tests.common import DISABLED_MAIL_CONTEXT


class TestSaleAutoRemoveZeroQuantityLines(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env["base"].with_context(**DISABLED_MAIL_CONTEXT).env
        cls.public_pricelist = cls.env["product.pricelist"].create(
            {
                "name": "Test Public Pricelist",
                "sequence": 1,
            }
        )

    def test_sale_auto_remove_zero_quantity_lines(self):
        self.env.user.company_id.sale_auto_remove_zero_quantity_lines = True
        partner = self.env["res.partner"].create({"name": "Test Partner"})
        p = self.env["product.product"].create({"name": "Test Product"})
        so = self.env["sale.order"].create(
            {
                "partner_id": partner.id,
                "order_line": [
                    (
                        0,
                        0,
                        {
                            "name": p.name,
                            "product_id": p.id,
                            "product_uom_qty": 2,
                            "product_uom_id": p.uom_id.id,
                            "price_unit": p.list_price,
                        },
                    ),
                    (
                        0,
                        0,
                        {
                            "name": p.name,
                            "product_id": p.id,
                            "product_uom_qty": 0,
                            "product_uom_id": p.uom_id.id,
                            "price_unit": p.list_price,
                        },
                    ),
                    (
                        0,
                        0,
                        {
                            "name": "Note test",
                            "display_type": "line_note",
                        },
                    ),
                    (
                        0,
                        0,
                        {
                            "name": "     ",
                            "display_type": "line_note",
                        },
                    ),
                    (
                        0,
                        0,
                        {
                            "name": "     ",
                            "display_type": "line_section",
                        },
                    ),
                ],
                "pricelist_id": self.public_pricelist.id,
            }
        )
        so.action_confirm()
        self.assertEqual(len(so.order_line), 3)
