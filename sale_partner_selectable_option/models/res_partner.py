# Copyright 2021 Tecnativa - Víctor Martínez
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields, models


class Partner(models.Model):
    _inherit = "res.partner"

    sale_selectable = fields.Boolean(
        string="Selectable in sale orders",
        default=lambda self: (
            self.env["ir.config_parameter"]
            .sudo()
            .get_bool("sale_partner_selectable_option.default_sale_selectable")
        ),
    )
