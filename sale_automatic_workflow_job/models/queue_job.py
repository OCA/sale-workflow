# Copyright 2020 Ecosoft Co., Ltd. (http://ecosoft.co.th)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import models
from odoo.tools.sql import create_index


class QueueJob(models.Model):
    """Job status and result"""

    _inherit = "queue.job"

    def init(self):
        res = super().init()
        create_index(
            self.env.cr,
            "queue_job_identity_key_failed_index",
            self._table,
            ["identity_key"],
            where="state = 'failed' AND identity_key IS NOT NULL",
        )
        return res

    def _related_action_sale_automatic_workflow(self):
        obj = self.args[0]
        action = {
            "name": self.env._("Sale Automatic Workflow Job"),
            "type": "ir.actions.act_window",
            "res_model": obj._name,
            "view_mode": "form",
            "res_id": obj.id,
        }
        return action
