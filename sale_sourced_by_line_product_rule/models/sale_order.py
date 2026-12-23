# Copyright 2023 Akretion
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import api, fields, models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    warehouse_rule_need_change = fields.Html(
        compute="_compute_warehouse_rule_need_change"
    )

    @api.depends(
        "order_line.warehouse_id", "order_line.product_id.type", "warehouse_id"
    )
    def _compute_warehouse_rule_need_change(self):
        for rec in self:
            warehouses = rec._get_source_warehouses()
            rec.warehouse_rule_need_change = (
                self.env._(
                    "The delivery will be sent from %s, "
                    "you can change the warehouse or "
                    "it will be done at the order confirmation.",
                    warehouses.name,
                )
                if len(warehouses) == 1 and warehouses != rec.warehouse_id
                else False
            )


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    def _compute_warehouse_id(self):
        res = super()._compute_warehouse_id()
        for line in self.filtered("is_warehouse_id_following_order"):
            rule_warehouse = line._get_rule_warehouse()
            if rule_warehouse:
                line.warehouse_id = rule_warehouse
        return res

    def _inverse_warehouse_id(self):
        res = super()._inverse_warehouse_id()
        for line in self:
            rule_warehouse = line._get_rule_warehouse()
            if rule_warehouse:
                line.is_warehouse_id_following_order = (
                    not line.warehouse_id or line.warehouse_id == rule_warehouse
                )
        return res

    def _get_rule_warehouse(self):
        self.ensure_one()
        company = self.order_id.company_id
        product = self.product_id.with_company(company)
        return product.variant_warehouse_id.filtered(lambda w: w.company_id == company)
