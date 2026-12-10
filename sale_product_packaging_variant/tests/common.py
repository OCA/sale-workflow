# Copyright 2026 Camptocamp SA (https://www.camptocamp.com).
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields

from odoo.addons.product.tests.common import ProductVariantsCommon


class SofaPackagingCommon(ProductVariantsCommon):
    """A sofa whose variants have different packagings.

    - red: a dozen
    - blue: none
    - green: a pack of 6
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._enable_uom()
        cls.template = cls.product_template_sofa
        cls.red = cls.product_sofa_red
        cls.blue = cls.product_sofa_blue
        cls.green = cls.product_sofa_green
        cls.red.extra_uom_ids = cls.uom_dozen
        cls.green.extra_uom_ids = cls.uom_pack_6

    def _configurator_params(self, variant, **params):
        """Return the parameters of a configurator request on ``variant``."""
        return {
            "product_template_id": self.template.id,
            "ptav_ids": variant.product_template_attribute_value_ids.ids,
            "currency_id": self.env.company.currency_id.id,
            "so_date": str(fields.Datetime.now()),
            "quantity": 1,
            **params,
        }
