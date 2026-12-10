from odoo.tests.common import TransactionCase


class TestSaleOrder(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # currencies
        cls.currency_usd = cls.env.ref("base.USD")
        cls.currency_eur = cls.env.ref("base.EUR")

        # Customer
        cls.partner = cls.env["res.partner"].create({"name": "Test Partner"})

        # Company
        cls.company = cls.env.ref("base.main_company")

        # Products
        cls.product1 = cls.env["product.product"].create(
            {"name": "Test Product 1", "type": "consu"}
        )
        cls.product2 = cls.env["product.product"].create(
            {"name": "Test Product 2", "type": "consu"}
        )

        # Create a sale order with the same currency as the company
        cls.sale_order = cls.env["sale.order"].create(
            {
                "partner_id": cls.partner.id,
                "company_id": cls.company.id,
                "currency_id": cls.currency_usd.id,
                "order_line": [
                    (
                        0,
                        0,
                        {
                            "product_id": cls.product1.id,
                            "product_uom_qty": 2,
                            "price_unit": 50.0,
                        },
                    ),
                    (
                        0,
                        0,
                        {
                            "product_id": cls.product2.id,
                            "product_uom_qty": 1,
                            "price_unit": 100.0,
                        },
                    ),
                ],
            }
        )

    def _set_currency_rate(self, currency, rate):
        today = self.sale_order.date_order.date()
        rate_rec = self.env["res.currency.rate"].search(
            [
                ("currency_id", "=", currency.id),
                ("name", "=", today),
                ("company_id", "=", self.company.id),
            ],
            limit=1,
        )
        if rate_rec:
            rate_rec.rate = rate
        else:
            self.env["res.currency.rate"].create(
                {
                    "currency_id": currency.id,
                    "name": today,
                    "company_id": self.company.id,
                    "rate": rate,
                }
            )

    def test_01_amount_total_curr_same_currency(self):
        self.sale_order.currency_id = self.company.currency_id
        # Force a recompute of amount_total_curr (no manual call)
        self.assertEqual(
            self.sale_order.amount_total_curr,
            self.sale_order.amount_total,
        )

    def test_02_amount_total_curr_different_currency(self):
        self.sale_order.currency_id = self.currency_eur
        # Create rate via res.currency.rate so compute chain is exercised
        self._set_currency_rate(self.currency_eur, 0.85)
        # Flush to trigger recomputes
        self.sale_order.flush_recordset(["amount_total_curr"])
        expected = self.sale_order.amount_total / self.sale_order.currency_rate
        self.assertAlmostEqual(
            self.sale_order.amount_total_curr,
            expected,
            places=2,
            msg="Amount in company currency should be converted using division.",
        )

    def test_03_amount_total_curr_rate_one(self):
        self.sale_order.currency_id = self.currency_eur
        self._set_currency_rate(self.currency_eur, 1.0)
        self.sale_order.flush_recordset(["amount_total_curr"])
        self.assertEqual(
            self.sale_order.amount_total_curr,
            self.sale_order.amount_total,
        )

    def test_04_amount_total_curr_multiple_orders(self):
        sale_order_2 = self.env["sale.order"].create(
            {
                "partner_id": self.partner.id,
                "company_id": self.company.id,
                "currency_id": self.currency_eur.id,
                "order_line": [
                    (
                        0,
                        0,
                        {
                            "product_id": self.product1.id,
                            "product_uom_qty": 3,
                            "price_unit": 75.0,
                        },
                    ),
                ],
            }
        )
        self.sale_order.currency_id = self.currency_eur
        self._set_currency_rate(self.currency_eur, 0.85)

        # Flush all modified orders to trigger recomputes
        orders = self.sale_order + sale_order_2
        orders.flush_recordset(["amount_total_curr"])

        expected_1 = self.sale_order.amount_total / self.sale_order.currency_rate
        expected_2 = sale_order_2.amount_total / sale_order_2.currency_rate

        self.assertAlmostEqual(
            self.sale_order.amount_total_curr,
            expected_1,
            places=2,
        )
        self.assertAlmostEqual(
            sale_order_2.amount_total_curr,
            expected_2,
            places=2,
        )

    def test_05_recompute_on_date_change(self):
        """currency_rate is stored on the order and only depends on its
        currency, company and date: changing the date recomputes it, and
        amount_total_curr follows."""
        Rate = self.env["res.currency.rate"]
        for day, rate in (("2025-01-10", 0.5), ("2025-02-10", 0.25)):
            Rate.search(
                [
                    ("currency_id", "=", self.currency_eur.id),
                    ("company_id", "=", self.company.id),
                    ("name", "=", day),
                ]
            ).unlink()
            Rate.create(
                {
                    "currency_id": self.currency_eur.id,
                    "company_id": self.company.id,
                    "name": day,
                    "rate": rate,
                }
            )
        self.sale_order.write(
            {"currency_id": self.currency_eur.id, "date_order": "2025-01-10 10:00:00"}
        )
        # The total may include taxes depending on the installed modules:
        # assert the conversion relative to it (a multiplication by the rate
        # would give a half / a quarter of it)
        self.assertEqual(
            self.sale_order.amount_total_curr, self.sale_order.amount_total * 2
        )
        self.sale_order.date_order = "2025-02-10 10:00:00"
        self.assertEqual(
            self.sale_order.amount_total_curr, self.sale_order.amount_total * 4
        )
