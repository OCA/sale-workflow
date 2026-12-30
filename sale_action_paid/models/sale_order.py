# Copyright 2025 BCIM - Jacques-Etienne Baudoux <je@bcim.be>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from odoo import models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def _action_paid_get_transaction(self):
        self.ensure_one()
        txs = self.sudo().transaction_ids.filtered(
            lambda t: t.state in ("draft", "pending")
        )
        if not txs:
            return txs
        tx = txs._get_last()
        if not tx:
            tx = txs.sorted()[:1]
        return tx

    def _action_paid_get_provider(self):
        """Return the wire transfer provider of the company of the order, if any."""
        self.ensure_one()
        # Only administrators can read payment providers
        provider = self.env["payment.provider"].sudo()
        if "custom_mode" not in provider._fields:
            # payment_custom is not installed
            return provider
        return provider.search(
            [
                ("company_id", "=", self.company_id.id),
                ("custom_mode", "=", "wire_transfer"),
            ],
            limit=1,
        )

    def _transaction_create_payment(self, transaction):
        """Create the payment from `transaction`."""
        # Same conditions as <payment.transaction>._should_create_payment() in
        # the 'account_payment' standard module, without the
        # 'operation != "validation"' check.
        if not transaction.payment_id and not any(
            child.state in ["done", "cancel"]
            for child in transaction.child_transaction_ids
        ):
            transaction.with_company(transaction.company_id)._create_payment()

    def _action_paid_create_payment(self, invoices):
        """Register payment(s) for the given invoices, without transaction."""
        invoices = invoices.filtered(
            lambda i: (
                i.move_type == "out_invoice"
                and i.state == "posted"
                and i.amount_residual > 0
            )
        )
        if not invoices or self.env.context.get("skip_sale_action_paid_payment"):
            return self.env["account.payment"]
        wizard = (
            self.env["account.payment.register"]
            .with_context(
                active_model="account.move",
                active_ids=invoices.ids,
                dont_redirect_to_payments=True,
            )
            .create({})
        )
        # Group all the invoices of a batch in a single payment; the compute
        # defaults to one payment per bill when several invoices share a batch.
        wizard.group_payment = True
        wizard.action_create_payments()
        return invoices.matched_payment_ids

    def _action_paid(self, force_invoice=False):
        self.ensure_one()
        tx = self._action_paid_get_transaction()
        if tx:
            # Since 20.0, transactions refuse direct writes without this context key
            tx = tx.with_context(payment_safe_write=True)
            tx._set_done()
            # Prevent to generate a new payment for marking the invoice as paid.
            # This will disable the send_payment_succeeded_for_order_mail,
            # auto invoice, invoice sending.
            tx.operation = "validation"
            tx._check_amount_and_confirm_order()
            tx._post_process()
            if not tx.invoice_ids and force_invoice:
                # if auto invoice is not enabled, force invoice creation
                tx._invoice_sale_orders()
            tx.invoice_ids.filtered(lambda inv: inv.state == "draft").action_post()
            tx.is_post_processed = True
            self._transaction_create_payment(tx)
            return tx.invoice_ids
        elif not self.reference:
            provider = self._action_paid_get_provider()
            if provider:
                # Not saved: only used to compute the reference
                tx = tx.new({"provider_id": provider.id})
                reference = tx._compute_sale_order_reference(self)
            else:
                reference = self.name
            self.reference = reference
        if self.state in ("draft", "sent"):
            self.with_context(send_email=True).action_confirm()
        invoice = self.env["account.move"]
        if force_invoice:
            self._force_lines_to_invoice_policy_order()
            invoice = self._create_invoices(final=True)
            invoice.action_post()
            if not self.env.context.get("skip_sale_auto_invoice_send"):
                invoice.is_move_sent = True
                send_context = {"allow_raising": False, "allow_fallback_pdf": True}
                self.env["account.move.send"]._generate_and_send_invoices(
                    invoice,
                    **send_context,
                )
        self._action_paid_create_payment(self.invoice_ids)
        return invoice

    def action_paid(self):
        for order in self.filtered(lambda so: so.state in ("draft", "sent")):
            order._action_paid(force_invoice=order.company_id.sale_automatic_invoice)
