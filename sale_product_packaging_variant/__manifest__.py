# Copyright 2026 Camptocamp SA (https://www.camptocamp.com).
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

{
    "name": "Sale Product Packaging Variant",
    "summary": "Offer the packagings of the selected variant in the configurator",
    "version": "19.0.1.0.0",
    "category": "Sales",
    "author": "Camptocamp, Odoo Community Association (OCA)",
    "maintainers": ["ivantodorovich"],
    "website": "https://github.com/OCA/sale-workflow",
    "license": "AGPL-3",
    "depends": ["sale", "product_packaging_variant"],
    "assets": {
        "web.assets_backend": [
            "sale_product_packaging_variant/static/src/js/**/*",
        ],
        "web.assets_tests": [
            "sale_product_packaging_variant/static/tests/tours/**/*",
        ],
    },
    "auto_install": True,
}
