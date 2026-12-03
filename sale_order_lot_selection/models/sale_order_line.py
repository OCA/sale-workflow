from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools import float_compare


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    def _selection_product_tracking(self):
        return self.env["product.product"].fields_get(
            allfields=["tracking"],
        )["tracking"]["selection"]

    product_tracking = fields.Selection(
        selection=_selection_product_tracking,
        compute="_compute_product_tracking",
    )
    domain_lot_id = fields.Binary(compute="_compute_domain_lot_id")
    lot_id = fields.Many2one(
        "stock.lot",
        "Lot",
        domain="domain_lot_id",
        copy=False,
        compute="_compute_lot_id",
        inverse="_inverse_lot_id",
        store=True,
        readonly=False,
        precompute=True,
    )

    @api.constrains("product_id", "lot_id", "product_uom_qty")
    def _check_product_tracking_serial_qty(self):
        for line in self.filtered(
            lambda x: x.lot_id and x.product_tracking == "serial"
        ):
            quantity = line.product_uom._compute_quantity(
                line.product_uom_qty,
                line.product_id.uom_id,
            )
            if (
                float_compare(
                    quantity,
                    1,
                    precision_rounding=line.product_uom.rounding,
                )
                > 0
            ):
                raise ValidationError(
                    self.env._(
                        "The quantity for product %(product)s "
                        "with serial/lot %(lot)s must be 1.",
                        product=line.product_id.display_name,
                        lot=line.lot_id.display_name,
                    )
                )

    def _prepare_procurement_values(self, group_id=False):
        vals = super()._prepare_procurement_values(group_id=group_id)
        if self.lot_id:
            vals["restrict_lot_id"] = self.lot_id.id
        return vals

    @api.depends("product_id")
    def _compute_product_tracking(self):
        for sol in self:
            sol.product_tracking = sol.product_id.tracking or sol.product_tracking

    def _get_lot_id_quant_domain_locations(self):
        """This method retrieves the location(s) that will later be used in
        _domain_lot_id_quant_domain(). It will be useful to extend this method if,
        for example, you want to search across different multi-warehouse
        locations.
        """
        self.ensure_one()
        return self.warehouse_id.lot_stock_id

    def _domain_lot_id_quant_domain(self):
        """This method defines the domain that will be used to obtain the appropriate
        stock.quant values and is useful for extending to other modules.
        """
        self.ensure_one()
        locations = self._get_lot_id_quant_domain_locations()
        return [
            ("product_id", "=", self.product_id.id),
            ("quantity", ">=", self.product_uom_qty),
            ("lot_id", "!=", False),
            ("location_id", "child_of", locations.ids),
        ]

    @api.depends("product_id", "product_uom_qty", "warehouse_id")
    def _compute_domain_lot_id(self):
        dp = self.env["decimal.precision"].precision_get("Product Unit of Measure")
        for sol in self:
            domain = []
            if sol.product_id and sol.product_tracking != "none":
                # Only available lots should be displayed. In pickings, the
                # corresponding stock.quant record is selected directly, so we
                # use the same filters that are used.
                quants = self.env["stock.quant"].search(
                    sol._domain_lot_id_quant_domain()
                )
                available_quants = quants.filtered(
                    lambda x, qty=sol.product_uom_qty: float_compare(
                        x.available_quantity,
                        qty,
                        precision_digits=dp,
                    )
                    >= 0
                )
                available_lots = available_quants.mapped("lot_id")
                if (
                    sol.company_id.sale_order_lot_selection_exclude_pending_orders
                    and sol.product_tracking == "serial"
                ):
                    available_lots -= (
                        self.env["sale.order.line"]
                        .sudo()
                        .search(
                            [
                                ("state", "in", ("draft", "sent")),
                                ("lot_id", "!=", False),
                                ("product_uom_qty", ">", 0),
                                ("id", "!=", sol._origin.id or 0),
                            ]
                        )
                        .mapped("lot_id")
                    )
                domain = [("id", "in", available_lots.ids)]
            sol.domain_lot_id = domain

    @api.depends("product_id")
    def _compute_lot_id(self):
        for sol in self:
            if sol.product_id != sol.lot_id.product_id:
                sol.lot_id = False

    def _inverse_lot_id(self):
        for item in self.filtered(
            lambda x: x.product_id and x.product_tracking != "none" and x.move_ids
        ):
            moves = item.move_ids.filtered(lambda x: x.restrict_lot_id)
            if moves and all(move.state == "done" for move in moves):
                raise ValidationError(
                    self.env._(
                        "You can't modify the Lot/Serial number "
                        "because all the stock moves have already been done."
                    )
                )
            pending_moves = moves.filtered(lambda x: x.state not in ("cancel", "done"))
            # It is important to exclude pending return stock moves if the source move
            # is no longer pending; otherwise, a "lot incompatibility" error will occur
            # in stock_restrict_lot
            moves_to_exclude = self.env["stock.move"]
            for move in pending_moves.filtered(lambda x: x.origin_returned_move_id):
                if move.origin_returned_move_id not in pending_moves:
                    moves_to_exclude = move
            pending_moves -= moves_to_exclude
            if pending_moves:
                pending_moves._set_restrict_lot_id_from_sol(item.lot_id)
