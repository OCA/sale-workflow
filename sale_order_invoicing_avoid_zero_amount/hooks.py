# Copyright 2026 Tecnativa
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).


def post_init_hook(env):
    """Refresh the already stored invoice status of the pending lines and orders."""
    lines = env["sale.order.line"].search(
        [("invoice_status", "=", "to invoice"), ("price_total", "=", 0)]
    )
    env.add_to_compute(lines._fields["invoice_status"], lines)
    orders = lines.order_id
    env.add_to_compute(orders._fields["invoice_status"], orders)
