# Copyright 2026 Tecnativa - Pilar Vargas
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).
from odoo import models


class ResPartner(models.Model):
    _inherit = "res.partner"

    def can_edit_vat(self):
        # If VAT is not available, allow it to be completed.
        return not self.vat

    def _can_edit_country(self):
        # Allow completing country only if it is missing.
        self.ensure_one()
        if not self.country_id:
            return True
        return super()._can_edit_country()

    def _get_mandatory_address_fields(self, country_sudo):
        mandatory_fields = super()._get_mandatory_address_fields(country_sudo)
        if self.env.user.partner_id.can_edit_vat():
            mandatory_fields.add("vat")
        return mandatory_fields
