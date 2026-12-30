# Copyright ACSONE SA/NV
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    sale_group_by_commitment_date = fields.Boolean(
        string="Group Deliveries by Commitment Date",
        help="Create one procurement group per commitment date of the sale "
        "order lines, so that each date gets its own deliveries.",
    )
