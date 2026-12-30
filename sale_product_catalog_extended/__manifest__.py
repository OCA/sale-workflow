# Copyright 2025 Tecnativa - Carlos Roca
# Copyright 2025 Tecnativa - Carlos Dauden
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
{
    "name": "Sale Product Catalog Extended",
    "category": "Sales",
    "license": "AGPL-3",
    "author": "Tecnativa, Odoo Community Association (OCA)",
    "maintainers": ["carlosdauden", "CarlosRoca13"],
    "version": "20.0.1.0.0",
    "website": "https://github.com/OCA/sale-workflow",
    "depends": ["sale", "onchange_helper"],
    "data": [
        "security/ir.access.csv",
        "views/product_views.xml",
        "views/sale_order_line_views.xml",
        "views/res_config_settings_views.xml",
        "views/sale_catalog_product_exclusion_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            (
                "after",
                "product/static/src/product_catalog/order_line/order_line.js",
                "sale_product_catalog_extended/static/src/**/*",
            ),
        ],
        "web.assets_tests": [
            "sale_product_catalog_extended/static/tests/tours/**/*",
        ],
    },
    "installable": True,
}
