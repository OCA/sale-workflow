# Copyright 2026 Tecnativa - Carlos Dauden
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
{
    "name": "Sale Combo Hide Composition",
    "summary": "Hide the composition of combo products on quotations, grouped by tax",
    "version": "20.0.1.0.0",
    "category": "Sales",
    "website": "https://github.com/OCA/sale-workflow",
    "author": "Tecnativa, Odoo Community Association (OCA)",
    "license": "AGPL-3",
    "depends": ["sale"],
    "data": [
        "views/product_template_views.xml",
        "report/sale_report_templates.xml",
        "views/sale_portal_templates.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "sale_combo_hide_composition/static/src/**/*",
        ],
    },
    "installable": True,
    "maintainers": ["carlosdauden"],
    "development_status": "Beta",
}
