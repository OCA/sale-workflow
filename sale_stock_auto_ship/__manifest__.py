# Copyright 2026 Goodahead
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

{
    "name": "Sale Stock Auto Ship",
    "summary": "Validate deliveries of regular customers automatically "
    "once all products are reserved",
    "version": "19.0.1.0.0",
    "category": "Inventory/Delivery",
    "website": "https://github.com/OCA/sale-workflow",
    "author": "Goodahead, Odoo Community Association (OCA)",
    "license": "AGPL-3",
    "depends": ["sale_stock"],
    "data": [
        "data/ir_cron.xml",
        "views/res_partner_views.xml",
        "views/sale_order_views.xml",
        "views/stock_warehouse_views.xml",
        "views/stock_picking_views.xml",
    ],
    "demo": ["demo/sale_stock_auto_ship_demo.xml"],
    "installable": True,
}
