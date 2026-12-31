# Copyright 2021 Tecnativa - Víctor Martínez
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl)

from odoo.addons.base_revision.tests import test_base_revision


class TestSaleOrderRevision(test_base_revision.TestBaseRevision):
    def setUp(self):
        super().setUp()
        self.revision_model = self.env["sale.order"]
        self.partner = self.env["res.partner"].create({"name": "Mr Odoo"})
        self.product = self.env["product.product"].create({"name": "Test product"})

    def tearDown(self):
        self.loader.restore_registry()
        return super().tearDown()

    def _create_tester(self, vals_list=None):
        if not vals_list:
            vals_list = [{}]
        for vals in vals_list:
            if "partner_id" not in vals:
                vals["partner_id"] = self.partner.id
            if "order_line" not in vals:
                vals["order_line"] = [(0, 0, {"product_id": self.product.id})]
        return super()._create_tester(vals_list)

    @staticmethod
    def _revision_sale_order(sale_order):
        # Cancel the tester
        sale_order.action_cancel()
        # Create a new revision
        return sale_order.create_revision()

    def test_order_revision(self):
        sale_order_1 = self._create_tester()

        # Create a revision of the Sale Order
        self._revision_sale_order(sale_order_1)

        # Check the previous revision of the sale order
        revision_1 = sale_order_1.current_revision_id
        self.assertEqual(sale_order_1.state, "cancel")

        # Check the current revision of the sale order
        self.assertEqual(revision_1.unrevisioned_name, sale_order_1.name)
        self.assertEqual(revision_1.state, "draft")
        self.assertTrue(revision_1.active)
        self.assertEqual(revision_1.old_revision_ids, sale_order_1)
        self.assertEqual(revision_1.revision_number, 1)
        self.assertEqual(revision_1.name.endswith("-01"), True)
        self.assertEqual(revision_1.has_old_revisions, True)

        # Create a new revision of the Sale Order
        self._revision_sale_order(revision_1)
        revision_2 = revision_1.current_revision_id

        # Check the previous revision of the sale order
        self.assertEqual(revision_1.state, "cancel")
        self.assertFalse(revision_1.active)

        # Check the current revision of the sale order
        self.assertEqual(revision_2.unrevisioned_name, sale_order_1.name)
        self.assertEqual(revision_2, sale_order_1.current_revision_id)
        self.assertEqual(revision_2.state, "draft")
        self.assertTrue(revision_2.active)
        self.assertEqual(revision_2.old_revision_ids, sale_order_1 + revision_1)
        self.assertEqual(revision_2.revision_number, 2)
        self.assertEqual(revision_2.name.endswith("-02"), True)
        self.assertEqual(revision_2.has_old_revisions, True)

    def test_duplicate_old_revision(self):
        """Duplicating an old revision gives a quotation outside of its chain"""
        sale_order_1 = self._create_tester()
        self._revision_sale_order(sale_order_1)
        revision_1 = sale_order_1.current_revision_id
        self._revision_sale_order(revision_1)
        revision_2 = revision_1.current_revision_id
        old_revisions = sale_order_1 + revision_1

        for old_revision in old_revisions:
            duplicate = old_revision.copy()

            # Check the duplicate is a standalone quotation
            self.assertFalse(duplicate.current_revision_id)
            self.assertFalse(duplicate.old_revision_ids)
            self.assertFalse(duplicate.has_old_revisions)
            self.assertEqual(duplicate.state, "draft")
            self.assertEqual(duplicate.revision_number, 0)
            self.assertEqual(duplicate.unrevisioned_name, duplicate.name)
            self.assertNotEqual(duplicate.name, old_revision.name)
            self.assertNotEqual(
                duplicate.unrevisioned_name, old_revision.unrevisioned_name
            )

            # Check the original revision chain is unchanged
            self.assertEqual(old_revisions.current_revision_id, revision_2)
            self.assertFalse(revision_2.current_revision_id)
            self.assertEqual(revision_2.old_revision_ids, old_revisions)
