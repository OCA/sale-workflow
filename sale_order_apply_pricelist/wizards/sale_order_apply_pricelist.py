# Copyright (C) 2026 XXP LLC
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class SaleOrderApplyPricelistWizard(models.TransientModel):
    _name = "sale.order.apply.pricelist.wizard"
    _description = "Apply Pricelist on Quotations"

    company_id = fields.Many2one(
        comodel_name="res.company",
        readonly=True,
    )
    pricelist_id = fields.Many2one(
        comodel_name="product.pricelist",
        required=True,
        domain="['|', ('company_id', '=', False), ('company_id', '=', company_id)]",
    )

    def _format_names(self, orders):
        """Return a bullet list of sale order names.

        Args:
            orders (sale.order): Records to list.

        Returns:
            str: One ``- name`` line for each order.
        """
        return "\n".join(f"- {name}" for name in orders.mapped("name"))

    def _get_selected_orders(self):
        """Return the sale orders selected in the list.

        Returns:
            sale.order: Selected orders from the action context.

        Raises:
            UserError: The context has no ``sale.order`` records.
        """
        if self.env.context.get("active_model") != "sale.order":
            raise UserError(_("Select quotations to apply a pricelist."))
        orders = (
            self.env["sale.order"]
            .browse(self.env.context.get("active_ids") or [])
            .exists()
        )
        if not orders:
            raise UserError(_("Select quotations to apply a pricelist."))
        return orders

    def _check_orders(self, orders):
        """Reject records that are not quotations of one company.

        Args:
            orders (sale.order): Records selected for the action.

        Returns:
            sale.order: The same records when every check passes.

        Raises:
            UserError: A record is not a quotation, or the companies differ.
        """
        blocked = orders.filtered(lambda order: order.state not in ("draft", "sent"))
        if blocked:
            raise UserError(
                _(
                    "You can apply a pricelist only to quotations "
                    "(Quotation or Quotation Sent).\n"
                    "These records are not quotations:\n%(names)s",
                    names=self._format_names(blocked),
                )
            )
        if len(orders.company_id) > 1:
            raise UserError(
                _(
                    "You can apply a pricelist only to quotations of one company.\n"
                    "These quotations do not share one company:\n%(names)s",
                    names=self._format_names(orders),
                )
            )
        return orders

    def _check_pricelist_company(self, orders):
        """Reject a pricelist that belongs to another company.

        Args:
            orders (sale.order): Quotations that will receive the pricelist.

        Raises:
            UserError: The pricelist company is set and is not the order company.
        """
        pricelist_company = self.pricelist_id.company_id
        if pricelist_company and pricelist_company != orders.company_id:
            raise UserError(
                _(
                    "The pricelist %(pricelist)s belongs to company %(company)s.",
                    pricelist=self.pricelist_id.display_name,
                    company=pricelist_company.display_name,
                )
            )

    @api.model
    def default_get(self, fields_list):
        """Set the company and reject a selection that is not quotations.

        Args:
            fields_list (list): Field names requested by the form.

        Returns:
            dict: Default values for the wizard.

        Raises:
            UserError: The selection is empty, not quotations, or multi-company.
        """
        values = super().default_get(fields_list)
        orders = self._check_orders(self._get_selected_orders())
        values["company_id"] = orders.company_id.id
        return values

    def action_confirm(self):
        """Write the pricelist and recompute prices on each quotation.

        Returns:
            dict: Action that closes the wizard.

        Raises:
            UserError: A selected order is no longer a quotation, the companies
                differ, or the pricelist belongs to another company.
        """
        self.ensure_one()
        orders = self._check_orders(self._get_selected_orders())
        self._check_pricelist_company(orders)
        for order in orders:
            order.write({"pricelist_id": self.pricelist_id.id})
            order.action_update_prices()
        return {"type": "ir.actions.act_window_close"}
