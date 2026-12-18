# Copyright 2021 Tecnativa - Sergio Teruel
# Copyright 2025 Tecnativa - Víctor Martínez
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from datetime import date, datetime, time, timedelta

from freezegun import freeze_time

from odoo import Command
from odoo.exceptions import UserError, ValidationError
from odoo.tests import Form, new_test_user, tagged
from odoo.tools import mute_logger

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged("-at_install", "post_install")
@freeze_time("2022-02-04 09:00:00")
class TestSalePlannerCalendar(AccountTestInvoicingCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.CalendarEvent = cls.env["calendar.event"]
        cls.Partner = cls.env["res.partner"]
        cls.SaleOrder = cls.env["sale.order"]
        cls.env.user.groups_id += cls.env.ref("account.group_account_user")
        cls.event_type_commercial_visit = cls.env.ref(
            "sale_planner_calendar.event_type_commercial_visit"
        )
        cls.event_type_delivery = cls.env.ref(
            "sale_planner_calendar.event_type_delivery"
        )
        cls.pricelist = cls.env["product.pricelist"].create(
            {"name": "Test pricelist", "currency_id": cls.env.company.currency_id.id}
        )
        # Create some products
        cls._create_products()
        # Create some commercial users
        cls._create_commercial_users()
        # Create some partners
        cls._create_partners()
        # Create some calendar planner events
        cls.create_calendar_planner_event()

    @classmethod
    def _create_commercial_users(cls):
        # Create commercial_user_1 and commercial_user_2 with Own Documents
        cls.commercial_user_1 = new_test_user(
            cls.env,
            login="commercial_user_1",
            groups="sales_team.group_sale_salesman",
        )
        cls.commercial_user_2 = new_test_user(
            cls.env,
            login="commercial_user_2",
            groups="sales_team.group_sale_salesman",
        )
        cls.commercial_users = cls.commercial_user_1 + cls.commercial_user_2

    @classmethod
    def _create_partners(cls):
        cls.partners = cls.Partner.browse()
        cls.partner_1 = cls.Partner.create(
            {
                "name": "Partner 1",
                "user_id": cls.commercial_user_1.id,
                "property_product_pricelist": cls.pricelist.id,
            }
        )
        cls.partner_2 = cls.Partner.create(
            {
                "name": "Partner 2",
                "user_id": cls.commercial_user_1.id,
                "property_product_pricelist": cls.pricelist.id,
            }
        )
        cls.commercial_partner_3 = cls.Partner.create(
            {
                "name": "Company partner 3",
                "user_id": cls.commercial_user_2.id,
                "property_product_pricelist": cls.pricelist.id,
            }
        )
        cls.partner_3 = cls.Partner.create(
            {
                "name": "Partner 3",
                "user_id": cls.commercial_user_2.id,
                "property_product_pricelist": cls.pricelist.id,
                "parent_id": cls.commercial_partner_3.id,
            }
        )
        cls.partners = cls.partner_1 + cls.partner_2 + cls.partner_3

    @classmethod
    def _create_products(cls):
        cls.product = cls._create_product(
            name="Product test 1", lst_price=100.00, standard_price=800.0
        )

    @classmethod
    def create_calendar_planner_event(cls):
        # Create one planned recurrent event for every partner.
        cls.planned_events = cls.CalendarEvent.browse()
        for i, partner in enumerate(cls.partners):
            action = partner.action_calendar_planner()
            context = dict(action["context"], default_wed=True, default_fri=True)
            # We use Form for auto-computing the recurrence model, that is triggered
            # directly from the initialization of it
            event_form = Form(cls.CalendarEvent.with_context(**context))
            cls.planned_events |= event_form.save()
            if i == 0:
                # Create a delivery event for partner 1. We can delivery goods
                # all mondays at 09:00
                context = dict(
                    action["context"],
                    default_name="Delivery",
                    default_start="2022-02-07 09:00:00",
                    default_stop="2022-02-07 10:00:00",
                    default_mon=True,
                    default_categ_ids=[Command.link(cls.event_type_delivery.id)],
                )
                event_form = Form(cls.CalendarEvent.with_context(**context))
                cls.planned_events |= event_form.save()

    def _get_event(self, partner, event_type=None):
        return self.planned_events.filtered(
            lambda e: (
                e.target_partner_id == partner
                and (event_type or self.event_type_commercial_visit) in e.categ_ids
            )
        )

    def _create_order_from_event(self, event):
        """Order created from the button of the event, with a line of 100."""
        event.action_open_sale_order()
        event.sale_ids.order_line = [
            Command.create(
                {
                    "product_id": self.product.id,
                    "product_uom_qty": 1,
                    "tax_id": [Command.clear()],
                }
            )
        ]
        return event.sale_ids

    def _get_visits(self, partner):
        return self.CalendarEvent.search(
            [
                ("target_partner_id", "=", partner.id),
                ("categ_ids", "in", self.event_type_commercial_visit.ids),
            ]
        )

    def _reassign(
        self,
        partner,
        new_start,
        new_end=False,
        user=None,
        categs=None,
        weekdays=(),
        **options,
    ):
        wiz_form = Form(self.env["sale.planner.calendar.reassign.wiz"])
        wiz_form.user_id = user or self.commercial_user_1
        wiz_form.partner_id = partner
        wiz_form.event_type_id = self.event_type_commercial_visit
        wiz_form.new_start = new_start
        wiz_form.new_end = new_end
        wiz_form.new_user_id = self.commercial_user_2
        for field_name, value in options.items():
            setattr(wiz_form, field_name, value)
        for categ in categs or []:
            wiz_form.new_event_categ_ids.add(categ)
        wizard = wiz_form.save()
        # The weekday buttons are a web client widget, out of the form view
        wizard.write(dict.fromkeys(weekdays, True))
        wizard.action_get_lines()
        # Each line shows the visit its recurrence is split at
        for line in wizard.line_ids:
            visits = line.calendar_event_id.recurrence_id.calendar_event_ids
            self.assertEqual(
                line.calendar_event_id,
                visits.filtered(lambda v: v.start.date() >= new_start).sorted("start")[
                    :1
                ],
            )
        wizard.select_all_lines()
        wizard.action_assign_new_values()
        wizard.apply()

    def test_partner_salesperson_with_planned_events(self):
        """The salesperson of a customer with running planner recurrences is
        changed from the reassign wizard, a finished recurrence does not count.
        """
        with self.assertRaises(ValidationError):
            self.partner_2.user_id = self.commercial_user_2
        recurrence = self._get_event(self.partner_2).recurrence_id
        next_visit = self.CalendarEvent.browse(
            self.CalendarEvent._get_sale_planner_next_event_ids(recurrence.ids)
        )
        # The route ends on its next visit
        with Form(next_visit) as visit_form:
            visit_form.end_type = "end_date"
            visit_form.until = next_visit.start.date()
        with freeze_time(next_visit.start + timedelta(days=1)):
            self.partner_2.user_id = self.commercial_user_2
        self.assertEqual(self.partner_2.user_id, self.commercial_user_2)

    def test_planner_calendar_wizard(self):
        wizard = self.env["sale.planner.calendar.wizard"].create(
            {"user_id": self.commercial_user_1.id}
        )
        # Nothing until a weekday is chosen
        self.assertFalse(wizard.calendar_event_ids)
        wizard.mon = True
        # Only the Monday deliveries
        self.assertEqual(len(wizard.calendar_event_ids), 1)
        # And the visits on Wednesday too
        wizard.wed = True
        self.assertEqual(len(wizard.calendar_event_ids), 3)
        wizard.event_type_id = self.event_type_delivery
        self.assertEqual(len(wizard.calendar_event_ids), 1)
        wizard.event_type_id = self.event_type_commercial_visit
        self.assertEqual(len(wizard.calendar_event_ids), 2)

    def test_planner_next_visit(self):
        """The planner shows the next pending visit of every recurrence, and
        changing its hour from the planner wizard changes the following visits
        too, keeping the past ones (with their orders) as they were.
        """
        visits = self._get_visits(self.partner_1)
        past_visits = visits.filtered(lambda v: v.start.date() < date(2022, 2, 14))
        sale_order = self._create_order_from_event(past_visits[1])
        with freeze_time("2022-02-14 09:00:00"):
            action = self.partner_1.action_calendar_planner()
            next_visit = self.CalendarEvent.search(action["domain"]).filtered(
                lambda e: self.event_type_commercial_visit in e.categ_ids
            )
            self.assertEqual(next_visit.start.date(), date(2022, 2, 16))
            # Two hours later the visits of the salesperson from now on, from
            # the wizard of the menu
            action = self.env.ref(
                "sale_planner_calendar.sale_planner_calendar_wizard_action"
            ).run()
            wizard = self.env["sale.planner.calendar.wizard"].browse(action["res_id"])
            # The weekday buttons are a web client widget, out of the form view
            wizard.write({"wed": True, "fri": True})
            wiz_form = Form(wizard)
            wiz_form.user_id = self.commercial_user_1
            wiz_form.event_type_id = self.event_type_commercial_visit
            for index in range(len(wiz_form.calendar_event_ids)):
                with wiz_form.calendar_event_ids.edit(index) as line:
                    line.hour = line.hour + 2
            wiz_form.save()
        visits = self._get_visits(self.partner_1)
        self.assertEqual(visits & past_visits, past_visits)
        self.assertEqual(len(past_visits), 3)
        self.assertEqual({v.start.time() for v in past_visits}, {time(9)})
        self.assertEqual(past_visits[1].sale_ids, sale_order)
        next_visits = visits - past_visits
        self.assertEqual(min(next_visits.mapped("start")).date(), date(2022, 2, 16))
        self.assertEqual({v.start.time() for v in next_visits}, {time(11)})
        self.assertEqual(next_visits.recurrence_id.end_type, "forever")

    def test_planner_new_route_weekday(self):
        """A route created from the customer on another weekday than today
        (Friday) repeats on the weekday of its start, from that visit on, and
        choosing its weekdays moves the start to the first of them.
        """
        action = self.partner_3.action_calendar_planner()
        event_form = Form(self.CalendarEvent.with_context(**action["context"]))
        event_form.start = datetime(2022, 2, 7, 9, 0)
        event = event_form.save()
        recurrence = event.recurrence_id
        self.assertTrue(event.active)
        self.assertEqual(recurrence.base_event_id, event)
        self.assertEqual(
            {v.start.weekday() for v in recurrence.calendar_event_ids}, {0}
        )
        # Its form shows the weekday of the route only
        self.assertFalse(event.fri)
        # The weekday buttons send an onchange per click: Tuesday on, then
        # Friday (today, the start) off
        events = self.CalendarEvent.with_context(**action["context"])
        spec = dict.fromkeys(
            ["start", "target_partner_id", "recurrency", "allday", "rrule_type_ui"]
            + list(self.CalendarEvent._get_recurrent_fields()),
            {},
        )
        values = events.onchange({}, [], spec)["value"]
        for day, value in (("tue", True), ("fri", False)):
            values[day] = value
            values.update(events.onchange(values, [day], spec)["value"])
        self.assertEqual(values["start"], datetime(2022, 2, 8, 9, 0))

    def test_planner_end_date(self):
        """An end date set on the next visit applies from it on, keeping the
        past visits and their orders, with visits for the forward months only
        and the next ones from the monthly cron. Visits on Fridays at 00:30 in
        Madrid, Thursdays in UTC, stay on Fridays.
        """
        action = self.partner_3.action_calendar_planner()
        event_form = Form(self.CalendarEvent.with_context(**action["context"]))
        event_form.event_tz = "Europe/Madrid"
        event_form.start = datetime(2022, 2, 3, 23, 30)
        event = event_form.save()
        recurrence = event.recurrence_id
        self.assertEqual(recurrence.fri, True)
        self.assertEqual(recurrence.thu, False)
        sale_order = self._create_order_from_event(event)
        with freeze_time("2022-02-14 09:00:00"):
            next_visit = self.CalendarEvent.browse(
                self.CalendarEvent._get_sale_planner_next_event_ids(recurrence.ids)
            )
            self.assertEqual(next_visit.start, datetime(2022, 2, 17, 23, 30))
            # From a past visit the repetition is not changed
            with (
                self.assertRaisesRegex(UserError, "from its next visit"),
                Form(event) as event_form,
            ):
                event_form.end_type = "end_date"
                event_form.until = date(2025, 2, 28)
            with Form(next_visit) as visit_form:
                visit_form.end_type = "end_date"
                visit_form.until = date(2025, 2, 28)
        self.assertEqual(recurrence.until, date(2022, 2, 17))
        self.assertEqual(event.sale_ids, sale_order)
        self.assertTrue(event.active)
        new_recurrence = next_visit.recurrence_id
        self.assertEqual(new_recurrence.until, date(2025, 2, 28))
        self.assertEqual(new_recurrence.fri, True)
        self.assertEqual(new_recurrence.thu, False)
        visits = new_recurrence.calendar_event_ids
        self.assertEqual({v.start.weekday() for v in visits}, {3})
        # Up to the end of February 2023, the end of the month 12 months ahead
        self.assertEqual(max(visits.mapped("start")).date(), date(2023, 2, 23))
        with freeze_time("2022-03-04 09:00:00"):
            self.CalendarEvent.cron_update_dynamic_final_date()
        self.assertEqual(
            max(new_recurrence.calendar_event_ids.mapped("start")).date(),
            date(2023, 3, 30),
        )
        # An end date with every visit created, and no end date again from its
        # first visit, choosing "This and following" in the web client: the
        # visits go on after that date
        next_visit.write(
            {
                "recurrence_update": "future_events",
                "end_type": "end_date",
                "until": date(2022, 6, 30),
            }
        )
        next_visit.write({"recurrence_update": "future_events", "end_type": "forever"})
        forever_recurrence = next_visit.recurrence_id
        self.assertEqual(forever_recurrence.end_type, "forever")
        self.assertFalse(forever_recurrence.until)
        with freeze_time("2025-03-04 09:00:00"):
            self.CalendarEvent.cron_update_dynamic_final_date()
        self.assertEqual(
            max(forever_recurrence.calendar_event_ids.mapped("start")).date(),
            date(2026, 3, 26),
        )

    def test_summary(self):
        """The day of a salesperson: the systray counts the pending visits, the
        summary of today shows them from the start, the orders taken that day
        go to their visit (or to a new off planning one), the payments are
        collected from the visit and the summary counts orders, payments and
        results.
        """
        groups = (
            self.env["res.users"]
            .with_user(self.commercial_user_1)
            ._get_activity_groups()
        )
        planner_group = next(g for g in groups if g.get("is_planner"))
        self.assertEqual(planner_group["today_count"], 2)
        self.assertEqual(planner_group["overdue_count"], 0)
        Summary = self.env["sale.planner.calendar.summary"]
        action = (
            self.env.ref(
                "sale_planner_calendar.action_sale_planner_calendar_summary_today"
            )
            .with_user(self.commercial_user_1)
            .run()
        )
        summary = Summary.browse(action["res_id"])
        self.assertEqual(summary.event_total_count, 2)
        with self.assertRaises(ValidationError):
            Summary.create({"user_id": self.commercial_user_1.id})
        visited_order, off_planning_order = self.SaleOrder.with_context(
            calendar_summary_id=summary.id
        ).create(
            [
                {"partner_id": partner.id, "user_id": self.commercial_user_1.id}
                for partner in (self.partner_2, self.partner_3)
            ]
        )
        self.assertEqual(
            visited_order.sale_planner_calendar_event_id,
            self._get_event(self.partner_2),
        )
        off_planning_event = off_planning_order.sale_planner_calendar_event_id
        self.assertTrue(off_planning_event.off_planning)
        self.assertEqual(off_planning_event.calendar_summary_id, summary)
        summary.action_event_planner()
        self.assertEqual(summary.event_total_count, 3)
        self.assertEqual(summary.event_off_planning_count, 1)
        event = summary.sale_planner_calendar_event_ids.filtered(
            lambda e: e.target_partner_id == self.partner_1
        )
        # The phone of the planner contact of the customer
        self.Partner.create(
            {
                "name": "Buyer",
                "parent_id": self.partner_1.id,
                "is_sale_planner_contact": True,
                "mobile": "+34 600-112-233",
            }
        )
        self.assertEqual(event.partner_contact_name, "Buyer")
        self.assertEqual(event.sanitized_partner_mobile, "34600112233")
        order = self._create_order_from_event(event)
        self.assertEqual(event.sale_order_subtotal, 100)
        self.assertEqual(summary.sale_order_count, 3)
        self.assertEqual(summary.sale_order_subtotal, 100)
        self.assertEqual(summary.event_effective_count, 3)
        # Confirming the order of the visit marks it as done
        self.env.company.sale_planner_done_on_sale_confirm = True
        order.action_confirm()
        self.assertEqual(event.sale_planner_state, "done")
        # The salesperson collects the pending invoice during the visit
        self.init_invoice(
            "out_invoice", partner=self.partner_1, post=True, amounts=[100]
        )
        self.assertEqual(event.invoice_amount_residual, 100)
        action = event.action_open_unpaid_invoice()
        payment_form = Form(
            self.env[action["res_model"]].with_context(**action["context"])
        )
        payment_form.journal_id = self.company_data["default_journal_cash"]
        # Selected by hand, as other modules may not preselect the invoices
        with payment_form.wiz_line_ids.edit(0) as line:
            line.is_selected = True
        payment_form.save().create_sale_invoice_payment_sheet()
        self.env.invalidate_all()
        self.assertEqual(event.invoice_amount_residual, 0)
        self.assertEqual(summary.payment_count, 1)
        self.assertEqual(summary.payment_amount, 100)
        # The off planning visit is done from the start
        self.assertEqual(summary.event_done_count, 2)

    def test_open_sale_order(self):
        """A new order from an event opens in the catalog by default, or in
        the order form when the company setting asks for it, and goes to the
        commercial partner when the system parameter asks for it.
        """
        event = self._get_event(self.partner_3)
        action = event.action_open_sale_order()
        self.assertEqual(action["res_model"], "product.product")
        self.assertEqual(action["context"]["order_id"], event.sale_ids.id)
        self.assertEqual(event.sale_ids.partner_id, self.partner_3)
        event.sale_ids.unlink()
        self.env.company.sale_planner_open_order_form = True
        self.env["ir.config_parameter"].sudo().set_param(
            "sale_planner_calendar.create_so_to_commercial_partner", "True"
        )
        action = event.action_open_sale_order()
        self.assertEqual(action["res_model"], "sale.order")
        self.assertEqual(action["res_id"], event.sale_ids.id)
        self.assertEqual(event.sale_ids.partner_id, self.commercial_partner_3)
        self.assertEqual(event.sale_ids.partner_shipping_id, self.partner_3)
        # The button opens the order of the event again, no new one
        self.assertEqual(event.action_open_sale_order()["res_id"], event.sale_ids.id)
        self.assertEqual(len(event.sale_ids), 1)

    @mute_logger("odoo.models.unlink")
    def test_reassign_wizard_period(self):
        """Covering a period with another salesperson keeps every visit, the old
        salesperson takes the recurrence without end date back after the new
        end, also when it is after the last visit created.
        """
        with self.assertRaises(ValidationError):
            self._reassign(self.partner_1, date(2022, 3, 4), date(2022, 2, 16))
        # No visit on Monday and Tuesday, nor on Mondays: nothing to reassign
        self._reassign(self.partner_1, date(2022, 2, 7), date(2022, 2, 8))
        self._reassign(
            self.partner_1, date(2022, 2, 16), date(2022, 3, 4), weekdays=("mon",)
        )
        self.assertEqual(
            self._get_visits(self.partner_1).user_id, self.commercial_user_1
        )
        starts = sorted(self._get_visits(self.partner_1).mapped("start"))
        # Wednesday to Friday: the last covered visit is on Wednesday 2022-03-02,
        # in the same week as the first one back on Friday 2022-03-04.
        self._reassign(self.partner_1, date(2022, 2, 16), date(2022, 3, 4))
        visits = self._get_visits(self.partner_1)
        self.assertEqual(sorted(visits.mapped("start")), starts)
        covered = visits.filtered(
            lambda v: date(2022, 2, 16) <= v.start.date() < date(2022, 3, 4)
        )
        self.assertEqual(covered.user_id, self.commercial_user_2)
        self.assertEqual((visits - covered).user_id, self.commercial_user_1)
        self.assertEqual(len(visits.recurrence_id), 3)
        self.assertEqual(
            visits.filtered(lambda v: v.recurrence_id.end_type == "forever").user_id,
            self.commercial_user_1,
        )
        # The new salesperson is unsubscribed when the period ends
        self.assertEqual(set(covered.mapped("unsubscribe_date")), {date(2022, 3, 4)})
        self.assertFalse((visits - covered).filtered("unsubscribe_date"))
        # Another salesperson covers the second half: the covered visit of the
        # week of the return is kept too
        commercial_user_3 = new_test_user(
            self.env,
            login="commercial_user_3",
            groups="sales_team.group_sale_salesman",
        )
        self._reassign(
            self.partner_1,
            date(2022, 2, 23),
            date(2022, 3, 4),
            user=self.commercial_user_2,
            new_user_id=commercial_user_3,
        )
        visits = self._get_visits(self.partner_1)
        self.assertEqual(sorted(visits.mapped("start")), starts)
        last_covered = visits.filtered(lambda v: v.start.date() == date(2022, 3, 2))
        self.assertEqual(last_covered.user_id, commercial_user_3)
        # A new end after the last visit created for partner 2
        new_end = max(self._get_visits(self.partner_2).mapped("start")).date()
        new_end += timedelta(days=14)
        self._reassign(self.partner_2, date(2022, 2, 16), new_end)
        visits = self._get_visits(self.partner_2)
        back_visits = visits.filtered(lambda v: v.start.date() >= new_end)
        self.assertTrue(back_visits)
        self.assertEqual(back_visits.user_id, self.commercial_user_1)
        self.assertEqual(
            visits.filtered(lambda v: v.recurrence_id.end_type == "forever"),
            back_visits,
        )
        # From a visit on with no end, as phone calls: the old salesperson is
        # unsubscribed from the new start
        phone_call = self.env["calendar.event.type"].create({"name": "Phone call"})
        self._reassign(
            self.partner_3,
            date(2022, 2, 16),
            user=self.commercial_user_2,
            new_user_id=self.commercial_user_1,
            categs=phone_call,
            unsuscribe_old_salesperson=True,
        )
        self.assertEqual(
            self._get_event(self.partner_3).unsubscribe_date, date(2022, 2, 16)
        )
        calls = self.CalendarEvent.search(
            [
                ("target_partner_id", "=", self.partner_3.id),
                ("categ_ids", "in", phone_call.ids),
            ]
        )
        self.assertEqual(min(calls.mapped("start")).date(), date(2022, 2, 16))
        self.assertEqual(calls.user_id, self.commercial_user_1)
        # The cron unsubscribes the covering salespersons when their period ends
        covering_partner = self.commercial_user_2.partner_id
        self.assertIn(covering_partner, self.partner_1.message_partner_ids)
        with freeze_time("2022-03-04 09:00:00"):
            self.env["sale.planner.calendar.reassign.wiz"].cron_unsubscribe()
        self.assertNotIn(covering_partner, self.partner_1.message_partner_ids)
        self.assertFalse(self._get_visits(self.partner_1).filtered("unsubscribe_date"))

    @mute_logger("odoo.models.unlink")
    def test_reassign_wizard_whole_recurrence(self):
        """Reassigning from the first visit moves the whole recurrence, which
        keeps no end date. The new salesperson follows the customer
        documents and the old one is unsubscribed at once, as no visit of the
        old one is left. With a new end the next visits go back to the old one.
        """
        order = self.SaleOrder.create(
            {
                "partner_id": self.partner_1.id,
                "user_id": self.env.user.id,
                "order_line": [
                    Command.create(
                        {"product_id": self.product.id, "product_uom_qty": 1}
                    )
                ],
            }
        )
        order.action_confirm()
        # Delivered on the next delivery day of the customer
        self.assertEqual(
            order.commitment_date,
            self._get_event(self.partner_1, self.event_type_delivery).start,
        )
        invoice = self.init_invoice(
            "out_invoice", partner=self.partner_1, amounts=[100]
        )
        old_partner = self.commercial_user_1.partner_id
        self.partner_1.message_subscribe(partner_ids=old_partner.ids)
        order.message_subscribe(partner_ids=old_partner.ids)
        self._reassign(
            self.partner_1,
            date(2022, 2, 4),
            assign_new_salesperson_to_partner=True,
            unsuscribe_old_salesperson=True,
        )
        visits = self._get_visits(self.partner_1)
        self.assertEqual(visits.user_id, self.commercial_user_2)
        self.assertEqual(len(visits.recurrence_id), 1)
        self.assertEqual(visits.recurrence_id.end_type, "forever")
        self.assertFalse(visits.filtered("unsubscribe_date"))
        self.assertEqual(self.partner_1.user_id, self.commercial_user_2)
        new_partner = self.commercial_user_2.partner_id
        self.assertIn(new_partner, order.message_partner_ids)
        self.assertIn(new_partner, invoice.message_partner_ids)
        self.assertNotIn(old_partner, self.partner_1.message_partner_ids)
        self.assertNotIn(old_partner, order.message_partner_ids)
        # From the first visit to a new end
        starts = sorted(self._get_visits(self.partner_3).mapped("start"))
        self._reassign(
            self.partner_3,
            date(2022, 2, 4),
            date(2022, 3, 4),
            user=self.commercial_user_2,
            new_user_id=self.commercial_user_1,
        )
        visits = self._get_visits(self.partner_3)
        self.assertEqual(sorted(visits.mapped("start")), starts)
        covered = visits.filtered(lambda v: v.start.date() < date(2022, 3, 4))
        self.assertEqual(covered.user_id, self.commercial_user_1)
        self.assertEqual((visits - covered).user_id, self.commercial_user_2)
        self.assertEqual(
            visits.filtered(lambda v: v.recurrence_id.end_type == "forever").user_id,
            self.commercial_user_2,
        )

    def test_cron_update_dynamic_final_date(self):
        """The planner recurrences have visits for the forward months only, and
        the monthly cron adds the visits of the month that comes into them
        (following the cycle, if any), keeping the existing ones (with their
        sale orders, results and own hours) in the recurrence. Finished
        recurrences are left as they are.
        """
        event = self._get_event(self.partner_1)
        recurrence = event.recurrence_id
        self.assertEqual(recurrence.end_type, "forever")
        self.assertEqual(
            max(recurrence.calendar_event_ids.mapped("start")).date(),
            date(2023, 2, 24),
        )
        # The salesperson visits the customer and takes an order
        sale_order = self._create_order_from_event(event)
        event.action_done()
        event.comment = "Visited"
        event.sale_planner_rating = "5"
        # and moves only one of the next visits to another hour, and two of
        # them past midnight, as the move buttons of the planner kanban write
        # the hour of the next or previous visit plus or minus the duration
        moved_event, late_event, early_event = recurrence.calendar_event_ids.sorted(
            "start"
        )[3:6]
        moved_event.hour = moved_event.hour + 2
        late_day, early_day = late_event.start.date(), early_event.start.date()
        late_event.with_context(tz="UTC").hour = 24.5
        early_event.with_context(tz="UTC").hour = -1
        self.assertEqual(
            late_event.start,
            datetime.combine(late_day + timedelta(days=1), time(0, 30)),
        )
        self.assertEqual(
            early_event.start, datetime.combine(early_day - timedelta(days=1), time(23))
        )
        finished_event = self._get_event(self.partner_2)
        finished_event.recurrence_id.write(
            {"end_type": "end_date", "until": date(2022, 2, 20)}
        )
        previous_events = recurrence.calendar_event_ids
        finished_events = finished_event.recurrence_id.calendar_event_ids
        cycle_recurrence = self._create_cycle_event(self.partner_3, 1, 2).recurrence_id
        previous_cycle_events = cycle_recurrence.calendar_event_ids
        with freeze_time("2022-03-04 09:00:00"):
            self.CalendarEvent.cron_update_dynamic_final_date()
            extended_events = recurrence.calendar_event_ids
            # The cron runs again the same month: nothing new
            self.CalendarEvent.cron_update_dynamic_final_date()
        self.assertEqual(recurrence.calendar_event_ids, extended_events)
        self.assertFalse(recurrence.until)
        self.assertTrue(previous_events <= recurrence.calendar_event_ids)
        self.assertEqual(event.sale_ids, sale_order)
        self.assertEqual(event.sale_planner_state, "done")
        self.assertEqual(moved_event.recurrence_id, recurrence)
        new_events = recurrence.calendar_event_ids - previous_events
        # Wednesdays and Fridays from 2023-03-01 to 2023-03-31
        self.assertEqual(len(new_events), 10)
        self.assertEqual(min(new_events.mapped("start")).date(), date(2023, 3, 1))
        self.assertEqual(max(new_events.mapped("start")).date(), date(2023, 3, 31))
        self.assertEqual(set(new_events.mapped("sale_planner_state")), {"pending"})
        self.assertFalse(any(new_events.mapped("comment")))
        self.assertFalse(any(new_events.mapped("sale_planner_rating")))
        self.assertEqual(new_events.target_partner_id, self.partner_1)
        self.assertEqual(finished_event.recurrence_id.until, date(2022, 2, 20))
        self.assertEqual(
            finished_event.recurrence_id.calendar_event_ids, finished_events
        )
        # Fridays from 2023-03-01 to 2023-03-31 in the weeks of the cycle
        self.assertEqual(
            self._get_event_weeks(
                cycle_recurrence.calendar_event_ids - previous_cycle_events
            ),
            [57, 60],
        )

    def _create_cycle_event(
        self, partner, cycle_number, cycle_skip, form_values=None, **context
    ):
        """Planner recurrence from the partner with a cycle: weekly on
        Fridays unless `form_values` change the rule.
        """
        action = partner.action_calendar_planner()
        event_form = Form(
            self.CalendarEvent.with_context(**dict(action["context"], **context))
        )
        for field_name, value in (form_values or {}).items():
            setattr(event_form, field_name, value)
        event_form.advanced_cycle = True
        event_form.cycle_number = cycle_number
        event_form.cycle_skip = cycle_skip
        return event_form.save()

    def _get_event_weeks(self, events):
        """Weeks of the events from the week of the first event of the tests
        (2022-01-31).
        """
        return sorted((e.start.date() - date(2022, 1, 31)).days // 7 for e in events)

    def test_advanced_cycle(self):
        """A cycle keeps the events of some weeks and skips the next ones, so
        a customer can be visited one week and called the other two. Splitting
        the recurrence from an event (another salesperson from then on) keeps
        the cycle; changing the cycle from an event starts it in that event.
        Without invitations to attendees the planner events get none.
        """
        self.env.company.sale_planner_mail_to_attendees = False
        visit = self._create_cycle_event(self.partner_2, 1, 2)
        self.assertTrue(visit.partner_ids)
        self.assertFalse(visit.attendee_ids)
        meeting = self.CalendarEvent.create(
            {
                "name": "Meeting",
                "start": "2022-02-07 10:00:00",
                "stop": "2022-02-07 11:00:00",
                "partner_ids": [Command.set(self.partner_2.ids)],
            }
        )
        self.assertTrue(meeting.attendee_ids)
        self.assertEqual(visit.recurrence_id.cycle_anchor_date, date(2022, 1, 31))
        visit_events = visit.recurrence_id.calendar_event_ids
        visit_weeks = self._get_event_weeks(visit_events)
        self.assertEqual(visit_weeks[:4], [0, 3, 6, 9])
        self.assertTrue(all(week % 3 == 0 for week in visit_weeks))
        call = self._create_cycle_event(
            self.partner_2,
            2,
            1,
            default_start="2022-02-11 09:00:00",
            default_stop="2022-02-11 09:15:00",
        )
        call_weeks = self._get_event_weeks(call.recurrence_id.calendar_event_ids)
        self.assertEqual(call_weeks[:4], [1, 2, 4, 5])
        self.assertFalse(set(visit_weeks) & set(call_weeks))
        # Another salesperson from week 6 on, the earlier visits end before
        visit_events.sorted("start")[2].write(
            {"recurrence_update": "future_events", "user_id": self.commercial_user_2.id}
        )
        visits = (
            self._get_visits(self.partner_2).filtered(
                lambda e: e.recurrence_id.advanced_cycle
            )
            - call.recurrence_id.calendar_event_ids
        )
        self.assertEqual(len(visits.recurrence_id), 2)
        earlier, following = visits.recurrence_id.sorted(
            lambda r: r.base_event_id.start
        )
        self.assertEqual(
            (earlier.end_type, following.end_type), ("end_date", "forever")
        )
        self.assertEqual(
            set(visits.recurrence_id.mapped("cycle_anchor_date")), {date(2022, 1, 31)}
        )
        self.assertEqual(self._get_event_weeks(visits), visit_weeks)
        # From week 9 on, one visit every two weeks
        event = visits.filtered(lambda e: e.start.date() == date(2022, 4, 8))
        event.write({"recurrence_update": "future_events", "cycle_skip": 1})
        self.assertEqual(event.recurrence_id.cycle_anchor_date, date(2022, 4, 4))
        self.assertEqual(event.cycle_skip, 1)
        visits = (
            self._get_visits(self.partner_2).filtered(
                lambda e: e.recurrence_id.advanced_cycle
            )
            - call.recurrence_id.calendar_event_ids
        )
        self.assertEqual(self._get_event_weeks(visits)[:7], [0, 3, 6, 9, 11, 13, 15])
        # The cycle in the periods of the other rules, and on all day events,
        # longer than the maximum duration of a visit, which the form warns.
        # With an end date every event is checked, without one the first ones.
        # Visits are created up to five years ahead, for the yearly cycle.
        self.env.company.sale_planner_forward_months = 60
        for form_values, cycle, expected in (
            (
                {
                    "rrule_type_ui": "daily",
                    "end_type": "end_date",
                    "until": date(2022, 2, 12),
                },
                (2, 1),
                [
                    "2022-02-04",
                    "2022-02-05",
                    "2022-02-07",
                    "2022-02-08",
                    "2022-02-10",
                    "2022-02-11",
                ],
            ),
            (
                {"rrule_type_ui": "monthly", "month_by": "date", "day": 4},
                (1, 1),
                ["2022-02-04", "2022-04-04", "2022-06-04", "2022-08-04"],
            ),
            (
                {
                    "rrule_type_ui": "yearly",
                    "end_type": "end_date",
                    "until": date(2026, 2, 5),
                },
                (1, 1),
                ["2022-02-04", "2024-02-04", "2026-02-04"],
            ),
            (
                {"allday": True},
                (1, 2),
                ["2022-02-04", "2022-02-25", "2022-03-18", "2022-04-08"],
            ),
        ):
            with self.subTest(**form_values):
                if form_values.get("allday"):
                    with self.assertLogs("odoo.tests.form.onchange", "WARNING") as log:
                        event = self._create_cycle_event(
                            self.partner_1, *cycle, form_values=form_values
                        )
                    self.assertIn("Max duration exceeded", log.output[0])
                else:
                    event = self._create_cycle_event(
                        self.partner_1, *cycle, form_values=form_values
                    )
                days = sorted(
                    str(e.start_date if e.allday else e.start.date())
                    for e in event.recurrence_id.calendar_event_ids
                )
                self.assertEqual(
                    days if "until" in form_values else days[: len(expected)],
                    expected,
                )
