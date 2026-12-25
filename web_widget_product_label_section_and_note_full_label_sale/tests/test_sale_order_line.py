# Copyright 2026 OncoDNA (https://www.oncodna.com)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from odoo import Command

from odoo.addons.base.tests.common import BaseCommon


class TestSaleOrderLine(BaseCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.product = cls.env["product.product"].create(
            {"name": "Consulting", "type": "service", "invoice_policy": "order"}
        )
        cls.order = cls.env["sale.order"].create(
            {
                "partner_id": cls.partner.id,
                "order_line": [
                    Command.create({"product_id": cls.product.id, "name": "My text"})
                ],
            }
        )

    def test_invoice_keeps_order_line_name(self):
        values = self.order.order_line._prepare_invoice_line()
        self.assertEqual(values["name"], "My text")

    def test_down_payment_keeps_its_name(self):
        """The down payment wizard gives the name of the invoice line."""
        values = self.order.order_line._prepare_invoice_line(name="Down payment of 30%")
        self.assertEqual(values["name"], "Down payment of 30%")
