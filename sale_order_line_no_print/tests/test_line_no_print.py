# Copyright 2026 Moduon Team SL
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0)

from odoo.tests import Form

from odoo.addons.sale.tests.common import TestSaleCommon


class TestLineNoPrint(TestSaleCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.sale_order = cls.env["sale.order"].create(
            {
                "partner_id": cls.partner_a.id,
            }
        )

    def test_sale_order_line_display_in_report_default(self):
        """Test that display_in_report field defaults to True."""
        for line in self.sale_order.order_line:
            self.assertTrue(line.display_in_report)

    def test_sale_order_line_display_in_report_cannot_set_to_false(self):
        """Test that priced lines cannot be hidden through the UI."""
        with (
            Form(self.sale_order) as order_form,
            self.assertRaisesRegex(Exception, "display_in_report"),
            order_form.order_line.new() as sol,
        ):
            sol.product_id = self.service_product
            sol.product_uom_qty = 1.0
            sol.price_unit = 100.0
            sol.tax_ids.clear()
            self.assertEqual(sol.price_total, 100.0)
            self.assertTrue(sol.display_in_report)
            sol.display_in_report = False

    def test_sale_order_line_display_in_report_can_set_to_false(self):
        """Test that zero-price lines can be hidden through the UI."""
        with (
            Form(self.sale_order) as order_form,
            order_form.order_line.new() as sol,
        ):
            sol.product_id = self.service_product
            sol.product_uom_qty = 0.0
            self.assertEqual(sol.price_total, 0.0)
            self.assertTrue(sol.display_in_report)
            sol.display_in_report = False
            self.assertFalse(sol.display_in_report)

    def test_display_in_report_propagation_and_report_selection(self):
        """Test that display_in_report is propagated to invoice lines
        and lines to report are selected appropriately."""
        # Create sale order and invoice
        with Form(self.sale_order) as order_form:
            with order_form.order_line.new() as sol:
                sol.product_id = self.service_product
                sol.product_uom_qty = 0.0
                sol.display_in_report = False
            with order_form.order_line.new() as sol:
                sol.product_id = self.service_product
                sol.product_uom_qty = 1.0
                sol.price_unit = 100.0
                sol.tax_ids.clear()
        self.sale_order.action_confirm()
        self.sale_order._create_invoices()
        # Check lines to report on sale order
        lines_to_report = self.sale_order._get_order_lines_to_report()
        self.assertEqual(len(lines_to_report), 1)
        self.assertTrue(lines_to_report.display_in_report)
        # Check propagation to invoice and lines to report on invoice
        lines_to_report = self.sale_order.invoice_ids._get_move_lines_to_report()
        self.assertEqual(len(lines_to_report), 1)
        self.assertTrue(lines_to_report.display_in_report)

    def test_sections_and_notes_remain_visible(self):
        line_model = self.env["sale.order.line"]
        section = line_model.create(
            {
                "order_id": self.sale_order.id,
                "display_type": "line_section",
                "name": "Services",
                "sequence": 10,
            }
        )
        subsection = line_model.create(
            {
                "order_id": self.sale_order.id,
                "display_type": "line_subsection",
                "name": "Operations",
                "sequence": 20,
            }
        )
        note = line_model.create(
            {
                "order_id": self.sale_order.id,
                "display_type": "line_note",
                "name": "Customer instructions",
                "sequence": 30,
            }
        )
        hidden = line_model.create(
            {
                "order_id": self.sale_order.id,
                "product_id": self.service_product.id,
                "product_uom_qty": 0,
                "price_unit": 0,
                "display_in_report": False,
                "sequence": 40,
            }
        )
        visible = line_model.create(
            {
                "order_id": self.sale_order.id,
                "product_id": self.service_product.id,
                "product_uom_qty": 1,
                "price_unit": 100,
                "sequence": 50,
            }
        )

        sale_lines = self.sale_order._get_order_lines_to_report()
        for line in section | subsection | note | visible:
            self.assertIn(line, sale_lines)
        self.assertNotIn(hidden, sale_lines)
        self.assertFalse(hidden._prepare_invoice_line()["display_in_report"])

        self.sale_order.action_confirm()
        invoice = self.sale_order._create_invoices()
        invoice_lines = invoice._get_move_lines_to_report()
        self.assertIn("Services", invoice_lines.mapped("name"))
        self.assertIn("Operations", invoice_lines.mapped("name"))
        self.assertIn("Customer instructions", invoice_lines.mapped("name"))

        account = invoice.invoice_line_ids.filtered(
            lambda line: line.display_type == "product"
        )[:1].account_id
        hidden_invoice_line = self.env["account.move.line"].create(
            {
                "move_id": invoice.id,
                "account_id": account.id,
                "product_id": self.service_product.id,
                "display_type": "product",
                "name": "Internal detail",
                "quantity": 1,
                "price_unit": 0,
                "display_in_report": False,
            }
        )
        self.assertFalse(hidden_invoice_line.display_in_report)
        self.assertNotIn(hidden_invoice_line, invoice._get_move_lines_to_report())
