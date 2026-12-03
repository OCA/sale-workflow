# Copyright 2026 Camptocamp SA (https://www.camptocamp.com).
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.tests import HttpCase, tagged

from .common import SofaPackagingCommon


@tagged("post_install", "-at_install")
class TestProductConfigurator(HttpCase, SofaPackagingCommon):
    """Tests for the packagings offered by the product configurator."""

    def setUp(self):
        super().setUp()
        self.authenticate("admin", "admin")

    def _get_values(self, variant):
        result = self.make_jsonrpc_request(
            "/sale/product_configurator/get_values",
            self._configurator_params(
                variant, pricelist_id=self.pricelist.id, only_main_product=True
            ),
        )
        return result["products"][0]

    def _update_combination(self, variant, uom):
        return self.make_jsonrpc_request(
            "/sale/product_configurator/update_combination",
            self._configurator_params(
                variant, pricelist_id=self.pricelist.id, product_uom_id=uom.id
            ),
        )

    def test_get_values_offers_variant_packagings(self):
        """The configurator opens with the packagings of the selected variant.

        Scenario:
            1. The red sofa has a dozen packaging, the blue one has none.
            2. Open the configurator on each of them.
        Expected:
            - The red sofa offers the unit and the dozen.
            - The blue sofa only offers its unit, so no unit choice is shown.
        """
        red_values = self._get_values(self.red)
        blue_values = self._get_values(self.blue)
        red_uom_ids = [uom["id"] for uom in red_values["variant_uoms"]]
        self.assertEqual(red_uom_ids, (self.uom_unit | self.uom_dozen).ids)
        blue_uom_ids = [uom["id"] for uom in blue_values["variant_uoms"]]
        self.assertEqual(blue_uom_ids, self.uom_unit.ids)

    def test_update_combination_keeps_available_packaging(self):
        """Selecting a variant that has the selected packaging keeps it.

        Scenario:
            1. In the configurator, with the dozen selected, select the red
               sofa.
        Expected:
            - The red sofa's unit and dozen are offered: the dozen can stay
              selected.
            - The price is the price of a dozen.
        """
        values = self._update_combination(self.red, self.uom_dozen)
        unit_values = self._update_combination(self.red, self.uom_unit)
        uom_ids = [uom["id"] for uom in values["variant_uoms"]]
        self.assertEqual(uom_ids, (self.uom_unit | self.uom_dozen).ids)
        self.assertAlmostEqual(values["price"], unit_values["price"] * 12)

    def test_update_combination_falls_back_to_base_unit(self):
        """Selecting a variant without the selected packaging goes back to units.

        Scenario:
            1. In the configurator, with the dozen selected, select the blue
               sofa, which has no packaging.
        Expected:
            - Only the unit is offered, so the unit replaces the dozen.
            - The price is the price of one unit.
        """
        values = self._update_combination(self.blue, self.uom_dozen)
        unit_values = self._update_combination(self.blue, self.uom_unit)
        uom_ids = [uom["id"] for uom in values["variant_uoms"]]
        self.assertEqual(uom_ids, self.uom_unit.ids)
        self.assertEqual(values["price"], unit_values["price"])
