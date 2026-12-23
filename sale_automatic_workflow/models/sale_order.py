# Copyright 2011 Akretion Sébastien BEAU <sebastien.beau@akretion.com>
# Copyright 2013 Camptocamp SA (author: Guewen Baconnier)
# Copyright 2016 Sodexis
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import api, fields, models
from odoo.tools import float_compare


class SaleOrder(models.Model):
    _inherit = "sale.order"

    workflow_process_id = fields.Many2one(
        comodel_name="sale.workflow.process",
        string="Automatic Workflow",
        ondelete="restrict",
        copy=False,
    )
    all_qty_delivered = fields.Boolean(
        compute="_compute_all_qty_delivered",
        string="All quantities delivered",
        store=True,
    )

    @api.depends("order_line.qty_delivered", "order_line.product_uom_qty")
    def _compute_all_qty_delivered(self):
        precision = self.env["decimal.precision"].precision_get(
            "Product Unit of Measure"
        )
        for order in self:
            order.all_qty_delivered = all(
                line.product_id.type == "service"
                or float_compare(
                    line.qty_delivered, line.product_uom_qty, precision_digits=precision
                )
                == 0
                for line in order.order_line
            )

    def _get_sale_workflow_copy_mode(self):
        return (
            self.env["ir.config_parameter"]
            .sudo()
            .get_param("sale_automatic_workflow.sale_workflow_copy_mode", "no_copy")
        )

    def copy_data(self, default=None):
        vals_list = super().copy_data(default=default)
        # ``workflow_process_id`` has ``copy=False`` by default.
        # When the global ``sale_workflow_copy_mode`` setting is "copy"
        #   -> propagate the origin workflow on duplication
        #   (this also covers sale order splits, which go through ``copy``).
        mode = self._get_sale_workflow_copy_mode()
        if mode == "copy":
            for order, vals in zip(self, vals_list, strict=False):
                vals.setdefault("workflow_process_id", order.workflow_process_id.id)
        return vals_list

    def _prepare_invoice(self):
        invoice_vals = super()._prepare_invoice()
        workflow = self.workflow_process_id
        if not workflow:
            return invoice_vals
        invoice_vals["workflow_process_id"] = workflow.id
        if workflow.invoice_date_is_order_date:
            invoice_vals["invoice_date"] = fields.Date.context_today(
                self, self.date_order
            )
        if workflow.property_journal_id:
            invoice_vals["journal_id"] = workflow.property_journal_id.id
        return invoice_vals

    @api.onchange("workflow_process_id")
    def _onchange_workflow_process_id(self):
        if self.workflow_process_id.warning:
            warning = {
                "title": self.env._("Workflow Warning"),
                "message": self.workflow_process_id.warning,
            }
            return {"warning": warning}

    @api.depends("partner_id", "user_id", "workflow_process_id")
    def _compute_team_id(self):  # pylint: disable=W8110
        super()._compute_team_id()
        for order in self:
            if order.workflow_process_id.team_id:
                order.team_id = order.workflow_process_id.team_id

    def _get_service_lines_to_mark_as_delivered(self):
        """Return the service lines to mark as delivered before invoicing.

        By default, all manual service lines that are not delivered yet.
        """
        self.ensure_one()
        return self.order_line.filtered(
            lambda line: line.qty_delivered_method == "manual"
            and not line.qty_delivered
        )

    def _create_invoices(self, grouped=False, final=False, date=None):
        for order in self:
            if not order.workflow_process_id.invoice_service_delivery:
                continue
            for line in order._get_service_lines_to_mark_as_delivered():
                line.write({"qty_delivered": line.product_uom_qty})
        return super()._create_invoices(grouped=grouped, final=final, date=date)

    def write(self, vals):
        if vals.get("state") == "sale" and vals.get("date_order"):
            sales_keep_order_date = self.filtered(
                lambda sale: sale.workflow_process_id.invoice_date_is_order_date
            )
            if sales_keep_order_date:
                new_vals = vals.copy()
                del new_vals["date_order"]
                res = super(SaleOrder, sales_keep_order_date).write(new_vals)
                res |= super(SaleOrder, self - sales_keep_order_date).write(vals)
                return res
        return super().write(vals)
