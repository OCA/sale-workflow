# Copyright 2023 Akretion
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from psycopg2 import IntegrityError

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, TransactionCase, new_test_user
from odoo.tools import mute_logger


class TestSaleLineProductRule(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))

        cls.partner = cls.env.ref("base.res_partner_1")
        cls.template_11 = cls.env.ref("product.product_product_11_product_template")
        cls.product_11 = cls.env.ref("product.product_product_11")
        cls.product_11b = cls.env.ref("product.product_product_11b")
        cls.template_10 = cls.env.ref("product.product_product_10_product_template")
        cls.product_10 = cls.template_10.product_variant_id
        cls.warehouse0 = cls.env.ref("stock.warehouse0")
        cls.warehouse1 = cls.env["stock.warehouse"].create(
            {
                "name": "Warehouse 1",
                "code": "WHONE",
                "partner_id": cls.env.ref("base.res_partner_2").id,
                "company_id": cls.warehouse0.company_id.id,
            }
        )
        cls.warehouse2 = cls.env["stock.warehouse"].create(
            {
                "name": "Warehouse 2",
                "code": "WHTWO",
                "company_id": cls.warehouse0.company_id.id,
            }
        )
        cls.product_without_rule = cls.env["product.product"].create(
            {"name": "Product without rule", "type": "consu"}
        )
        cls.product_rule0 = cls.env["sale.line.product.rule"].create(
            {
                "product_tmpl_id": cls.template_11.id,
                "warehouse_id": cls.warehouse0.id,
            }
        )
        cls.product_rule1 = cls.env["sale.line.product.rule"].create(
            {
                "product_tmpl_id": cls.template_11.id,
                "warehouse_id": cls.warehouse1.id,
                "product_id": cls.product_11.id,
            }
        )
        cls.product_rule2 = cls.env["sale.line.product.rule"].create(
            {"product_tmpl_id": cls.template_10.id, "warehouse_id": cls.warehouse0.id}
        )

    def _create_sale_order(self, partner, products):
        order_form = Form(self.env["sale.order"])
        order_form.partner_id = partner
        for product in products:
            with order_form.order_line.new() as line_form:
                line_form.product_id = product
        return order_form.save()

    def test_rule_applied_on(self):
        self.assertEqual(self.product_rule0.applied_on, "2_template")
        self.assertEqual(self.product_rule1.applied_on, "0_product")
        self.product_rule0.write(
            {
                "attribute_value_ids": [
                    (6, 0, self.product_11b.product_template_attribute_value_ids.ids)
                ]
            }
        )
        self.assertEqual(self.product_rule0.applied_on, "1_attribute")

    def test_sale_line_warehouse_from_product_template_product_rule(self):
        sale = self._create_sale_order(self.partner, self.product_11 + self.product_10)
        sale.action_confirm()
        self.assertEqual(self.product_10.variant_warehouse_id, self.warehouse0)
        self.assertEqual(self.product_11.variant_warehouse_id, self.warehouse1)
        self.assertEqual(len(sale.picking_ids), 2)
        order_line_product_11 = sale.order_line.filtered(
            lambda line: line.product_id == self.product_11
        )
        order_line_product_10 = sale.order_line.filtered(
            lambda line: line.product_id == self.product_10
        )
        self.assertEqual(order_line_product_11.move_ids.warehouse_id, self.warehouse1)
        self.assertEqual(order_line_product_10.move_ids.warehouse_id, self.warehouse0)
        self.assertTrue(sale.multiple_source_warehouses_message)
        self.assertFalse(sale.warehouse_rule_need_change)

    def test_sale_line_warehouse_from_product_rule(self):
        self.product_rule0.write({"product_id": self.product_11b.id})
        sale = self._create_sale_order(self.partner, self.product_11 + self.product_11b)
        sale.action_confirm()
        order_line_product_11 = sale.order_line.filtered(
            lambda line: line.product_id == self.product_11
        )
        order_line_product_11b = sale.order_line.filtered(
            lambda line: line.product_id == self.product_11b
        )
        self.assertEqual(order_line_product_11.move_ids.warehouse_id, self.warehouse1)
        self.assertEqual(order_line_product_11b.move_ids.warehouse_id, self.warehouse0)
        self.assertTrue(sale.multiple_source_warehouses_message)
        self.assertFalse(sale.warehouse_rule_need_change)

    def test_sale_line_warehouse_from_attribute_values_rule(self):
        ptav_product_11 = self.product_11.product_template_attribute_value_ids
        ptav_product_11b = self.product_11b.product_template_attribute_value_ids
        self.product_rule0.write(
            {
                "attribute_value_ids": [
                    (6, 0, ptav_product_11.product_attribute_value_id.ids)
                ]
            }
        )
        self.product_rule1.write(
            {
                "attribute_value_ids": [
                    (6, 0, ptav_product_11b.product_attribute_value_id.ids)
                ],
                "product_id": False,
            }
        )
        sale = self._create_sale_order(self.partner, self.product_11 + self.product_11b)
        sale.action_confirm()
        order_line_product_11 = sale.order_line.filtered(
            lambda line: line.product_id == self.product_11
        )
        order_line_product_11b = sale.order_line.filtered(
            lambda line: line.product_id == self.product_11b
        )
        self.assertEqual(order_line_product_11.move_ids.warehouse_id, self.warehouse0)
        self.assertEqual(order_line_product_11b.move_ids.warehouse_id, self.warehouse1)
        self.assertTrue(sale.multiple_source_warehouses_message)
        self.assertFalse(sale.warehouse_rule_need_change)

    def test_warehouse_rule_need_change(self):
        sale = self._create_sale_order(self.partner, self.product_11b + self.product_10)
        self.assertFalse(sale.warehouse_rule_need_change)
        sale.warehouse_id = self.warehouse1
        self.assertTrue(sale.warehouse_rule_need_change)
        sale.action_confirm()
        self.assertFalse(sale.warehouse_rule_need_change)
        self.assertEqual(self.product_11b.variant_warehouse_id, sale.warehouse_id)

    def test_warehouse_rule_need_change_with_some_no_rule_lines(self):
        product_new = self.env.ref("product.product_product_12")
        sale = self._create_sale_order(self.partner, product_new + self.product_11)
        self.assertTrue(sale.multiple_source_warehouses_message)
        self.assertFalse(sale.warehouse_rule_need_change)

    def test_check_product_rule_uniqueness_variant(self):
        with self.assertRaisesRegex(
            ValidationError, "A rule with the same product already exists."
        ):
            self.env["sale.line.product.rule"].create(
                {
                    "product_tmpl_id": self.template_11.id,
                    "warehouse_id": self.warehouse0.id,
                    "product_id": self.product_11.id,
                }
            )

    def test_check_product_rule_uniqueness_attribute(self):
        values = self.product_11.product_template_attribute_value_ids
        vals = {
            "product_tmpl_id": self.template_11.id,
            "warehouse_id": self.warehouse1.id,
            "attribute_value_ids": [
                (6, 0, values.product_attribute_value_id.ids),
            ],
        }
        self.env["sale.line.product.rule"].create(vals)
        with self.assertRaisesRegex(
            ValidationError, "A rule with the same attributes already exists."
        ):
            self.env["sale.line.product.rule"].create(
                {**vals, "warehouse_id": self.warehouse0.id}
            )

    def test_check_product_rule_uniqueness_template(self):
        with self.assertRaisesRegex(
            ValidationError, "Warehouse rules must be unique by template."
        ):
            self.env["sale.line.product.rule"].create(
                {
                    "product_tmpl_id": self.template_10.id,
                    "warehouse_id": self.warehouse1.id,
                }
            )

    def _set_line_warehouse(self, sale, warehouse):
        with Form(sale) as order_form:
            with order_form.order_line.edit(0) as line_form:
                line_form.warehouse_id = warehouse

    def _set_order_warehouse(self, sale, warehouse):
        with Form(sale) as order_form:
            order_form.warehouse_id = warehouse

    def test_line_keeps_rule_warehouse_on_order_warehouse_change(self):
        sale = self._create_sale_order(self.partner, self.product_11)
        self.assertEqual(sale.order_line.warehouse_id, self.warehouse1)
        self.assertTrue(sale.order_line.is_warehouse_id_following_order)
        self._set_order_warehouse(sale, self.warehouse2)
        self.assertEqual(sale.order_line.warehouse_id, self.warehouse1)

    def test_manual_line_warehouse_wins_over_rule(self):
        sale = self._create_sale_order(self.partner, self.product_11)
        self._set_line_warehouse(sale, self.warehouse2)
        self._set_order_warehouse(sale, self.warehouse1)
        self.assertEqual(sale.order_line.warehouse_id, self.warehouse2)

    def test_line_set_to_order_warehouse_wins_over_rule(self):
        sale = self._create_sale_order(self.partner, self.product_11)
        self._set_line_warehouse(sale, sale.warehouse_id)
        self.assertFalse(sale.order_line.is_warehouse_id_following_order)
        self._set_order_warehouse(sale, self.warehouse2)
        self.assertEqual(sale.order_line.warehouse_id, self.warehouse0)

    def test_line_leaves_rule_warehouse_on_product_change(self):
        sale = self._create_sale_order(self.partner, self.product_11)
        with Form(sale) as order_form:
            with order_form.order_line.edit(0) as line_form:
                line_form.product_id = self.product_without_rule
        self.assertEqual(sale.order_line.warehouse_id, sale.warehouse_id)

    def test_line_cleared_warehouse_follows_rule(self):
        sale = self._create_sale_order(self.partner, self.product_11)
        self._set_line_warehouse(sale, self.warehouse2)
        sale.order_line.warehouse_id = False
        self.assertTrue(sale.order_line.is_warehouse_id_following_order)
        self._set_order_warehouse(sale, self.warehouse2)
        self.assertEqual(sale.order_line.warehouse_id, self.warehouse1)

    def _create_other_company_rule(self):
        company = self.env["res.company"].create({"name": "Other company"})
        warehouse = self.env["stock.warehouse"].search(
            [("company_id", "=", company.id)], limit=1
        )
        return self.env["sale.line.product.rule"].create(
            {
                "product_tmpl_id": self.product_without_rule.product_tmpl_id.id,
                "warehouse_id": warehouse.id,
                "company_id": company.id,
            }
        )

    def test_rule_of_order_company_applied_from_another_company(self):
        rule = self._create_other_company_rule()
        warehouse = self.env["stock.warehouse"].create(
            {
                "name": "Rule warehouse",
                "code": "RULEW",
                "company_id": rule.company_id.id,
            }
        )
        rule.warehouse_id = warehouse
        self.assertNotEqual(self.env.company, rule.company_id)
        sale = self.env["sale.order"].create(
            {
                "partner_id": self.partner.id,
                "company_id": rule.company_id.id,
                "order_line": [
                    (0, 0, {"product_id": self.product_without_rule.id}),
                ],
            }
        )
        self.assertNotEqual(sale.warehouse_id, warehouse)
        self.assertEqual(sale.order_line.warehouse_id, warehouse)

    def _create_user(self, login, group):
        return new_test_user(
            self.env,
            login=login,
            groups=group,
            company_id=self.env.company.id,
            company_ids=[(6, 0, self.env.company.ids)],
        )

    def test_manager_accesses_only_rules_of_own_companies(self):
        other_rule = self._create_other_company_rule()
        manager = self._create_user("rule_manager", "sales_team.group_sale_manager")
        found = self.env["sale.line.product.rule"].with_user(manager).search([])
        self.assertIn(self.product_rule0, found)
        self.assertNotIn(other_rule, found)
        self.product_rule0.with_user(manager).warehouse_id = self.warehouse2
        self.env.flush_all()
        self.env.invalidate_all()
        with self.assertRaises(AccessError):
            other_rule.with_user(manager).read(["warehouse_id"])
        with self.assertRaises(AccessError):
            other_rule.with_user(manager).write({"warehouse_id": self.warehouse0.id})
        with self.assertRaises(AccessError):
            other_rule.with_user(manager).unlink()

    def test_salesman_only_reads_rules(self):
        salesman = self._create_user("rule_salesman", "sales_team.group_sale_salesman")
        self.env.flush_all()
        self.env.invalidate_all()
        rule = self.product_rule0.with_user(salesman)
        self.assertEqual(rule.warehouse_id, self.warehouse0)
        with self.assertRaises(AccessError):
            rule.write({"warehouse_id": self.warehouse2.id})
        with self.assertRaises(AccessError):
            rule.unlink()
        with self.assertRaises(AccessError):
            rule.create(
                {
                    "product_tmpl_id": self.product_without_rule.product_tmpl_id.id,
                    "warehouse_id": self.warehouse0.id,
                }
            )

    def test_rule_warehouse_of_another_company_refused(self):
        other_warehouse = self._create_other_company_rule().warehouse_id
        with self.assertRaises(UserError):
            self.product_rule0.warehouse_id = other_warehouse

    def test_rule_company_required(self):
        with mute_logger("odoo.sql_db"), self.assertRaises(IntegrityError):
            self.env["sale.line.product.rule"].create(
                {
                    "product_tmpl_id": self.product_without_rule.product_tmpl_id.id,
                    "warehouse_id": self.warehouse0.id,
                    "company_id": False,
                }
            )

    def test_manager_adds_rule_from_product_form(self):
        manager = self._create_user("rule_form", "sales_team.group_sale_manager")
        self.assertFalse(manager.has_group("base.group_multi_company"))
        template = self.product_without_rule.product_tmpl_id.with_user(manager)
        with Form(template) as template_form:
            with template_form.warehouse_rule_ids.new() as rule_form:
                rule_form.warehouse_id = self.warehouse1
        self.assertEqual(template.warehouse_rule_ids.company_id, self.env.company)
        self.assertEqual(
            self.product_without_rule.variant_warehouse_id, self.warehouse1
        )
