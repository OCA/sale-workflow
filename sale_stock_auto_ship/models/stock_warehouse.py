# Copyright 2026 Goodahead
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class StockWarehouse(models.Model):
    _inherit = "stock.warehouse"

    auto_ship_allowed = fields.Boolean(
        string="Allow auto-ship",
        help="Deliveries marked Auto-ship in this warehouse are validated "
        "automatically once all products are reserved. Only available for "
        "warehouses that deliver in one step. Turning it off pauses them.",
    )

    @api.constrains("auto_ship_allowed", "delivery_steps")
    def _check_auto_ship_allowed_delivery_steps(self):
        for warehouse in self:
            if warehouse.auto_ship_allowed and warehouse.delivery_steps != "ship_only":
                raise ValidationError(
                    self.env._(
                        "Auto-ship is only possible in warehouses that deliver "
                        "in one step. Warehouse %(warehouse)s: untick "
                        "'Allow auto-ship' or switch Outgoing Shipments back "
                        "to one step.",
                        warehouse=warehouse.display_name,
                    )
                )
