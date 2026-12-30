# Copyright 2026 Tecnativa - Carlos Dauden
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = "product.template"

    combo_hide_composition = fields.Boolean(
        string="Hide Composition",
        help="Sale order lines of this combo hide their items on quotations and "
        "invoices, which show one line per tax instead.",
    )
