# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Recompute amount_total_curr, which was multiplied by the currency
    rate instead of divided, for orders not in the company currency."""
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    field = env["sale.order"]._fields["amount_total_curr"]
    companies = env["res.company"].with_context(active_test=False).search([])
    for company in companies:
        orders = env["sale.order"].search(
            [
                ("company_id", "=", company.id),
                ("currency_id", "!=", company.currency_id.id),
            ]
        )
        if orders:
            env.add_to_compute(field, orders)
            orders.flush_recordset(["amount_total_curr"])
