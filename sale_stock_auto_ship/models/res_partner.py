# Copyright 2026 Goodahead
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    auto_ship = fields.Boolean(
        string="Auto-ship orders",
        help="Deliveries of this customer's orders are validated automatically "
        "once all products are reserved, in warehouses that allow it. "
        "Managed on the company for its contacts.",
    )

    @api.model
    def _commercial_fields(self):
        return super()._commercial_fields() + ["auto_ship"]
