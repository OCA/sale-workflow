# Copyright 2026 Innovyou - Lorenzo Battistini
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = "product.template"

    default_delivery_block_reason_id = fields.Many2one(
        comodel_name="sale.delivery.block.reason",
        string="Default Delivery Block Reason",
        help="Sales orders with this service are confirmed with this delivery block "
        "reason. The block is released when all the tasks of the order in the project "
        "of the service are closed.",
    )
