# Copyright 2026 Tecnativa - Pilar Vargas
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
import re
from urllib.parse import urlparse

from odoo import Command
from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestPortalSaleConfirmRequireLogin(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env["res.partner"].create(
            {
                "name": "Test Portal Sale Confirm Require Login",
                "email": "pscrl@test.com",
                "street": "Test Street",
                "city": "Test City",
                "zip": "12345",
                "country_id": cls.env.ref("base.es").id,
            }
        )
        cls.order = cls.env["sale.order"].create(
            {
                "partner_id": cls.partner.id,
            }
        )
        cls.order._portal_ensure_token()
        cls.portal_url = (
            f"/my/orders/{cls.order.id}?access_token={cls.order.access_token}"
        )
        cls.env["ir.config_parameter"].sudo().set_bool(
            "portal_sale_confirm_require_login.portal_sale_access_login_required",
            True,
        )

    def test_existing_user_redirected_to_login(self):
        self.env["res.users"].with_context(no_reset_password=True).create(
            {
                "name": self.partner.name,
                "login": self.partner.email,
                "email": self.partner.email,
                "partner_id": self.partner.id,
                "group_ids": [Command.set([self.env.ref("base.group_portal").id])],
            }
        )
        response = self.url_open(self.portal_url, allow_redirects=False)
        self.assertEqual(
            urlparse(response.headers["Location"]).path,
            "/web/login",
        )

    def test_partner_without_user_redirected_to_signup(self):
        response = self.url_open(self.portal_url, allow_redirects=False)
        self.assertEqual(
            urlparse(response.headers["Location"]).path,
            "/web/signup",
        )

    def test_missing_partner_data_requires_completion(self):
        self.env["ir.config_parameter"].sudo().set_bool(
            "portal_sale_confirm_require_login.portal_sale_access_login_required",
            False,
        )
        self.order.require_signature = True
        response = self.url_open(self.portal_url)
        self.assertIn(
            f"/my/account?order_id={self.order.id}",
            response.text,
        )

    def test_res_partner_can_edit_vat_and_country(self):
        partner = self.env["res.partner"].create({"name": "Empty Partner"})
        self.assertTrue(partner.can_edit_vat())
        self.assertTrue(partner._can_edit_country())
        partner.write({"vat": "ESA12345674", "country_id": self.env.ref("base.es").id})
        partner.can_edit_vat()
        partner._can_edit_country()

    def test_sale_order_mandatory_fields_state_required(self):
        us = self.env.ref("base.us")
        fields = self.order._get_mandatory_partner_fields(us.id)
        self.assertIn("state_id", fields)

    def test_portal_order_page_bypasses_and_params(self):
        # report_type bypass
        resp = self.url_open(
            f"{self.portal_url}&report_type=html", allow_redirects=False
        )
        self.assertEqual(resp.status_code, 200)
        # Odoo-Link-Preview header bypass
        resp = self.url_open(
            self.portal_url,
            headers={"Odoo-Link-Preview": "True"},
            allow_redirects=False,
        )
        self.assertEqual(resp.status_code, 200)
        # Invalid access_token -> redirect to /my
        resp = self.url_open(
            f"/my/orders/{self.order.id}?access_token=invalid_token",
            allow_redirects=False,
        )
        self.assertEqual(urlparse(resp.headers["Location"]).path, "/my")
        # payment_amount and amount_selection params preserved in redirect
        resp = self.url_open(
            f"{self.portal_url}&payment_amount=100&amount_selection=custom",
            allow_redirects=False,
        )
        self.assertEqual(urlparse(resp.headers["Location"]).path, "/web/signup")
        # Authenticated user bypass & /my/account mandatory vat
        self.authenticate("admin", "admin")
        resp = self.url_open(self.portal_url, allow_redirects=False)
        self.assertEqual(resp.status_code, 200)
        resp = self.url_open("/my/account", allow_redirects=False)
        self.assertEqual(resp.status_code, 200)
        # POST /my/account triggers _get_mandatory_billing_address_fields
        match = re.search(r'name="csrf_token" value="([^"]+)"', resp.text)
        if match:
            self.url_open(
                "/my/account",
                data={"csrf_token": match.group(1), "name": "Admin"},
                allow_redirects=False,
            )
