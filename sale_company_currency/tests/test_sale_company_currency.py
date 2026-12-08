from odoo.tests.common import TransactionCase


class TestSaleOrder(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.ref("base.main_company")
        cls.company_currency = cls.company.currency_id
        cls.foreign_currency = (
            cls.env.ref("base.EUR")
            if cls.company_currency != cls.env.ref("base.EUR")
            else cls.env.ref("base.USD")
        )
        cls.foreign_currency.active = True
        # Demo data has rates for the company currency: drop them so the
        # rates of the foreign currency below are relative to 1.0
        cls.company_currency.rate_ids.unlink()
        cls.partner = cls.env.ref("base.res_partner_2")
        cls.product1 = cls.env.ref("product.product_product_4")
        cls.product2 = cls.env.ref("product.product_product_5")
        # On 16.0, sale.order.currency_id is related to the pricelist currency
        cls.pricelist_company = cls._create_pricelist(cls.company_currency)
        cls.pricelist_foreign = cls._create_pricelist(cls.foreign_currency)
        cls.sale_order = cls._create_order(
            cls.pricelist_company, [(cls.product1, 2, 50.0), (cls.product2, 1, 100.0)]
        )

    @classmethod
    def _create_pricelist(cls, currency):
        return cls.env["product.pricelist"].create(
            {
                "name": "Test %s" % currency.name,
                "currency_id": currency.id,
                "company_id": cls.company.id,
            }
        )

    @classmethod
    def _create_order(cls, pricelist, lines):
        return cls.env["sale.order"].create(
            {
                "partner_id": cls.partner.id,
                "company_id": cls.company.id,
                "pricelist_id": pricelist.id,
                "order_line": [
                    (
                        0,
                        0,
                        {
                            "product_id": product.id,
                            "product_uom_qty": qty,
                            "price_unit": price,
                            "tax_id": [(5, 0, 0)],
                        },
                    )
                    for product, qty, price in lines
                ],
            }
        )

    def _set_currency_rate(self, currency, rate, day=None):
        day = day or self.sale_order.date_order.date()
        Rate = self.env["res.currency.rate"]
        Rate.search(
            [
                ("currency_id", "=", currency.id),
                ("name", "=", day),
                ("company_id", "=", self.company.id),
            ]
        ).unlink()
        Rate.create(
            {
                "currency_id": currency.id,
                "name": day,
                "company_id": self.company.id,
                "rate": rate,
            }
        )

    def test_01_amount_total_curr_same_currency(self):
        self.assertEqual(self.sale_order.currency_id, self.company_currency)
        self.assertEqual(
            self.sale_order.amount_total_curr,
            self.sale_order.amount_total,
        )

    def test_02_amount_total_curr_different_currency(self):
        self._set_currency_rate(self.foreign_currency, 0.85)
        self.sale_order.pricelist_id = self.pricelist_foreign
        self.assertEqual(self.sale_order.currency_id, self.foreign_currency)
        expected = self.company_currency.round(
            self.sale_order.amount_total / self.sale_order.currency_rate
        )
        self.assertAlmostEqual(
            self.sale_order.amount_total_curr,
            expected,
            places=2,
            msg="Amount in company currency should be converted using division.",
        )

    def test_03_amount_total_curr_rate_one(self):
        self._set_currency_rate(self.foreign_currency, 1.0)
        self.sale_order.pricelist_id = self.pricelist_foreign
        self.assertEqual(
            self.sale_order.amount_total_curr,
            self.sale_order.amount_total,
        )

    def test_04_amount_total_curr_multiple_orders(self):
        self._set_currency_rate(self.foreign_currency, 0.85)
        sale_order_2 = self._create_order(
            self.pricelist_foreign, [(self.product1, 3, 75.0)]
        )
        self.sale_order.pricelist_id = self.pricelist_foreign
        for order in self.sale_order + sale_order_2:
            self.assertAlmostEqual(
                order.amount_total_curr,
                order.amount_total / order.currency_rate,
                places=2,
            )

    def test_05_recompute_on_date_change(self):
        """currency_rate is stored on the order and only depends on its
        currency, company and date: changing the date recomputes it, and
        amount_total_curr follows."""
        self._set_currency_rate(self.foreign_currency, 0.5, "2025-01-10")
        self._set_currency_rate(self.foreign_currency, 0.25, "2025-02-10")
        self.sale_order.write(
            {
                "pricelist_id": self.pricelist_foreign.id,
                "date_order": "2025-01-10 10:00:00",
            }
        )
        # OCB recomputes the prices when the pricelist changes: assert the
        # conversion relative to the total (a multiplication by the rate
        # would give a half / a quarter of it)
        self.assertEqual(
            self.sale_order.amount_total_curr, self.sale_order.amount_total * 2
        )
        self.sale_order.date_order = "2025-02-10 10:00:00"
        self.assertEqual(
            self.sale_order.amount_total_curr, self.sale_order.amount_total * 4
        )
