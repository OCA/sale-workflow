# Copyright 2026 Innovyou - Lorenzo Battistini
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import models


class ProjectTask(models.Model):
    _inherit = "project.task"

    def _get_task_delivery_block_fields(self):
        """Fields that can make the deliveries of the sale order be released."""
        return {"active", "project_id", "sale_line_id", "sale_order_id", "state"}

    def _get_task_delivery_block_orders(self):
        tasks = self.sudo()
        return tasks.sale_order_id | tasks.sale_line_id.order_id

    def write(self, vals):
        if not self._get_task_delivery_block_fields() & vals.keys():
            return super().write(vals)
        orders = self._get_task_delivery_block_orders()
        res = super().write(vals)
        orders |= self._get_task_delivery_block_orders()
        orders._update_task_delivery_block()
        return res

    def unlink(self):
        tasks = self | self._get_all_subtasks()
        orders = tasks._get_task_delivery_block_orders()
        res = super().unlink()
        orders._update_task_delivery_block()
        return res
