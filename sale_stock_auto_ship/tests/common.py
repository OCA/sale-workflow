# Copyright 2026 Goodahead
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import Command
from odoo.tests import new_test_user
from odoo.tools import html2plaintext

from odoo.addons.account.tests.common import AccountTestInvoicingCommon

NOTE_1 = "will be validated automatically once all products are reserved"
NOTE_2 = "Auto-ship is not allowed in warehouse"
NOTE_3 = "Auto-ship turned off on delivery"
NOTE_4 = "Auto-ship turned back on for delivery"
NOTE_5 = "validated automatically."
NOTE_6 = "Validated automatically by Auto-ship."
NOTE_FAILED = "Auto-ship could not validate delivery"
NOTE_7 = "created and confirmed automatically."
NOTE_8 = "Automatic invoicing failed:"


class AutoShipCommon(AccountTestInvoicingCommon):
    """Fictional records only: tests never rely on demo data. The base class
    sets up a fresh company with a chart of accounts, so orders can be
    invoiced."""

    @classmethod
    def default_env_context(cls):
        # Notes and tracking are part of what the module does: keep them.
        return {}

    @classmethod
    def get_default_groups(cls):
        return super().get_default_groups() | cls.quick_ref(
            "sales_team.group_sale_manager"
        )

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Outside a scheduled action, _commit_progress commits, which the test
        # cursor forbids.
        cls.classPatch(
            cls.registry["ir.cron"],
            "_commit_progress",
            lambda cron, processed=0, *, remaining=None, deactivate=False: float("inf"),
        )
        cls.warehouse = cls.env["stock.warehouse"].create(
            {"name": "Test WH Auto", "code": "TWA", "auto_ship_allowed": True}
        )
        cls.warehouse_manual = cls.env["stock.warehouse"].create(
            {"name": "Test WH Manual", "code": "TWM"}
        )
        cls.customer = cls.env["res.partner"].create(
            {"name": "Test Customer A", "is_company": True, "auto_ship": True}
        )
        cls.customer_manual = cls.env["res.partner"].create(
            {"name": "Test Customer B", "is_company": True}
        )
        cls.product = cls._create_product(
            name="Test Filter 10 mm", is_storable=True, invoice_policy="delivery"
        )
        cls.product_ordered = cls._create_product(
            name="Test Gasket 20 mm", is_storable=True, invoice_policy="order"
        )
        cls.service = cls._create_product(
            name="Test Filter Installation", type="service"
        )
        cls.stock_user = new_test_user(
            cls.env,
            login="test_auto_ship_stock_user",
            groups="stock.group_stock_user",
            company_id=cls.env.company.id,
            company_ids=[Command.set(cls.env.company.ids)],
        )

    # Helpers

    @classmethod
    def _create_order(cls, partner=None, warehouse=None, product=None, qty=5.0):
        return cls.env["sale.order"].create(
            {
                "partner_id": (partner or cls.customer).id,
                "warehouse_id": (warehouse or cls.warehouse).id,
                "order_line": [
                    Command.create(
                        {
                            "product_id": (product or cls.product).id,
                            "product_uom_qty": qty,
                        }
                    )
                ],
            }
        )

    @classmethod
    def _confirm_order(cls, **kwargs):
        order = cls._create_order(**kwargs)
        order.action_confirm()
        return order

    @classmethod
    def _add_stock(cls, qty, warehouse=None, product=None):
        cls.env["stock.quant"]._update_available_quantity(
            product or cls.product, (warehouse or cls.warehouse).lot_stock_id, qty
        )

    @classmethod
    def _on_hand(cls, warehouse=None):
        location = (warehouse or cls.warehouse).lot_stock_id
        return cls.product.with_context(location=location.id).qty_available

    def _run_job(self):
        self.env["stock.picking"]._cron_auto_ship()

    def _notes(self, record, fragment):
        return record.message_ids.filtered(
            lambda m: fragment in html2plaintext(m.body or "")
        )

    def _assert_links_to(self, message, picking):
        self.assertIn(f'data-oe-model="{picking._name}"', message.body)
        self.assertIn(f'data-oe-id="{picking.id}"', message.body)

    def _snapshot(self, *records):
        """Messages and states of records, to check a job run changed nothing."""
        return [
            (record, record.message_ids.ids, record.read(["state"])[0]["state"])
            for record in records
        ]
