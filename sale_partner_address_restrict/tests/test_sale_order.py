# Copyright 2024 ForgeFlow S.L.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

from odoo.exceptions import ValidationError
from odoo.tests import Form

from odoo.addons.base.tests.common import BaseCommon


class TestSaleOrder(BaseCommon):
    _test_user_groups = None

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner1 = cls.env["res.partner"].create(
            {"name": "Test Partner 1", "is_company": True}
        )
        cls.child_1 = cls.env["res.partner"].create(
            {"name": "Child 1", "parent_id": cls.partner1.id, "type": "delivery"}
        )
        cls.child_2 = cls.env["res.partner"].create(
            {"name": "Child 2", "parent_id": cls.partner1.id}
        )

        cls.partner2 = cls.env["res.partner"].create({"name": "Test Partner 2"})
        cls.partner3 = cls.env["res.partner"].create({"name": "Test Partner 3"})

        cls.env.user.group_ids += cls.env.ref("account.group_delivery_invoice_address")
        cls.env.company.sale_partner_address_restriction = True

    def _get_allowed_addresses(self, sale_order):
        return self.env["res.partner"].search(
            sale_order.partner_address_restriction_domain
        )

    def test_sale_order_address_domain(self):
        order_form = Form(self.env["sale.order"])
        order_form.partner_id = self.partner1
        sale_order = order_form.save()

        partners = self._get_allowed_addresses(sale_order)
        self.assertEqual(partners, self.partner1 | self.child_1 | self.child_2)

        with Form(sale_order) as order_form:
            order_form.partner_id = self.partner2
        partners = self._get_allowed_addresses(sale_order)
        self.assertEqual(partners, self.partner2)

    def test_sale_order_address_domain_from_contact(self):
        """A contact of a company can be the customer: the other addresses of
        the same commercial partner must be selectable."""
        order_form = Form(self.env["sale.order"])
        order_form.partner_id = self.child_2
        sale_order = order_form.save()

        partners = self._get_allowed_addresses(sale_order)
        self.assertEqual(partners, self.partner1 | self.child_1 | self.child_2)

    def test_sale_order_contact_with_sibling_address(self):
        sale_order = self.env["sale.order"].create(
            {
                "partner_id": self.child_2.id,
                "partner_invoice_id": self.partner1.id,
                "partner_shipping_id": self.child_1.id,
            }
        )
        self.assertEqual(sale_order.partner_shipping_id, self.child_1)

    def test_sale_order_domain_restriction_disabled(self):
        self.env.company.sale_partner_address_restriction = False
        sale_order = self.env["sale.order"].create({"partner_id": self.partner1.id})
        self.assertEqual(sale_order.partner_address_restriction_domain, [[1, "=", 1]])

    def test_sale_order_partner_unallowed(self):
        order_form = Form(self.env["sale.order"])
        order_form.partner_id = self.partner1
        sale_order = order_form.save()
        with self.assertRaises(ValidationError), Form(sale_order) as order_form:
            order_form.partner_shipping_id = self.partner3

    def test_sale_order_partner_allowed(self):
        self.env.company.sale_partner_address_restriction = False
        order_form = Form(self.env["sale.order"])
        order_form.partner_id = self.partner1
        sale_order = order_form.save()
        with Form(sale_order) as order_form:
            order_form.partner_shipping_id = self.partner3
        self.assertEqual(sale_order.partner_shipping_id, self.partner3)

    def test_sale_order_address_constraint(self):
        with self.assertRaises(ValidationError):
            self.env["sale.order"].create(
                {
                    "partner_id": self.partner1.id,
                    "partner_invoice_id": self.partner2.id,
                    "partner_shipping_id": self.child_2.id,
                }
            )

    def test_sale_order_address_no_constraint(self):
        self.env.company.sale_partner_address_restriction = False
        self.env["sale.order"].create(
            {
                "partner_id": self.partner1.id,
                "partner_invoice_id": self.partner2.id,
                "partner_shipping_id": self.child_2.id,
            }
        )

    def test_dropship_delivery_address(self):
        self.assertIn(self.partner1.name, self.child_1.display_name)
        self.assertIn(self.partner1.name, self.child_1.complete_name)
        self.child_1.is_dropship_address = True
        self.assertNotIn(self.partner1.name, self.child_1.display_name)
        self.assertEqual(self.child_1.complete_name, "Child 1")

    def test_dropship_only_for_delivery_address(self):
        self.child_2.is_dropship_address = True
        self.assertIn(self.partner1.name, self.child_2.display_name)
