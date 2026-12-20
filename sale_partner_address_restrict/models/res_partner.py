# Copyright 2025 ForgeFlow S.L.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

from odoo import api, fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    is_dropship_address = fields.Boolean(string="Dropship Address")

    @api.depends("is_dropship_address")
    def _compute_complete_name(self):
        # complete_name is stored and used for name search: make sure it is
        # recomputed when the dropship flag is toggled.
        return super()._compute_complete_name()

    def _get_complete_name(self):
        res = super()._get_complete_name()
        if not self.is_dropship_address or not self.name or self.type != "delivery":
            return res
        return self.name.strip()
