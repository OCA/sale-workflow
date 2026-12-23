# Copyright 2026 Innovyou - Lorenzo Battistini
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

{
    "name": "Sale Stock Picking Blocking Task",
    "summary": "Block the deliveries of a sale order until the tasks of its "
    "services are closed.",
    "version": "18.0.1.0.0",
    "category": "Sales",
    "author": "Innovyou, Odoo Community Association (OCA)",
    "website": "https://github.com/OCA/sale-workflow",
    "maintainers": ["eLBati"],
    "license": "AGPL-3",
    "depends": ["sale_project", "sale_stock_picking_blocking"],
    "data": ["views/product_template_views.xml"],
}
