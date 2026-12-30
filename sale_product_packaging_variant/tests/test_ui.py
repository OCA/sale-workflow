# Copyright 2026 Camptocamp SA (https://www.camptocamp.com).
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.tests import HttpCase, tagged

from .common import SofaPackagingCommon


@tagged("post_install", "-at_install")
class TestUi(HttpCase, SofaPackagingCommon):
    """Tests for the packagings offered in the product configurator dialog."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # The tour runs as admin, which needs the units on the order lines
        cls.env.ref("base.user_admin").group_ids += cls.group_uom
        cls.template.list_price = 10.0

    def test_product_configurator(self):
        """The configurator follows the packagings of the selected variant.

        Scenario:
            1. In a quotation, add the sofa: the red one is selected.
            2. Select the dozen, then the green sofa, then the blue one.
            3. Select the green sofa again, its pack of 6, and confirm.
        Expected:
            - The red sofa offers units and dozens, priced 120 per dozen.
            - The green sofa offers units and packs of 6, and goes back to
              units at 10.
            - The blue sofa, which has no packaging, offers no unit choice.
            - The order line is a pack of 6 of the green sofa.
        """
        order = self.env["sale.order"].create({"partner_id": self.partner.id})
        self.start_tour(
            f"/odoo/sales/{order.id}",
            "sale_product_packaging_variant",
            login="admin",
        )
        self.assertEqual(order.order_line.product_id, self.green)
        self.assertEqual(order.order_line.product_uom_id, self.uom_pack_6)
