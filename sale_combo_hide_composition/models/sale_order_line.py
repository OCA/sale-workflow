# Copyright 2026 Tecnativa - Carlos Dauden
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import api, fields, models


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    # default=None drops the default of sale, which would skip the compute on create
    collapse_composition = fields.Boolean(
        default=None,
        compute="_compute_collapse_composition",
        store=True,
        readonly=False,
        precompute=True,
    )

    @api.depends("product_id")
    def _compute_collapse_composition(self):
        for line in self:
            # product_type and product_template_id are not computed yet on create
            if line.product_id.type == "combo":
                line.collapse_composition = line.product_id.combo_hide_composition
            else:
                # Sections keep the value set by the user
                line.collapse_composition = line.collapse_composition

    def _is_line_in_section(self, line):
        """A combo line groups its items like a section does, so the reports
        reuse the section summary grouped by tax."""
        if self.product_type == "combo":
            return bool(line.combo_item_id) and line.linked_line_id == self
        return super()._is_line_in_section(line)

    def _has_taxes(self):
        if self.product_type == "combo" and self.collapse_composition:
            return any(line._has_taxes() for line in self._get_section_lines())
        return super()._has_taxes()
