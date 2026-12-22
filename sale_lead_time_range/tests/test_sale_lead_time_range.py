# Copyright 2020 Camptocamp SA
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl)
from freezegun import freeze_time

from odoo.tests import TransactionCase


class TestSaleLeadTimeRange(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        cls.so_model = cls.env["sale.order"]
        cls.sol_model = cls.env["sale.order.line"]
        cls.product_model = cls.env["product.product"]

        cls.partner = cls.env["res.partner"].create({"name": "Test Partner"})

        cls.product = cls.product_model.create(
            {
                "name": "Test Product",
                "sale_delay_range_value": 6,
                "sale_delay_range_type": "days",
            }
        )

        cls.sale_order = cls.so_model.create(
            {
                "partner_id": cls.partner.id,
                "date_order": "2024-04-11 10:00:00",
            }
        )
        cls.sale_order_line = cls.sol_model.create(
            {
                "order_id": cls.sale_order.id,
                "product_id": cls.product.id,
            }
        )

    @freeze_time("2024-04-11")
    def test_product_template_sale_delay_time_range(self):
        self.product.sale_delay_range_value = 3
        self.assertEqual(self.product.sale_delay, 3)
        self.product.sale_delay_range_value = 2
        self.product.sale_delay_range_type = "weeks"
        self.assertEqual(self.product.sale_delay, 14)
        self.product.sale_delay_range_value = 4
        self.product.sale_delay_range_type = "months"
        self.assertEqual(self.product.sale_delay, 122)
        self.product.sale_delay_range_value = 1
        self.product.sale_delay_range_type = "years"
        self.assertEqual(self.product.sale_delay, 365)

    @freeze_time("2024-04-11")
    def test_sale_order_line_customer_lead_time_range(self):
        self.sale_order_line.customer_lead_range_value = 2
        self.sale_order_line.customer_lead_range_type = "weeks"
        self.assertEqual(self.sale_order_line.customer_lead, 14)
        self.sale_order_line.customer_lead_range_value = 2
        self.sale_order_line.customer_lead_range_type = "months"
        self.assertEqual(self.sale_order_line.customer_lead, 61)
        self.sale_order_line.customer_lead_range_value = 2
        self.sale_order_line.customer_lead_range_type = "years"
        self.assertEqual(self.sale_order_line.customer_lead, 730)

    @freeze_time("2024-04-11")
    def test_product_fractions(self):
        # 1 month (30 days) + half of the next one (31 days)
        self.product.write(
            {"sale_delay_range_value": 1.5, "sale_delay_range_type": "months"}
        )
        self.assertEqual(self.product.sale_delay, 46)
        self.product.write(
            {"sale_delay_range_value": 0.5, "sale_delay_range_type": "years"}
        )
        self.assertEqual(self.product.sale_delay, 183)
        self.product.sale_delay_range_value = 0
        self.assertEqual(self.product.sale_delay, 0)

    def test_sale_order_line_fractions(self):
        self.sale_order_line.customer_lead_range_value = 1.5
        self.sale_order_line.customer_lead_range_type = "months"
        self.assertEqual(self.sale_order_line.customer_lead, 45.5)
        self.sale_order_line.customer_lead_range_value = 0.5
        self.sale_order_line.customer_lead_range_type = "years"
        self.assertEqual(self.sale_order_line.customer_lead, 182.5)
        self.sale_order_line.customer_lead_range_value = 0
        self.assertEqual(self.sale_order_line.customer_lead, 0)

    def test_sale_order_line_from_product_range(self):
        self.product.write(
            {"sale_delay_range_value": 1.5, "sale_delay_range_type": "months"}
        )
        line = self.sol_model.create(
            {"order_id": self.sale_order.id, "product_id": self.product.id}
        )
        self.assertEqual(line.customer_lead_range_value, 1.5)
        self.assertEqual(line.customer_lead_range_type, "months")
        self.assertEqual(line.customer_lead, 45.5)

    def test_product_sale_delay_resets_range(self):
        self.product.sale_delay = 10
        self.assertEqual(self.product.sale_delay_range_value, 10)
        self.assertEqual(self.product.sale_delay_range_type, "days")
        product = self.product_model.create({"name": "Other", "sale_delay": 5})
        self.assertEqual(product.sale_delay_range_value, 5)
        self.assertEqual(product.sale_delay_range_type, "days")
