// Copyright 2026 Camptocamp SA (https://www.camptocamp.com).
// License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import {ProductConfiguratorDialog} from "@sale/js/product_configurator_dialog/product_configurator_dialog";
import {patch} from "@web/core/utils/patch";

patch(ProductConfiguratorDialog.prototype, {
    setup() {
        super.setup(...arguments);
        // The units of each product template, as first loaded: the packagings
        // of all its variants.
        this.productTemplateUoms = {};
    },

    /**
     * @override
     */
    async _loadData() {
        const data = await super._loadData(...arguments);
        for (const product of [...data.products, ...data.optional_products]) {
            this._applyVariantUoms(product, product);
        }
        return data;
    },

    /**
     * @override
     */
    async _getOptionalProducts() {
        const products = await super._getOptionalProducts(...arguments);
        for (const product of products) {
            this._applyVariantUoms(product, product);
        }
        return products;
    },

    /**
     * @override
     */
    async _updateCombination(product) {
        const values = await super._updateCombination(...arguments);
        this._applyVariantUoms(product, values);
        return values;
    },

    /**
     * Offer the packagings of the selected variant.
     *
     * The server sends the variant's units as ``variant_uoms``, its base unit
     * first, for the products that offer a unit selector. The selector shows
     * them when there is more than one, and all the product's units when no
     * variant matches the combination. When the
     * selected unit is not one of them, the base unit is selected instead, as
     * the server priced it. The key is removed from ``values``, as the product
     * component does not accept it.
     *
     * @param {Object} product - The product to update.
     * @param {Object} values - The values received from the server.
     */
    _applyVariantUoms(product, values) {
        const variantUoms = values.variant_uoms;
        delete values.variant_uoms;
        // Keep the units as first loaded, which other modules may extend.
        this.productTemplateUoms[product.product_tmpl_id] ??=
            product.available_uoms || [];
        const knownUoms = this.productTemplateUoms[product.product_tmpl_id];
        if (!this.env.showPackaging || !knownUoms.length) {
            return;
        }
        if (!variantUoms) {
            // No variant matches the combination (yet): offer all the units.
            product.available_uoms = knownUoms;
            return;
        }
        const uoms = variantUoms.map(
            (uom) => knownUoms.find((u) => u.id === uom.id) || uom
        );
        if (uoms.length > 1) {
            product.available_uoms = uoms;
        } else {
            delete product.available_uoms;
        }
        if (product.uom && !uoms.some((uom) => uom.id === product.uom.id)) {
            product.uom = uoms[0];
        }
    },
});
