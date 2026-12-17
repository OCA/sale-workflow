# Copyright 2018 ACSONE SA/NV
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo.tests.common import TransactionCase


class TestDiscountDisplay(TransactionCase):
    def test_sale_discount_value(self):
        product1 = self.env["product.product"].create(
            {"name": "Product TEST", "type": "consu"}
        )
        customer = self.env["res.partner"].create(
            {"name": "Customer TEST", "is_company": False, "email": "test@tes.ttest"}
        )
        so = self.env["sale.order"].create({"partner_id": customer.id})
        self.env["sale.order.line"].create(
            {"order_id": so.id, "product_id": product1.id, "price_unit": 30.75}
        )

        first_line = so.order_line[0]
        first_line.discount = 10
        self.assertAlmostEqual(first_line.price_subtotal_no_discount, 30.75)
        self.assertAlmostEqual(first_line.price_total_no_discount, 35.36)
        self.assertAlmostEqual(first_line.discount_total, 3.53)
        self.assertAlmostEqual(so.price_subtotal_no_discount, 30.75)
        self.assertAlmostEqual(so.price_total_no_discount, 35.36)
        self.assertAlmostEqual(so.discount_total, 3.53)
        self.assertAlmostEqual(so.discount_subtotal, 3.07)

    def test_sale_without_discount_value(self):
        product2 = self.env["product.product"].create(
            {"name": "Product TEST", "type": "consu"}
        )
        customer2 = self.env["res.partner"].create(
            {"name": "Customer TEST", "is_company": False, "email": "test@tes.ttest"}
        )
        so2 = self.env["sale.order"].create({"partner_id": customer2.id})
        self.env["sale.order.line"].create(
            {"order_id": so2.id, "product_id": product2.id, "price_unit": 30.75}
        )
        first_line = so2.order_line[0]
        self.assertEqual(first_line.price_total_no_discount, first_line.price_total)


class TestDiscountReport(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.user.group_ids |= cls.env.ref("sale.group_discount_per_so_line")
        tax_group = cls.env["account.tax.group"].create({"name": "Tax group TEST"})
        tax = cls.env["account.tax"].create(
            {
                "name": "Tax 19% TEST",
                "tax_group_id": tax_group.id,
                "country_id": cls.env.ref("base.us").id,
                "amount": 19,
                "amount_type": "percent",
                "type_tax_use": "sale",
            }
        )
        product = cls.env["product.product"].create(
            {"name": "Product TEST", "type": "consu"}
        )
        partner = cls.env["res.partner"].create({"name": "Customer TEST"})
        cls.order = cls.env["sale.order"].create(
            {
                "partner_id": partner.id,
                "order_line": [
                    (
                        0,
                        0,
                        {
                            "product_id": product.id,
                            "price_unit": 100,
                            "tax_ids": [(6, 0, tax.ids)],
                        },
                    )
                ],
            }
        )
        # Set the discount after creation so the stored discount amounts are
        # recomputed through their dependencies, as a user editing the line.
        cls.order.order_line.discount = 10

    def _render(self, with_tax, total_without_discount):
        # Preconditions: fail with a clear message if other installed modules
        # changed the discount or the group, instead of a vague row mismatch.
        self.assertTrue(
            self.env.user.has_group("sale.group_discount_per_so_line"),
            "Discount group is not active for the test user",
        )
        self.assertTrue(
            self.order.discount_total,
            "discount_total is 0, line discounts: "
            f"{self.order.order_line.mapped('discount')}",
        )
        self.order.company_id.write(
            {
                "display_discount_with_tax": with_tax,
                "report_total_without_discount": total_without_discount,
            }
        )
        html, _type = self.env["ir.actions.report"]._render_qweb_html(
            "sale.action_report_saleorder", self.order.ids
        )
        return html.decode()

    def _assert_rows(self, html, expected):
        names = (
            "td_subtotal_without_discount",
            "td_discount_subtotal",
            "td_total_without_discount",
            "td_discount_total",
        )
        for name in names:
            present = f'name="{name}"' in html
            self.assertEqual(
                present,
                name in expected,
                f"{name}\n--- rendered totals ---\n{html[-3000:]}",
            )

    def test_report_both_off(self):
        html = self._render(False, False)
        self._assert_rows(html, {"td_discount_subtotal"})

    def test_report_tax_on_only(self):
        html = self._render(True, False)
        self._assert_rows(html, {"td_discount_total"})

    def test_report_total_without_discount_only(self):
        html = self._render(False, True)
        self._assert_rows(
            html, {"td_subtotal_without_discount", "td_discount_subtotal"}
        )

    def test_report_both_on(self):
        html = self._render(True, True)
        self._assert_rows(html, {"td_total_without_discount", "td_discount_total"})
