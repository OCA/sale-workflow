# Copyright 2026 Camptocamp SA (https://www.camptocamp.com).
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, models


class ProductTemplate(models.Model):
    _inherit = "product.template"

    @api.model
    def _get_configurator_price(
        self, product_or_template, quantity, date, currency, pricelist, **kwargs
    ):
        # OVERRIDE: price a variant in its base unit when it does not have the
        # requested packaging.
        uom = kwargs.get("uom")
        if (
            product_or_template.is_product_variant
            and uom
            and uom not in product_or_template._get_available_uoms()
        ):
            kwargs["uom"] = product_or_template.uom_id
        return super()._get_configurator_price(
            product_or_template, quantity, date, currency, pricelist, **kwargs
        )

    @api.model
    def _get_additional_configurator_data(
        self, product_or_template, date, currency, pricelist, *, uom=None, **kwargs
    ):
        # OVERRIDE: give the configurator the units of the variant, its base unit
        # first, when the product offers several. Without a variant yet, give
        # the units shared by the product, which the variant gets when it is
        # created. They are sent under a key of their own, since core's
        # ``available_uoms`` is set from the product template: the configurator
        # dialog applies them (see ``product_configurator_dialog.esm.js``). The
        # requested ``uom`` is not used here: website_sale_stock does not pass
        # it on to this method (see https://github.com/odoo/odoo/pull/307720).
        res = super()._get_additional_configurator_data(
            product_or_template, date, currency, pricelist, uom=uom, **kwargs
        )
        if product_or_template.is_product_variant:
            template = product_or_template.product_tmpl_id
            uoms = product_or_template._get_available_uoms()
        else:
            template = product_or_template
            uoms = template.uom_id | template.uom_ids
        if template._has_multiple_uoms():
            res["variant_uoms"] = uoms.read(["id", "display_name"])
        return res
