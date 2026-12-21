# Copyright 2026 Goodahead
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import logging

from odoo import api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class SaleOrder(models.Model):
    _inherit = "sale.order"

    auto_ship = fields.Boolean(
        string="Auto-ship",
        compute="_compute_auto_ship",
        store=True,
        readonly=False,
        precompute=True,
        help="On confirmation, the delivery is marked Auto-ship and validated "
        "automatically once all products are reserved, if its warehouse "
        "allows it, and the order is invoiced once fully shipped.",
    )
    auto_ship_invoice_failed = fields.Boolean(
        string="Auto-invoicing Failed",
        copy=False,
        readonly=True,
        help="Automatic invoicing failed for this order. It is not retried: "
        "invoice it by hand.",
    )

    @api.depends("partner_id")
    def _compute_auto_ship(self):
        for order in self:
            order.auto_ship = order.partner_id.commercial_partner_id.auto_ship

    def _action_confirm(self):
        res = super()._action_confirm()
        self.filtered("auto_ship")._auto_ship_mark_deliveries()
        return res

    def _auto_ship_mark_deliveries(self):
        """Mark the open deliveries of confirmed auto-ship orders, in
        warehouses that allow it, and explain the outcome on the order."""
        for order in self:
            deliveries = order.picking_ids.filtered(
                lambda p: p.picking_type_code == "outgoing"
                and p.state not in ("done", "cancel")
            )
            for picking in deliveries:
                warehouse = picking.picking_type_id.warehouse_id
                if warehouse.auto_ship_allowed:
                    picking.with_context(auto_ship_skip_note=True).auto_ship = True
                    body = self.env._(
                        "Auto-ship: delivery %(picking)s will be validated "
                        "automatically once all products are reserved, and the "
                        "order will be invoiced.",
                        picking=picking._get_html_link(),
                    )
                else:
                    body = self.env._(
                        "Auto-ship is not allowed in warehouse %(warehouse)s. "
                        "Delivery %(picking)s will be handled by hand.",
                        warehouse=warehouse.display_name,
                        picking=picking._get_html_link(),
                    )
                order._message_log(body=body)

    @api.model
    def _auto_ship_invoice_domain(self):
        return [
            ("auto_ship", "=", True),
            ("state", "=", "sale"),
            ("invoice_status", "=", "to invoice"),
            ("auto_ship_invoice_failed", "=", False),
        ]

    def _auto_ship_is_ready_to_invoice(self):
        """Every delivery is done or cancelled and still marked Auto-ship,
        whoever validated it."""
        self.ensure_one()
        deliveries = self.picking_ids.filtered(
            lambda p: p.picking_type_code == "outgoing"
        )
        return (
            any(p.state == "done" for p in deliveries)
            and all(p.state in ("done", "cancel") for p in deliveries)
            and all(deliveries.mapped("auto_ship"))
        )

    @api.model
    def _auto_ship_invoice_orders(self):
        """Invoice fully shipped auto-ship orders, each committed on its own.
        An order that fails is flagged and never retried; the others are
        still processed. Return False when the run is out of time."""
        cron = self.env["ir.cron"]
        domain = self._auto_ship_invoice_domain()
        orders = self.search(domain, order="id").filtered(
            lambda o: o._auto_ship_is_ready_to_invoice()
        )
        cron._commit_progress(remaining=len(orders))
        for order in orders:
            # Skip an order someone is invoicing right now: next run.
            order = order.try_lock_for_update().filtered_domain(domain)
            if order and order._auto_ship_is_ready_to_invoice():
                order = order.with_company(order.company_id)
                try:
                    with self.env.cr.savepoint():
                        order._auto_ship_invoice()
                except UserError as error:
                    order._auto_ship_invoice_failed(error)
            if not cron._commit_progress(1):
                return False
        return True

    def _auto_ship_invoice(self):
        """Same as Create Invoice (regular invoice) then Confirm."""
        self.ensure_one()
        invoices = self._create_invoices(final=True)
        invoices.action_post()
        for invoice in invoices:
            self._message_log(
                body=self.env._(
                    "Invoice %(invoice)s created and confirmed automatically.",
                    invoice=invoice._get_html_link(),
                )
            )
        return invoices

    def _auto_ship_invoice_failed(self, error):
        self.ensure_one()
        _logger.warning(
            "Auto-ship: order %s could not be invoiced: %s", self.name, error
        )
        self.auto_ship_invoice_failed = True
        message = self.env._(
            "Automatic invoicing failed: %(error)s. Invoice this order by hand.",
            error=str(error),
        )
        self._message_log(body=message)
        if self.user_id:
            self.activity_schedule(
                "mail.mail_activity_data_todo",
                summary=self.env._("Invoice by hand"),
                note=message,
                user_id=self.user_id.id,
            )
