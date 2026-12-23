# Copyright 2026 Innovyou - Lorenzo Battistini
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from datetime import timedelta

from odoo import fields, models


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    def _filter_task_delivery_block(self):
        """Lines whose service blocks the deliveries until its tasks are closed."""
        return self.filtered(
            lambda line: line.product_id.service_tracking
            in ("task_global_project", "task_in_project")
            and line.product_id.default_delivery_block_reason_id
        )

    def _get_task_delivery_block_projects(self):
        """Projects whose tasks block the deliveries of the order.

        The project of the generated task is added to the configured one, so that
        changing the project of the service does not affect the confirmed orders.
        """
        self.ensure_one()
        product = self.product_id.with_company(self.company_id)
        if product.service_tracking == "task_global_project":
            project = product.project_id or self.order_id.project_id
        else:
            project = self.project_id
        return project | self.task_id.project_id

    def _prepare_procurement_values(self, group_id=False):
        values = super()._prepare_procurement_values(group_id=group_id)
        if (
            self.env.context.get("task_delivery_block_release")
            and self.order_id.order_line._filter_task_delivery_block()
        ):
            # The time spent waiting for the tasks must not plan the operations in
            # the past. The deadline is kept, to let the delay be visible.
            date_planned = fields.Datetime.now()
            if not self.order_id.commitment_date:
                lead_days = self.customer_lead - self.company_id.security_lead
                date_planned += timedelta(days=max(lead_days, 0))
            values["date_planned"] = max(values["date_planned"], date_planned)
        return values
