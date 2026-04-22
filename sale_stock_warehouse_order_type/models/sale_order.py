# Copyright 2025 Tecnativa - Eduardo Ezerouali
# Copyright 2026 Tecnativa - Sergio Teruel
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl)

from odoo import api, models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    @api.depends("type_id")
    def _compute_warehouse_id(self):
        """
        The order to apply default warehouse in a sale order is
        1 - Shipping address, if prioritized in the company settings
        2 - Partner address
        3 - Sales Person
        4 - Sale order type setting
        The inherit method already checks if the sale order type has not warehouse.
        """
        # As in core, keep the warehouse of confirmed orders
        orders = self.filtered(lambda o: o.state in ("draft", "sent") or not o.ids)
        res = super(SaleOrder, orders)._compute_warehouse_id()
        for order in orders.filtered("type_id"):
            order = order.with_company(order.company_id)
            warehouse = (
                (
                    order.company_id.sale_warehouse_by_partner_shipping
                    and order.partner_shipping_id.sale_warehouse_id
                )
                or order.partner_id.sale_warehouse_id
                or order.user_id.property_warehouse_id
                or order.type_id.warehouse_id
            )
            if warehouse:
                order.warehouse_id = warehouse
        return res
