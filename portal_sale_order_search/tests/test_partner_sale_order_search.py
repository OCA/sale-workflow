# Copyright 2026 Tecnativa - Pilar Vargas
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.tests import HttpCase, tagged
from odoo.tests.common import new_test_user


@tagged("post_install", "-at_install")
class TestPortalSaleOrderSearch(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user_portal = new_test_user(
            cls.env,
            login="portal_search_user",
            groups="base.group_portal",
        )
        cls.contact_alpha = cls.env["res.partner"].create(
            {
                "name": "Alpha Contact",
                "parent_id": cls.user_portal.partner_id.id,
            }
        )
        cls.contact_beta = cls.env["res.partner"].create(
            {
                "name": "Beta Contact",
                "parent_id": cls.user_portal.partner_id.id,
            }
        )
        SaleOrder = cls.env["sale.order"]
        cls.quote_alpha = SaleOrder.create(
            {
                "name": "QT-ALPHA-001",
                "partner_id": cls.contact_alpha.id,
                "client_order_ref": "CUST-QT-111",
                "state": "sent",
            }
        )
        cls.quote_beta = SaleOrder.create(
            {
                "name": "QT-BETA-002",
                "partner_id": cls.contact_beta.id,
                "client_order_ref": "CUST-QT-222",
                "state": "sent",
            }
        )
        cls.order_alpha = SaleOrder.create(
            {
                "name": "SO-ALPHA-001",
                "partner_id": cls.contact_alpha.id,
                "client_order_ref": "CUST-SO-111",
                "state": "sale",
            }
        )
        cls.order_beta = SaleOrder.create(
            {
                "name": "SO-BETA-002",
                "partner_id": cls.contact_beta.id,
                "client_order_ref": "CUST-SO-222",
                "state": "sale",
            }
        )

    def test_portal_quotations_search(self):
        self.authenticate(self.user_portal.login, self.user_portal.login)

        # Without search: both quotations and searchbar inputs are rendered
        res = self.url_open("/my/quotes")
        self.assertEqual(res.status_code, 200)
        self.assertIn("QT-ALPHA-001", res.text)
        self.assertIn("QT-BETA-002", res.text)
        self.assertIn("Order Ref", res.text)
        self.assertIn("Order Customer Ref", res.text)
        self.assertIn("Customer", res.text)

        # Whitespace-only search falls back to unfiltered list
        res = self.url_open("/my/quotes?search=%20%20")
        self.assertEqual(res.status_code, 200)
        self.assertIn("QT-ALPHA-001", res.text)
        self.assertIn("QT-BETA-002", res.text)

        # Default search (search_in=all) matches name, client_order_ref, and partner
        res = self.url_open("/my/quotes?search=QT-ALPHA-001")
        self.assertEqual(res.status_code, 200)
        self.assertIn("QT-ALPHA-001", res.text)
        self.assertNotIn("QT-BETA-002", res.text)

        res = self.url_open("/my/quotes?search=CUST-QT-222&search_in=all")
        self.assertEqual(res.status_code, 200)
        self.assertNotIn("QT-ALPHA-001", res.text)
        self.assertIn("QT-BETA-002", res.text)

        # Search by order reference (search_in=name)
        res = self.url_open("/my/quotes?search=QT-ALPHA-001&search_in=name")
        self.assertEqual(res.status_code, 200)
        self.assertIn("QT-ALPHA-001", res.text)
        self.assertNotIn("QT-BETA-002", res.text)

        # Search by customer reference (search_in=ref)
        res = self.url_open("/my/quotes?search=CUST-QT-222&search_in=ref")
        self.assertEqual(res.status_code, 200)
        self.assertNotIn("QT-ALPHA-001", res.text)
        self.assertIn("QT-BETA-002", res.text)

        # Search by customer name (search_in=partner)
        res = self.url_open("/my/quotes?search=Beta&search_in=partner")
        self.assertEqual(res.status_code, 200)
        self.assertNotIn("QT-ALPHA-001", res.text)
        self.assertIn("QT-BETA-002", res.text)

    def test_portal_orders_search(self):
        self.authenticate(self.user_portal.login, self.user_portal.login)

        # Without search: both sales orders are rendered
        res = self.url_open("/my/orders")
        self.assertEqual(res.status_code, 200)
        self.assertIn("SO-ALPHA-001", res.text)
        self.assertIn("SO-BETA-002", res.text)

        # Default search (search_in=all)
        res = self.url_open("/my/orders?search=SO-ALPHA-001")
        self.assertEqual(res.status_code, 200)
        self.assertIn("SO-ALPHA-001", res.text)
        self.assertNotIn("SO-BETA-002", res.text)

        # Search by order reference (search_in=name)
        res = self.url_open("/my/orders?search=SO-BETA-002&search_in=name")
        self.assertEqual(res.status_code, 200)
        self.assertNotIn("SO-ALPHA-001", res.text)
        self.assertIn("SO-BETA-002", res.text)

        # Search by customer reference (search_in=ref)
        res = self.url_open("/my/orders?search=CUST-SO-111&search_in=ref")
        self.assertEqual(res.status_code, 200)
        self.assertIn("SO-ALPHA-001", res.text)
        self.assertNotIn("SO-BETA-002", res.text)

        # Search by customer name (search_in=partner)
        res = self.url_open("/my/orders?search=Beta&search_in=partner")
        self.assertEqual(res.status_code, 200)
        self.assertNotIn("SO-ALPHA-001", res.text)
        self.assertIn("SO-BETA-002", res.text)

        # Unknown search_in leaves domain empty
        res = self.url_open("/my/orders?search=SO-ALPHA-001&search_in=unknown")
        self.assertEqual(res.status_code, 200)
        self.assertIn("SO-ALPHA-001", res.text)
        self.assertIn("SO-BETA-002", res.text)
