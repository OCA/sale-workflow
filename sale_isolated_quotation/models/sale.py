# © 2017 Ecosoft (ecosoft.co.th).
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class SaleOrder(models.Model):
    _inherit = "sale.order"

    order_sequence = fields.Boolean(readonly=True, index=True)
    quote_id = fields.Many2one(
        comodel_name="sale.order",
        string="Quotation",
        readonly=True,
        ondelete="restrict",
        copy=False,
        help="For Sales Order, this field references to its Quotation",
    )
    order_id = fields.Many2one(
        comodel_name="sale.order",
        string="Order",
        readonly=True,
        ondelete="restrict",
        copy=False,
        help="For Quotation, this field references to its Sales Order",
    )
    quotation_state = fields.Selection(
        selection=[
            ("draft", "Quotation"),
            ("sent", "Quotation Sent"),
            ("done", "Converted to Order"),
            ("sale", "Sales Order"),
            ("cancel", "Cancelled"),
        ],
        string="Quotation Status",
        compute="_compute_quotation_state",
        help="Only relative quotation states. A quotation converted to an "
        "order is shown as 'done' (Odoo 18 has no 'done' state anymore).",
    )

    @api.depends("state", "order_id")
    def _compute_quotation_state(self):
        for order in self:
            if order.order_id and order.state in ("draft", "sent"):
                order.quotation_state = "done"
            else:
                order.quotation_state = order.state

    @api.model
    def is_using_quotation_number(self, vals):
        # By pass keep_name_so setting totally to keep it simple
        order_sequence = vals.get("order_sequence")
        order_sequence = order_sequence or self.env.context.get("order_sequence")
        return not order_sequence

    def _prepare_order_from_quotation(self):
        self.ensure_one()
        return {
            "name": self.env["ir.sequence"].next_by_code("sale.order") or "/",
            "order_sequence": True,
            "quote_id": self.id,
            "client_order_ref": self.client_order_ref,
        }

    def action_convert_to_order(self):
        self.ensure_one()
        if self.order_sequence:
            raise UserError(_("Only quotation can convert to order"))
        order = self.copy(self._prepare_order_from_quotation())
        self.order_id = order.id  # Reference from this quotation to order
        if self.state in ("draft", "sent"):
            # Odoo 18 has no 'done' state: lock the converted quotation
            self.action_lock()
        return self.open_duplicated_sale_order()

    def _accept_quotation(self):
        """The customer accepted the quotation online, by signature or payment.

        A quotation is never confirmed: it stays a sent quotation, so that the
        salesperson can still convert it to an order.
        """
        self.filtered(lambda quotation: quotation.state == "draft").write(
            {"state": "sent"}
        )
        for quotation in self:
            quotation.message_post(
                body=_(
                    "The customer accepted the quotation online. It stays a "
                    "quotation until it is converted to an order."
                ),
                author_id=self.env.ref("base.partner_root").id,
                subtype_xmlid="mail.mt_note",
            )

    def _validate_order(self):
        """Accept the quotations instead of confirming them.

        Called when the customer signs the quotation on the portal.
        """
        quotations = self.filtered(lambda order: not order.order_sequence)
        quotations._accept_quotation()
        return super(SaleOrder, self - quotations)._validate_order()

    def open_duplicated_sale_order(self):
        return {
            "name": _("Sales Order"),
            "view_mode": "form",
            "view_id": False,
            "res_model": "sale.order",
            "context": {"default_order_sequence": True, "order_sequence": True},
            "type": "ir.actions.act_window",
            "target": "current",
            "domain": "[('order_sequence', '=', True)]",
            "res_id": self.order_id and self.order_id.id or False,
        }
