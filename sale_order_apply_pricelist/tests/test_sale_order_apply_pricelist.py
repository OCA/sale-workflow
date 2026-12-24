# Copyright (C) 2026 XXP LLC
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import Form, common


class TestSaleOrderApplyPricelist(common.TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.env.user.write(
            {
                "groups_id": [
                    fields.Command.link(
                        cls.env.ref("product.group_product_pricelist").id
                    ),
                    fields.Command.link(
                        cls.env.ref("product.group_discount_per_so_line").id
                    ),
                ]
            }
        )
        cls.partner = cls.env["res.partner"].create(
            {"name": "Apply Pricelist Customer"}
        )
        cls.product = cls.env["product.product"].create(
            {
                "name": "Apply Pricelist Service",
                "detailed_type": "service",
                "list_price": 200.0,
                "sale_ok": True,
            }
        )
        cls.source_pricelist = cls.env["product.pricelist"].create(
            {
                "name": "Source pricelist",
                "discount_policy": "with_discount",
            }
        )
        cls.target_pricelist = cls.env["product.pricelist"].create(
            {
                "name": "Target pricelist",
                "discount_policy": "without_discount",
                "item_ids": [
                    fields.Command.create(
                        {
                            "applied_on": "3_global",
                            "compute_price": "percentage",
                            "percent_price": 10.0,
                        }
                    )
                ],
            }
        )
        cls.wizard_model = cls.env["sale.order.apply.pricelist.wizard"]

    def _create_order(self, name, pricelist=None, company=None):
        """Create a draft quotation with one product line through the form.

        Args:
            name (str): Order name stored on the record.
            pricelist (product.pricelist): Pricelist for the order.
            company (res.company): Company for the order.

        Returns:
            sale.order: The created quotation.
        """
        pricelist = pricelist or self.source_pricelist
        company = company or self.env.company
        order_model = self.env["sale.order"]
        if company != self.env.company:
            self.env.user.write({"company_ids": [fields.Command.link(company.id)]})
            order_model = order_model.with_company(company)
        with Form(order_model) as order_form:
            order_form.partner_id = self.partner
            order_form.pricelist_id = pricelist
            with order_form.order_line.new() as line_form:
                line_form.product_id = self.product
                line_form.product_uom_qty = 1.0
            order = order_form.save()
        order.name = name
        return order

    def _create_company(self, name):
        """Create a company and allow the test user to use it.

        Args:
            name (str): Company name.

        Returns:
            res.company: The created company.
        """
        company = self.env["res.company"].create({"name": name})
        self.env.user.write({"company_ids": [fields.Command.link(company.id)]})
        return company

    def _create_percent_pricelist(self, name, company):
        """Create a company pricelist that shows a percentage discount.

        Args:
            name (str): Pricelist name.
            company (res.company): Company that owns the pricelist.

        Returns:
            product.pricelist: Pricelist with a 10 percent global rule.
        """
        return (
            self.env["product.pricelist"]
            .with_company(company)
            .create(
                {
                    "name": name,
                    "company_id": company.id,
                    "discount_policy": "without_discount",
                    "item_ids": [
                        fields.Command.create(
                            {
                                "applied_on": "3_global",
                                "compute_price": "percentage",
                                "percent_price": 10.0,
                            }
                        )
                    ],
                }
            )
        )

    def _env_for(self, *companies):
        """Return an environment that can read the given companies.

        The current company stays the first allowed company.

        Args:
            *companies (res.company): Extra companies to allow.

        Returns:
            odoo.api.Environment: Environment with ``allowed_company_ids``.
        """
        company_ids = [self.env.company.id]
        for company in companies:
            if company.id not in company_ids:
                company_ids.append(company.id)
        return self.env(context=dict(self.env.context, allowed_company_ids=company_ids))

    def _wizard_form(self, orders):
        """Open the wizard form for the selected orders.

        The current company stays current. Every company of the selected
        orders is allowed, so the wizard can read those quotations.

        Args:
            orders (sale.order): Records passed as ``active_ids``.

        Returns:
            odoo.tests.common.Form: The wizard form.
        """
        return Form(
            self._env_for(*orders.company_id)[
                "sale.order.apply.pricelist.wizard"
            ].with_context(
                active_model="sale.order",
                active_ids=orders.ids,
            )
        )

    def _create_wizard(self, orders, pricelist):
        """Save the wizard the way the user confirms the dialog.

        Args:
            orders (sale.order): Records passed as ``active_ids``.
            pricelist (product.pricelist): Value selected on the form.

        Returns:
            sale.order.apply.pricelist.wizard: The saved wizard.
        """
        with self._wizard_form(orders) as wizard_form:
            wizard_form.pricelist_id = pricelist
            wizard = wizard_form.save()
        return wizard

    def _target_line_prices(self):
        """Return the line price and discount prepared for the target pricelist.

        The target pricelist shows the discount. The unit price stays the
        product list price. The discount is the pricelist percentage.

        Returns:
            tuple: ``(price_unit, discount)``.
        """
        return (
            self.product.list_price,
            self.target_pricelist.item_ids.percent_price,
        )

    def _assert_chatter(self, order):
        """Assert the Update Prices message is on the order.

        Args:
            order (sale.order): Quotation updated by the wizard.
        """
        bodies = " ".join(order.message_ids.mapped("body"))
        self.assertIn(
            "Product prices have been recomputed according to pricelist",
            bodies,
            "The order chatter must record the price recompute.",
        )

    def test_apply_on_draft_recomputes_prices(self):
        """Apply a pricelist on a draft quotation and recompute the prices."""
        order = self._create_order("Q-DRAFT")
        partner_pricelist = self.partner.property_product_pricelist
        wizard = self._create_wizard(order, self.target_pricelist)
        action = wizard.action_confirm()
        line = order.order_line.filtered(lambda item: not item.display_type)[:1]
        self.assertEqual(
            order.pricelist_id,
            self.target_pricelist,
            "Confirm must write the selected pricelist.",
        )
        self.assertEqual(
            order.state,
            "draft",
            "Confirm must keep a draft quotation in draft.",
        )
        self.assertEqual(
            (line.price_unit, line.discount),
            self._target_line_prices(),
            "The line must keep the list price and take the target discount.",
        )
        self.assertEqual(
            self.partner.property_product_pricelist,
            partner_pricelist,
            "Confirm must not write the partner pricelist.",
        )
        self._assert_chatter(order)
        self.assertEqual(
            action["type"],
            "ir.actions.act_window_close",
            "Confirm must close the wizard.",
        )

    def test_apply_on_sent(self):
        """Apply a pricelist on a sent quotation and recompute the prices."""
        order = self._create_order("Q-SENT")
        order.action_quotation_sent()
        self._create_wizard(order, self.target_pricelist).action_confirm()
        line = order.order_line.filtered(lambda item: not item.display_type)[:1]
        self.assertEqual(
            order.state,
            "sent",
            "Confirm must keep a sent quotation in sent.",
        )
        self.assertEqual(
            order.pricelist_id,
            self.target_pricelist,
            "Confirm must write the selected pricelist on a sent quotation.",
        )
        self.assertEqual(
            (line.price_unit, line.discount),
            self._target_line_prices(),
            "The sent line must keep the list price and take the target discount.",
        )
        self._assert_chatter(order)

    def test_apply_on_draft_and_sent(self):
        """Apply one pricelist to a draft quotation and a sent quotation."""
        draft = self._create_order("Q-MIX-DRAFT")
        sent = self._create_order("Q-MIX-SENT")
        sent.action_quotation_sent()
        self._create_wizard(draft | sent, self.target_pricelist).action_confirm()
        for order in draft | sent:
            line = order.order_line.filtered(lambda item: not item.display_type)[:1]
            self.assertEqual(
                order.pricelist_id,
                self.target_pricelist,
                "Confirm must write the pricelist on every selected quotation.",
            )
            self.assertEqual(
                (line.price_unit, line.discount),
                self._target_line_prices(),
                "Each quotation must keep the list price and take the target discount.",
            )

    def test_blocked_states_raise_and_quotation_is_updated(self):
        """Reject records that are not quotations, then update the quotation."""
        quotation = self._create_order("Q-KEEP")
        sale_order = self._create_order("SO-SALE")
        done_order = self._create_order("SO-DONE")
        cancel_order = self._create_order("SO-CANCEL")
        sale_order.action_confirm()
        done_order.action_confirm()
        done_order.action_done()
        cancel_order._action_cancel()
        blocked = sale_order | done_order | cancel_order
        blocked_before = {
            order.id: (
                order.pricelist_id,
                order.order_line.filtered(
                    lambda line: not line.display_type
                ).price_unit,
            )
            for order in blocked
        }
        with self.assertRaises(UserError) as error:
            self._wizard_form(quotation | blocked)
        message = str(error.exception)
        self.assertIn("SO-SALE", message, "The error must list the sales order.")
        self.assertIn("SO-DONE", message, "The error must list the locked order.")
        self.assertIn(
            "SO-CANCEL",
            message,
            "The error must list the cancelled order.",
        )
        self.assertNotIn(
            "Q-KEEP",
            message,
            "The error must not list a quotation.",
        )
        self._create_wizard(quotation, self.target_pricelist).action_confirm()
        line = quotation.order_line.filtered(lambda item: not item.display_type)[:1]
        self.assertEqual(
            quotation.pricelist_id,
            self.target_pricelist,
            "The quotation must receive the selected pricelist.",
        )
        self.assertEqual(
            (line.price_unit, line.discount),
            self._target_line_prices(),
            "The quotation line must keep the list price and take the target discount.",
        )
        for order in blocked:
            product_line = order.order_line.filtered(lambda line: not line.display_type)
            self.assertEqual(
                (order.pricelist_id, product_line.price_unit),
                blocked_before[order.id],
                "A record that is not a quotation must keep its pricelist and price.",
            )

    def test_confirm_rechecks_state(self):
        """Reject Confirm when a quotation was confirmed while the form was open."""
        order = self._create_order("Q-RACE")
        wizard = self._create_wizard(order, self.target_pricelist)
        order.action_confirm()
        before = (order.pricelist_id, order.order_line.price_unit)
        with self.assertRaises(UserError) as error:
            wizard.action_confirm()
        self.assertIn(
            "Q-RACE",
            str(error.exception),
            "Confirm must list the record that is no longer a quotation.",
        )
        self.assertEqual(
            (order.pricelist_id, order.order_line.price_unit),
            before,
            "A failed confirm must not change the order.",
        )

    def test_display_lines_are_kept(self):
        """Keep section and note lines, and recompute the product line."""
        order = self._create_order("Q-DISPLAY")
        with Form(order) as order_form:
            with order_form.order_line.new() as line_form:
                line_form.display_type = "line_section"
                line_form.name = "Section A"
            with order_form.order_line.new() as line_form:
                line_form.display_type = "line_note"
                line_form.name = "Note A"
        self._create_wizard(order, self.target_pricelist).action_confirm()
        section = order.order_line.filtered(
            lambda line: line.display_type == "line_section"
        )
        note = order.order_line.filtered(lambda line: line.display_type == "line_note")
        product_line = order.order_line.filtered(lambda line: not line.display_type)
        self.assertEqual(section.name, "Section A", "A section line must stay.")
        self.assertEqual(
            section.display_type,
            "line_section",
            "A section line must stay a section.",
        )
        self.assertEqual(note.name, "Note A", "A note line must stay.")
        self.assertEqual(
            note.display_type,
            "line_note",
            "A note line must stay a note.",
        )
        self.assertEqual(
            (product_line.price_unit, product_line.discount),
            self._target_line_prices(),
            "The product line must keep the list price and take the target discount.",
        )

    def test_empty_selection_raises(self):
        """Reject the wizard when the list selection is empty."""
        with self.assertRaises(UserError) as error:
            Form(
                self.wizard_model.with_context(
                    active_model="sale.order",
                    active_ids=[],
                )
            )
        self.assertEqual(
            str(error.exception),
            "Select quotations to apply a pricelist.",
            "An empty selection must ask to select quotations.",
        )

    def test_wrong_model_raises(self):
        """Reject the wizard when the active model is not a sale order."""
        with self.assertRaises(UserError) as error:
            Form(
                self.wizard_model.with_context(
                    active_model="res.partner",
                    active_ids=self.partner.ids,
                )
            )
        self.assertEqual(
            str(error.exception),
            "Select quotations to apply a pricelist.",
            "A selection that is not a sale order must ask to select quotations.",
        )

    def test_different_companies_raise_on_open(self):
        """Reject the wizard when the quotations do not share one company."""
        other = self._create_company("Other Company")
        current = self._create_order("Q-CO-CUR")
        foreign = self._create_order("Q-CO-OTH", company=other)
        orders = self._env_for(other)["sale.order"].browse([current.id, foreign.id])
        before = {
            order.id: (
                order.pricelist_id,
                order.order_line.filtered(
                    lambda line: not line.display_type
                ).price_unit,
            )
            for order in orders
        }
        with self.assertRaises(UserError) as error:
            self._wizard_form(orders)
        message = str(error.exception)
        self.assertIn(
            "do not share one company",
            message,
            "The error must say that the quotations do not share one company.",
        )
        self.assertIn(
            "Q-CO-CUR",
            message,
            "The error must list the current company quotation.",
        )
        self.assertIn(
            "Q-CO-OTH",
            message,
            "The error must list the other company quotation.",
        )
        for order in orders:
            product_line = order.order_line.filtered(lambda line: not line.display_type)
            self.assertEqual(
                (order.pricelist_id, product_line.price_unit),
                before[order.id],
                "A rejected selection must not change the quotations.",
            )

    def test_pricelist_of_another_company_raises_on_confirm(self):
        """Reject Confirm when the pricelist belongs to another company."""
        other = self._create_company("Pricelist Company")
        order = self._create_order("Q-PL-CO")
        foreign_pricelist = self._create_percent_pricelist("Foreign pricelist", other)
        wizard = self._create_wizard(order, self.target_pricelist)
        wizard = wizard.with_context(
            allowed_company_ids=[self.env.company.id, other.id]
        )
        wizard.pricelist_id = foreign_pricelist
        product_line = order.order_line.filtered(lambda line: not line.display_type)
        before = (order.pricelist_id, product_line.price_unit)
        with self.assertRaises(UserError) as error:
            wizard.action_confirm()
        message = str(error.exception)
        self.assertIn(
            foreign_pricelist.display_name,
            message,
            "The error must name the pricelist.",
        )
        self.assertIn(
            other.display_name,
            message,
            "The error must name the pricelist company.",
        )
        self.assertEqual(
            (order.pricelist_id, product_line.price_unit),
            before,
            "A rejected pricelist must not change the quotation.",
        )

    def test_apply_on_quotations_of_another_company(self):
        """Apply one company pricelist to quotations of that company."""
        current_company = self.env.company
        other = self._create_company("Quotation Company")
        first = self._create_order("Q-OTH-1", company=other)
        second = self._create_order("Q-OTH-2", company=other)
        orders = self._env_for(other)["sale.order"].browse(first.ids + second.ids)
        pricelist = self._create_percent_pricelist("Company pricelist", other)
        partner_pricelist = self.partner.with_company(other).property_product_pricelist
        wizard = self._create_wizard(orders, pricelist)
        self.assertEqual(
            wizard.company_id,
            other,
            "The wizard must use the company of the selected quotations.",
        )
        wizard.action_confirm()
        self.assertEqual(
            self.env.company,
            current_company,
            "Confirm must keep the current company.",
        )
        for order in orders:
            line = order.order_line.filtered(lambda item: not item.display_type)[:1]
            self.assertEqual(
                order.company_id,
                other,
                "The quotation must belong to the selected company.",
            )
            self.assertEqual(
                order.state,
                "draft",
                "Confirm must keep a draft quotation in draft.",
            )
            self.assertEqual(
                order.pricelist_id,
                pricelist,
                "Confirm must write the selected pricelist.",
            )
            self.assertEqual(
                (line.price_unit, line.discount),
                (self.product.list_price, pricelist.item_ids.percent_price),
                "The line must keep the list price and take the target discount.",
            )
            self._assert_chatter(order)
        self.assertEqual(
            self.partner.with_company(other).property_product_pricelist,
            partner_pricelist,
            "Confirm must not write the partner pricelist.",
        )
