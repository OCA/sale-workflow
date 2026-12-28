# Copyright 2026 KMEE
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class SaleOrder(models.Model):
    _inherit = "sale.order"

    installment_surcharge_amount = fields.Monetary(
        compute="_compute_installment_surcharge_amount",
        help="Interest charged by the company for the installments, taxes included.",
    )

    @api.depends("order_line.is_installment_surcharge", "order_line.price_total")
    def _compute_installment_surcharge_amount(self):
        for order in self:
            order.installment_surcharge_amount = sum(
                order._get_installment_surcharge_lines().mapped("price_total")
            )

    def _get_installment_surcharge_lines(self):
        self.ensure_one()
        return self.order_line.filtered("is_installment_surcharge")

    def _get_copiable_order_lines(self):
        return (
            super()
            ._get_copiable_order_lines()
            .filtered(lambda line: not line.is_installment_surcharge)
        )

    def _can_take_installment_surcharge(self, amount=None):
        """Whether a payment of `amount` can add a surcharge to the order: only
        a quotation without payment or surcharge, paid in full."""
        self.ensure_one()
        if self.state not in ("draft", "sent") or self.locked:
            return False
        if not self.currency_id.is_zero(self.amount_paid):
            return False
        if not self.currency_id.is_zero(self.installment_surcharge_amount):
            return False
        return amount is None or not self.currency_id.compare_amounts(
            amount, self.amount_total
        )

    def _set_installment_surcharge(self, product, installments, amount):
        """Add the surcharge so that the total of the order grows by `amount`,
        the interest shown to the payer, taxes of the product included."""
        self.ensure_one()
        if not product:
            raise UserError(_("The installment plan has no surcharge product."))
        self._get_installment_surcharge_lines().unlink()
        if self.currency_id.is_zero(amount or 0.0):
            return self.env["sale.order.line"]
        total_before = self.amount_total
        line = self.env["sale.order.line"].create(
            self._prepare_installment_surcharge_line_vals(product, installments, amount)
        )
        for _attempt in range(3):
            added = self.amount_total - total_before
            if self.currency_id.is_zero(added - amount) or not added:
                break
            line.price_unit = line.price_unit * amount / added
        self._fit_installment_surcharge(line, total_before, amount)
        return line

    def _fit_installment_surcharge(self, line, total_before, amount):
        """With a tax on the line, a cent more or less on the price can skip the
        amount to match: keep the price whose total is the interest or, failing
        that, the closest one that does not exceed it, so that the order is not
        left with a cent that the payment does not cover."""
        self.ensure_one()
        currency = self.currency_id
        if currency.is_zero(self.amount_total - total_before - amount):
            return
        base = line.price_unit
        best = None
        for step in (0, -1, 1, -2, 2, -3, 3):
            line.price_unit = base + step * currency.rounding
            gap = amount - (self.amount_total - total_before)
            if currency.is_zero(gap):
                return
            if gap > 0 and (best is None or gap < best[0]):
                best = (gap, line.price_unit)
        line.price_unit = best[1] if best else base

    def _prepare_installment_surcharge_line_vals(self, product, installments, amount):
        self.ensure_one()
        product = product.with_context(lang=self.partner_id.lang)
        taxes = product.taxes_id._filter_taxes_by_company(self.company_id)
        if self.fiscal_position_id:
            taxes = self.fiscal_position_id.map_tax(taxes)
        values = {
            "order_id": self.id,
            "product_id": product.id,
            "name": _(
                "%(product)s (%(count)sx)",
                product=product.display_name,
                count=installments,
            ),
            "product_uom_qty": 1,
            "product_uom": product.uom_id.id,
            "price_unit": amount,
            "discount": 0.0,
            "tax_id": [fields.Command.set(taxes.ids)],
            "is_installment_surcharge": True,
        }
        other_lines = self.order_line.filtered(
            lambda line: not line.is_installment_surcharge
        )
        if other_lines:
            values["sequence"] = max(other_lines.mapped("sequence")) + 1
        return values
