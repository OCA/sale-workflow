# Copyright 2026 Innovyou - Lorenzo Battistini
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from datetime import timedelta

from freezegun import freeze_time

from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tests import Form, new_test_user

from odoo.addons.base.tests.common import BaseCommon


class TestSaleStockPickingBlockingTask(BaseCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.reason, cls.other_reason = cls.env["sale.delivery.block.reason"].create(
            [{"name": "Artwork to approve"}, {"name": "Pay first"}]
        )
        cls.project, cls.other_project = cls.env["project.project"].create(
            [
                {"name": "Artworks", "allow_billable": True},
                {"name": "Other project", "allow_billable": True},
            ]
        )
        cls.goods = cls.env["product.product"].create(
            {"name": "T-shirt", "type": "consu", "is_storable": True}
        )
        cls.artwork = cls._create_service(
            name="Artwork",
            service_tracking="task_global_project",
            project_id=cls.project.id,
            default_delivery_block_reason_id=cls.reason.id,
        )
        cls.salesperson = new_test_user(
            cls.env,
            login="task_block_salesperson",
            groups="sales_team.group_sale_salesman_all_leads",
        )
        cls.project_user = new_test_user(
            cls.env, login="task_block_project", groups="project.group_project_user"
        )
        cls.payment_term = cls.env["account.payment.term"].create(
            {
                "name": "Blocked payment term",
                "default_delivery_block_reason_id": cls.other_reason.id,
            }
        )

    @classmethod
    def _create_service(cls, **values):
        return cls.env["product.product"].create({"type": "service", **values})

    @classmethod
    def _create_order(cls, services=None, **values):
        products = cls.goods | (cls.artwork if services is None else services)
        return cls.env["sale.order"].create(
            {
                "partner_id": cls.partner.id,
                "user_id": cls.salesperson.id,
                "order_line": [
                    Command.create({"product_id": product.id, "product_uom_qty": 5})
                    for product in products
                ],
                **values,
            }
        )

    @classmethod
    def _create_task(cls, order, **values):
        line = order.order_line.filtered(lambda line: line.product_id == cls.artwork)
        return cls.env["project.task"].create(
            {
                "name": "Second artwork",
                "project_id": cls.project.id,
                "partner_id": order.partner_id.id,
                "sale_line_id": line.id,
                **values,
            }
        )

    def assertBlocked(self, order, reason=None):
        self.assertEqual(order.state, "sale")
        self.assertEqual(order.delivery_block_id, reason or self.reason)
        self.assertFalse(order.picking_ids)

    def assertReleased(self, order, quantity=5):
        self.assertFalse(order.delivery_block_id)
        self.assertEqual(
            sum(order.picking_ids.move_ids.mapped("product_qty")), quantity
        )

    def test_release_on_task_done(self):
        order = self._create_order()
        self.assertFalse(order.delivery_block_id)
        order.with_user(self.salesperson).action_confirm()
        self.assertEqual(len(order.tasks_ids), 1)
        self.assertBlocked(order)
        order.tasks_ids.state = "03_approved"
        self.assertBlocked(order)
        order.tasks_ids.with_user(self.project_user).state = "1_done"
        self.assertReleased(order)

    def test_release_on_task_canceled(self):
        order = self._create_order()
        order.action_confirm()
        order.tasks_ids.state = "1_canceled"
        self.assertReleased(order)

    def test_release_on_task_deleted(self):
        order = self._create_order()
        order.action_confirm()
        task = self._create_task(order)
        (order.tasks_ids - task).unlink()
        self.assertBlocked(order)
        task.with_user(self.project_user).unlink()
        self.assertReleased(order)

    def test_release_on_task_archived(self):
        order = self._create_order()
        order.action_confirm()
        order.tasks_ids.action_archive()
        self.assertReleased(order)

    def test_all_tasks(self):
        """The added tasks are considered as the generated one."""
        order = self._create_order()
        order.action_confirm()
        task = self._create_task(order)
        subtask = self._create_task(order, parent_id=task.id)
        (order.tasks_ids - task - subtask).state = "1_done"
        self.assertBlocked(order)
        task.state = "1_done"
        self.assertBlocked(order)
        subtask.state = "1_done"
        self.assertReleased(order)

    def test_task_moved(self):
        order = self._create_order()
        order.action_confirm()
        task = self._create_task(order)
        (order.tasks_ids - task).state = "1_done"
        self.assertBlocked(order)
        task.project_id = self.other_project
        self.assertReleased(order)

    def test_task_moved_to_other_order(self):
        orders = self._create_order() | self._create_order()
        orders.action_confirm()
        task = self._create_task(orders[0])
        orders.tasks_ids.filtered(lambda t: t != task).state = "1_done"
        self.assertBlocked(orders[0])
        self.assertReleased(orders[1])
        task.sale_line_id = orders[1].order_line.filtered("task_id")
        self.assertReleased(orders[0])

    def test_tasks_not_considered(self):
        """Tasks of other orders or of other projects."""
        orders = self._create_order() | self._create_order()
        orders.action_confirm()
        self._create_task(orders[0], project_id=self.other_project.id)
        (orders[0].tasks_ids.filtered(lambda t: t.project_id == self.project)).write(
            {"state": "1_done"}
        )
        self.assertReleased(orders[0])
        self.assertBlocked(orders[1])

    def test_service_project_changed(self):
        """The confirmed orders still wait for their tasks."""
        order = self._create_order()
        order.action_confirm()
        self.artwork.project_id = self.other_project
        order.tasks_ids.state = "02_changes_requested"
        self.assertBlocked(order)
        order.tasks_ids.state = "1_done"
        self.assertReleased(order)

    def test_no_service(self):
        order = self._create_order(services=self.env["product.product"])
        order.action_confirm()
        self.assertReleased(order)

    def test_service_without_task(self):
        self.artwork.write({"service_tracking": "no", "project_id": False})
        order = self._create_order()
        order.action_confirm()
        self.assertReleased(order)

    def test_task_in_new_project(self):
        """Another service with a project template must not release the order."""
        template = self.env["project.project"].create(
            {
                "name": "Template",
                "allow_billable": True,
                "task_ids": [Command.create({"name": "Template task"})],
            }
        )
        other_service = self._create_service(
            name="Other service",
            service_tracking="project_only",
            project_template_id=template.id,
        )
        self.artwork.write({"service_tracking": "task_in_project", "project_id": False})
        order = self._create_order(services=other_service | self.artwork)
        order.action_confirm()
        order.invalidate_recordset(["tasks_ids"])
        self.assertEqual(len(order.tasks_ids.project_id), 2)
        self.assertBlocked(order)
        line = order.order_line.filtered(lambda line: line.product_id == self.artwork)
        line.task_id.state = "1_done"
        self.assertReleased(order)

    def test_two_reasons(self):
        second_service = self._create_service(
            name="Survey",
            service_tracking="task_global_project",
            project_id=self.other_project.id,
            default_delivery_block_reason_id=self.other_reason.id,
        )
        order = self._create_order(services=self.artwork | second_service)
        order.action_confirm()
        self.assertBlocked(order)
        order.tasks_ids.filtered(
            lambda t: t.project_id == self.project
        ).state = "1_done"
        self.assertBlocked(order, self.other_reason)
        order.tasks_ids.state = "1_done"
        self.assertReleased(order)

    def test_quantity_changed_while_blocked(self):
        order = self._create_order()
        order.action_confirm()
        line = order.order_line.filtered(lambda line: line.product_id == self.goods)
        line.product_uom_qty = 8
        self.assertBlocked(order)
        order.tasks_ids.state = "1_done"
        self.assertReleased(order, quantity=8)

    def test_manual_release(self):
        order = self._create_order()
        order.action_confirm()
        order.action_remove_delivery_block()
        self.assertReleased(order)
        order.tasks_ids.state = "1_done"
        self.assertReleased(order)

    def test_other_block_reason(self):
        """The other reasons are not released by the tasks."""
        self.partner.default_delivery_block = self.other_reason
        order = self._create_order()
        order.action_confirm()
        self.assertBlocked(order, self.other_reason)
        order.tasks_ids.state = "1_done"
        self.assertBlocked(order, self.other_reason)
        order.action_remove_delivery_block()
        self.assertReleased(order)

    def test_other_block_reason_removed_before(self):
        self.partner.default_delivery_block = self.other_reason
        order = self._create_order()
        order.action_confirm()
        order.with_user(self.salesperson).action_remove_delivery_block()
        self.assertBlocked(order)
        order.tasks_ids.state = "1_done"
        self.assertReleased(order)

    def test_payment_term_changed(self):
        order = self._create_order()
        order.action_confirm()
        order.payment_term_id = self.payment_term
        self.assertBlocked(order, self.other_reason)
        order.payment_term_id = False
        self.assertBlocked(order)
        order.tasks_ids.state = "1_done"
        self.assertReleased(order)

    def test_order_canceled(self):
        order = self._create_order()
        order.action_confirm()
        order._action_cancel()
        order.tasks_ids.state = "1_done"
        self.assertEqual(order.state, "cancel")
        self.assertFalse(order.picking_ids)
        # The task is not generated again: there is nothing to wait for
        order.action_draft()
        order.action_confirm()
        self.assertEqual(len(order.tasks_ids), 1)
        self.assertReleased(order)

    def test_release_error(self):
        """The task is closed, the order stays blocked, the salesperson is warned."""
        route = self.env["stock.route"].create(
            {"name": "Broken route", "product_selectable": True}
        )
        picking_type = self.env.ref("stock.picking_type_out")
        self.env["stock.rule"].create(
            {
                "name": "Broken rule",
                "route_id": route.id,
                "action": "pull",
                "procure_method": "make_to_order",
                "picking_type_id": picking_type.id,
                "location_src_id": self.env["stock.location"]
                .create({"name": "Not replenished", "usage": "internal"})
                .id,
                "location_dest_id": self.env.ref("stock.stock_location_customers").id,
            }
        )
        self.goods.route_ids = route
        order = self._create_order()
        order.action_confirm()
        task = order.tasks_ids
        task.with_user(self.project_user).state = "1_done"
        self.assertEqual(task.state, "1_done")
        self.assertBlocked(order)
        activity = order.activity_ids
        self.assertEqual(activity.user_id, self.salesperson)
        self.assertIn("T-shirt", activity.note)
        with self.assertRaises(UserError), self.env.cr.savepoint():
            order.action_remove_delivery_block()
        self.goods.route_ids = False
        order.action_remove_delivery_block()
        self.assertReleased(order)

    def _get_release_dates(self, **values):
        """Confirm an order on June 1st and release it on June 15th"""
        with freeze_time("2026-06-01 10:00:00"):
            order = self._create_order(**values)
            order.order_line.customer_lead = 7
            order.action_confirm()
        with freeze_time("2026-06-15 10:00:00"):
            order.tasks_ids.state = "1_done"
        self.assertReleased(order)
        move = order.picking_ids.move_ids
        return [fields.Date.to_string(date) for date in (move.date, move.date_deadline)]

    def test_dates(self):
        self.assertEqual(self._get_release_dates(), ["2026-06-22", "2026-06-08"])

    def test_dates_security_lead(self):
        self.env.company.security_lead = 2
        self.assertEqual(self._get_release_dates(), ["2026-06-20", "2026-06-08"])

    def test_dates_commitment_date(self):
        self.assertEqual(
            self._get_release_dates(commitment_date="2026-06-18 10:00:00"),
            ["2026-06-18", "2026-06-18"],
        )

    def test_dates_commitment_date_passed(self):
        self.assertEqual(
            self._get_release_dates(commitment_date="2026-06-10 10:00:00"),
            ["2026-06-15", "2026-06-10"],
        )

    def test_dates_other_block_reason(self):
        """The orders without the service are planned as usual."""
        order = self._create_order(
            services=self.env["product.product"], payment_term_id=self.payment_term.id
        )
        order.action_confirm()
        self.assertBlocked(order, self.other_reason)
        order.date_order -= timedelta(days=10)
        order.action_remove_delivery_block()
        self.assertEqual(order.picking_ids.move_ids.date, order.date_order)

    def test_product_form(self):
        with Form(self.env["product.template"]) as form:
            form.name = "Service"
            form.type = "service"
            form.service_tracking = "task_in_project"
            form.default_delivery_block_reason_id = self.reason
        self.assertEqual(form.record.default_delivery_block_reason_id, self.reason)
