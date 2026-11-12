# Copyright 2026 Binhex
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Enable the option on every company of an upgraded database, so it
    keeps grouping deliveries by commitment date. New installations leave
    it off."""
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    env["res.company"].search([]).write({"sale_group_by_commitment_date": True})
