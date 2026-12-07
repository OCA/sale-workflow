# Copyright 2026 ForgeFlow S.L.
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo.tools.sql import column_exists


def migrate(cr, version):
    if not version:
        return
    if column_exists(cr, "res_partner", "sale_incoterm_id") and column_exists(
        cr, "res_partner", "incoterm_id"
    ):
        cr.execute(
            """
            UPDATE res_partner
            SET incoterm_id = sale_incoterm_id
            WHERE sale_incoterm_id IS NOT NULL AND incoterm_id IS NULL
            """
        )
