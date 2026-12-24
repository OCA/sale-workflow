# Copyright (C) 2026 XXP LLC
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
{
    "name": "Apply Pricelist on Quotations",
    "summary": "Apply one pricelist to selected quotations and recompute prices",
    "version": "16.0.1.0.0",
    "development_status": "Alpha",
    "category": "Sales",
    "website": "https://github.com/OCA/sale-workflow",
    "author": "XXP LLC, Odoo Community Association (OCA)",
    "license": "LGPL-3",
    "depends": ["sale"],
    "data": [
        "security/ir.model.access.csv",
        "wizards/sale_order_apply_pricelist_views.xml",
    ],
}
