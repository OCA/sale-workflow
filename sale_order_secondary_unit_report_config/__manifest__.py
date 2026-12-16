# Copyright 2026 Quartile (https://www.quartile.co)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
{
    "name": "Sale Order Secondary Unit Report Config",
    "summary": "Apply the secondary unit report settings to sales orders",
    "version": "18.0.1.0.0",
    "category": "Sale",
    "license": "AGPL-3",
    "website": "https://github.com/OCA/sale-workflow",
    "author": "Quartile, Odoo Community Association (OCA)",
    "depends": ["sale_order_secondary_unit", "product_secondary_unit_report_config"],
    "data": [
        "security/sale_order_secondary_unit_report_config_groups.xml",
        "views/sale_portal_templates.xml",
        "report/sale_report_templates.xml",
    ],
    "maintainers": ["yostashiro", "aungkokolin1997"],
    "installable": True,
    "auto_install": True,
}
