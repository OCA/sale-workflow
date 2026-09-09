# Copyright 2024-2025 Tecnativa - Víctor Martínez
# License AGPL-3 - See http://www.gnu.org/licenses/agpl-3.0.html

from lxml import etree

from odoo.exceptions import AccessError
from odoo.tests import Form, new_test_user
from odoo.tests.common import users
from odoo.tools import mute_logger

from odoo.addons.base.tests.common import BaseCommon


class TestSaleReadonlySecurity(BaseCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(
            context=dict(cls.env.context, test_sale_readonly_security=True)
        )
        cls.user_admin = new_test_user(
            cls.env,
            login="test_user_admin",
            groups="sales_team.group_sale_manager,%s"  # noqa:UP031
            % ("sale_readonly_security.group_sale_readonly_security_admin",),
        )
        cls.user_readonly = new_test_user(
            cls.env, login="test_user_readonly", groups="sales_team.group_sale_manager"
        )
        cls.company = cls.env.company
        if "account.journal" in cls.env:
            journal = cls.env["account.journal"].search(
                [("type", "=", "sale"), ("company_id", "=", cls.company.id)], limit=1
            )
            if not journal:
                cls.env["account.journal"].create(
                    {
                        "name": "Customer Invoices",
                        "code": "INV",
                        "type": "sale",
                        "company_id": cls.company.id,
                    }
                )
        partner_vals = {"name": "Test partner"}
        product_vals = {
            "name": "Test product",
            "type": "consu",
            "invoice_policy": "order",
        }
        if "account.account" in cls.env:
            receivable_account = cls.env["account.account"].search(
                [("account_type", "=", "asset_receivable")], limit=1
            )
            if not receivable_account:
                receivable_account = cls.env["account.account"].create(
                    {
                        "name": "Test Receivable",
                        "code": "RECTEST",
                        "account_type": "asset_receivable",
                        "reconcile": True,
                    }
                )
            partner_vals["property_account_receivable_id"] = receivable_account.id
            income_account = cls.env["account.account"].search(
                [("account_type", "=", "income")], limit=1
            )
            if not income_account:
                income_account = cls.env["account.account"].create(
                    {
                        "name": "Test Income",
                        "code": "INCTEST",
                        "account_type": "income",
                    }
                )
            product_vals["property_account_income_id"] = income_account.id
        cls.partner = cls.env["res.partner"].create(partner_vals)
        cls.product = cls.env["product.product"].create(product_vals)
        order_form = Form(cls.env["sale.order"])
        order_form.partner_id = cls.partner
        with order_form.order_line.new() as line_form:
            line_form.product_id = cls.product
        cls.order = order_form.save()

    @users("test_user_admin")
    @mute_logger("odoo.models.unlink")
    def test_sale_order_admin(self):
        """Read, write, unlink and create allowed."""
        orders = self.env["sale.order"].search([])
        self.assertIn(self.order, orders)
        self.order.with_user(self.env.user).write({"origin": "test"})
        self.order.with_user(self.env.user).unlink()
        new_order = self.env["sale.order"].create({"partner_id": self.partner.id})
        self.assertTrue(new_order.exists())
        view = self.env["sale.order"].get_view()
        doc = etree.XML(view["arch"])
        self.assertNotIn("invisible", doc.xpath("//header")[0].attrib)

    @users("test_user_readonly")
    def test_sale_order_readonly(self):
        """Read allowed. Write, unlink and create not allowed."""
        orders = self.env["sale.order"].search([])
        self.assertIn(self.order, orders)
        with self.assertRaises(AccessError):
            self.order.with_user(self.env.user).write({"origin": "test"})
        with self.assertRaises(AccessError):
            self.order.with_user(self.env.user).unlink()
        with self.assertRaises(AccessError):
            self.env["sale.order"].create({"partner_id": self.partner.id})
        view = self.env["sale.order"].get_view()
        doc = etree.XML(view["arch"])
        self.assertTrue(doc.xpath("//header")[0].attrib["invisible"])

    def test_sale_order_create_invoice(self):
        self.order.action_confirm()
        self.order.order_line.qty_delivered = 1
        with self.assertRaises(AccessError):
            self.order.with_user(self.user_readonly)._create_invoices()
        self.order.with_user(self.user_admin)._create_invoices()
