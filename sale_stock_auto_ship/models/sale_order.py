# Copyright 2026 Goodahead
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, fields, models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    auto_ship = fields.Boolean(
        string="Auto-ship",
        compute="_compute_auto_ship",
        store=True,
        readonly=False,
        precompute=True,
        help="On confirmation, the delivery is marked Auto-ship and validated "
        "automatically once all products are reserved, if its warehouse "
        "allows it.",
    )

    @api.depends("partner_id")
    def _compute_auto_ship(self):
        for order in self:
            order.auto_ship = order.partner_id.commercial_partner_id.auto_ship

    def _action_confirm(self):
        res = super()._action_confirm()
        self.filtered("auto_ship")._auto_ship_mark_deliveries()
        return res

    def _auto_ship_mark_deliveries(self):
        """Mark the open deliveries of confirmed auto-ship orders, in
        warehouses that allow it, and explain the outcome on the order."""
        for order in self:
            deliveries = order.picking_ids.filtered(
                lambda p: p.picking_type_code == "outgoing"
                and p.state not in ("done", "cancel")
            )
            for picking in deliveries:
                warehouse = picking.picking_type_id.warehouse_id
                if warehouse.auto_ship_allowed:
                    picking.with_context(auto_ship_skip_note=True).auto_ship = True
                    body = self.env._(
                        "Auto-ship: delivery %(picking)s will be validated "
                        "automatically once all products are reserved.",
                        picking=picking._get_html_link(),
                    )
                else:
                    body = self.env._(
                        "Auto-ship is not allowed in warehouse %(warehouse)s. "
                        "Delivery %(picking)s will be handled by hand.",
                        warehouse=warehouse.display_name,
                        picking=picking._get_html_link(),
                    )
                order._message_log(body=body)
