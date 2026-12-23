# Copyright 2026 Tecnativa - Carlos Dauden
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def _get_order_lines_to_report(self):
        return (
            super()
            ._get_order_lines_to_report()
            .filtered(
                lambda line: (
                    not (
                        line.combo_item_id and line.linked_line_id.collapse_composition
                    )
                )
            )
        )
