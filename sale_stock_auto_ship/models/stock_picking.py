# Copyright 2026 Goodahead
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import logging

from odoo import api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class StockPicking(models.Model):
    _inherit = "stock.picking"

    auto_ship = fields.Boolean(
        string="Auto-ship",
        tracking=True,
        help="Validated automatically once all products are reserved, if the "
        "warehouse allows auto-ship. Untick it to handle this delivery by hand.",
    )
    auto_ship_error = fields.Char(
        string="Auto-ship Error",
        copy=False,
        readonly=True,
        help="Why the last automatic validation failed. Cleared once it works.",
    )
    auto_ship_allowed = fields.Boolean(
        related="picking_type_id.warehouse_id.auto_ship_allowed",
        string="Auto-ship Allowed in Warehouse",
    )

    def write(self, vals):
        if "auto_ship" not in vals or self.env.context.get("auto_ship_skip_note"):
            return super().write(vals)
        changed = self.filtered(lambda p: p.auto_ship != bool(vals["auto_ship"]))
        res = super().write(vals)
        changed._auto_ship_notify_toggle()
        return res

    def _auto_ship_notify_toggle(self):
        """Tell the sales order when someone turns auto-ship off or on."""
        for picking in self.filtered("sale_id"):
            if picking.auto_ship:
                body = self.env._(
                    "Auto-ship turned back on for delivery %(picking)s.",
                    picking=picking._get_html_link(),
                )
            else:
                body = self.env._(
                    "Auto-ship turned off on delivery %(picking)s. "
                    "Validate it and invoice the order by hand.",
                    picking=picking._get_html_link(),
                )
            # Warehouse users may not have access to sales orders.
            picking.sale_id.sudo()._message_log(
                body=body, author_id=self.env.user.partner_id.id
            )

    @api.model
    def _auto_ship_domain(self):
        return [
            ("auto_ship", "=", True),
            ("picking_type_code", "=", "outgoing"),
            ("state", "in", ("confirmed", "waiting", "assigned")),
            ("picking_type_id.warehouse_id.auto_ship_allowed", "=", True),
        ]

    @api.model
    def _cron_auto_ship(self):
        """Hourly job (scheduled action "Auto-ship"): ship, then invoice."""
        if self._auto_ship_deliveries():
            self.env["sale.order"]._auto_ship_invoice_orders()

    @api.model
    def _auto_ship_deliveries(self):
        """Reserve auto-ship deliveries and validate the fully reserved ones.

        Each delivery is committed on its own, so a failure or a timeout
        never undoes the others. Return False when the run is out of time:
        the scheduler then resumes it with the remaining deliveries.
        """
        cron = self.env["ir.cron"]
        domain = self._auto_ship_domain()
        pickings = self.search(domain, order="scheduled_date, id")
        cron._commit_progress(remaining=len(pickings))
        for picking in pickings:
            # Skip a delivery someone is working on right now: next run.
            picking = picking.try_lock_for_update().filtered_domain(domain)
            if picking:
                picking.with_company(picking.company_id)._auto_ship_try()
            if not cron._commit_progress(1):
                return False
        return True

    def _auto_ship_try(self):
        """Process the delivery; if it fails, undo it and report the error."""
        self.ensure_one()
        try:
            with self.env.cr.savepoint():
                self._auto_ship_process()
        except UserError as error:
            self._auto_ship_report_error(str(error))
        else:
            if self.auto_ship_error:
                self.auto_ship_error = False

    def _auto_ship_process(self):
        """Reserve the delivery like Check Availability, then validate it if
        every product is fully reserved. Return whether it was validated."""
        self.ensure_one()
        self.action_assign()
        if not self._auto_ship_is_fully_reserved():
            return False
        action = self.with_context(skip_sms=True).button_validate()
        if self.state != "done":
            # A pre-validation wizard needs someone to answer it.
            raise UserError(
                self.env._(
                    "Validation needs a user decision (%(step)s).",
                    step=isinstance(action, dict) and action.get("name") or "",
                )
            )
        self._auto_ship_notify_done()
        return True

    def _auto_ship_is_fully_reserved(self):
        self.ensure_one()
        moves = self.move_ids.filtered(lambda m: m.state != "cancel")
        # Check the moves: with "As soon as possible" shipping policy the
        # picking is Ready even when only part of the products is reserved.
        return bool(moves) and all(move.state == "assigned" for move in moves)

    def _auto_ship_report_error(self, error):
        """Make the failure visible on the delivery and the order, once per
        distinct error: the delivery is retried at every run."""
        self.ensure_one()
        _logger.warning(
            "Auto-ship: delivery %s could not be validated: %s",
            self.display_name,
            error,
        )
        if self.auto_ship_error == error:
            return
        self.auto_ship_error = error
        self._message_log(
            body=self.env._(
                "Auto-ship could not validate this delivery: %(error)s",
                error=error,
            )
        )
        if self.sale_id:
            self.sale_id._message_log(
                body=self.env._(
                    "Auto-ship could not validate delivery %(picking)s: "
                    "%(error)s. It is retried at every run; untick Auto-ship "
                    "on the delivery to handle it by hand.",
                    picking=self._get_html_link(),
                    error=error,
                )
            )

    def _auto_ship_notify_done(self):
        self.ensure_one()
        self._message_log(body=self.env._("Validated automatically by Auto-ship."))
        if self.sale_id:
            self.sale_id._message_log(
                body=self.env._(
                    "Delivery %(picking)s validated automatically.",
                    picking=self._get_html_link(),
                )
            )
